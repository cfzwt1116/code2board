"""pipeline 编排测试：用假编辑器替换真机，验证流程、警告累积与断言。

关键教训（round 44 三次失败）：FakeEditor 里"记录 openDocument 后的当前文档"必须**先于**
所有返回分支，且 `getCurrentDocumentInfo` 必须返回记录值而不是硬编码 —— 否则 pcb.open_pcb
永远看到原理图页。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from code2board.synth.pipeline import run_ioc

ROOT = Path(__file__).resolve().parents[1]

IOC = ROOT / "cases" / "case1_ioc" / "case1.ioc"
PAGE = "page-1"
PCB = "pcb-1"

SYMBOL_PINS = [
    {"pinName": "PA9", "pinNumber": "30", "pinType": "Undefined"},
    {"pinName": "PA10", "pinNumber": "31", "pinType": "Undefined"},
    {"pinName": "PB6", "pinNumber": "42", "pinType": "Undefined"},
    {"pinName": "PB7", "pinNumber": "43", "pinType": "Undefined"},
    {"pinName": "PB12", "pinNumber": "25", "pinType": "Undefined"},
    {"pinName": "PC13-TAMPER-RTC", "pinNumber": "2", "pinType": "Undefined"},
] + [
    {"pinName": f"PX{i}", "pinNumber": str(100 + i), "pinType": "Undefined"} for i in range(42)
]

PADS = [{"padNumber": str(i), "net": "", "x": i, "y": 0, "layer": 1} for i in range(1, 49)]


class FakeEditor:
    def __init__(self, *, pads=None, outline=0, outline_fails=False):
        self.pads = pads if pads is not None else PADS
        self.outline = outline
        self.outline_fails = outline_fails
        self.current = PAGE
        self.calls: list[str] = []

    def current_document(self):
        return {"uuid": self.current, "documentType": 3 if self.current == PCB else 1}

    def invoke(self, js: str, timeout_ms: int = 0):
        self.calls.append(js[:50])
        s = js

        # 1) 先记录文档切换
        mu = re.search(r'const uuid = "([^"]+)"', s)
        if mu:
            self.current = mu.group(1)
        mo = re.search(r'openDocument\("([^"]+)"\)', s)
        if mo:
            self.current = mo.group(1)

        # 2) 再按内容返回
        if "getCurrentDocumentInfo" in s:
            return {"uuid": self.current, "documentType": 3 if self.current == PCB else 1}
        if "getAllSchematicsInfo" in s:
            return [{"schematicUuid": "sch-1", "pageUuid": PAGE, "pageName": "P1"}]
        if "ps.map(c =>" in s:
            return [{"id": "comp-1", "des": "U1", "type": "part"}]
        if "getAllPinsByPrimitiveId" in s:
            if "padNumber" in s:
                return [{"primitiveId": "pcbp-1", "designator": "U1", "layer": 1, "pads": self.pads}]
            return SYMBOL_PINS
        if "getAllBoardsInfo" in s:
            return [{"boardUuid": "b1", "pcbUuid": PCB, "schematicUuid": "sch-1"}]
        if "getByLcscIds" in s:
            return [{"uuid": "dev-1", "name": "STM32F103C8T6"}]
        if "sch_PrimitiveComponent.create" in s:
            return {"primitiveId": "comp-1", "designator": "U1", "x": 300, "y": 300}
        if "pcb_PrimitivePolyline.create" in s:
            if self.outline_fails:
                return {"created": False, "reason": "模拟失败"}
            self.outline = 1
            return {"created": True, "id": "ol-1", "bbox": {}}
        if "importChanges" in s:
            return {"ok": True, "before": 0, "after": 1}
        if "pcb_PrimitivePolyline.getAll" in s:
            return {"p": self.outline, "r": 0}
        if "pcb_Drc.check" in s:
            return {"ok": True, "result": {"totalCount": 0}}
        if "getGerberFile" in s or "getBomFile" in s or "getPickAndPlaceFile" in s:
            return {"ok": True, "name": "out.bin", "size": 3,
                    "type": "application/octet-stream", "b64": "YWJj"}
        return None


def test_happy_path(tmp_path):
    res = run_ioc(IOC, page_uuid=PAGE, art_dir=tmp_path, editor=FakeEditor())
    assert res.pin_summary == "引脚映射一致 6/6"
    assert res.drc_total == 0
    assert res.pcb_designator == "U1"
    assert res.outline == "created"  # 没有板框时自动画一个
    assert any("pinType" in w for w in res.warnings)
    data = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert data["pinSummary"] == "引脚映射一致 6/6"
    assert len(data["mapping"]) == 6


def test_missing_pad_raises(tmp_path):
    pads = [p for p in PADS if p["padNumber"] != "42"]
    with pytest.raises(AssertionError) as exc:
        run_ioc(IOC, page_uuid=PAGE, do_export=False, editor=FakeEditor(pads=pads))
    assert "PB6" in str(exc.value)


def test_outline_present_no_warning(tmp_path):
    res = run_ioc(IOC, page_uuid=PAGE, do_export=False, editor=FakeEditor(outline=1))
    assert not any("没有板框" in w for w in res.warnings)


# ---------- 决策来源把关：样例/假模型决策不能产出"正式"结果 ----------

def _write_dec(tmp_path, made_by):
    from code2board.agent.decisions import Decisions, ModelInfo, ModuleDecision

    d = Decisions(
        input_digest="sha256:t",
        intent=[ModuleDecision(id="led1", module_type="led", pins={"GPIO": "PC13"}, confidence=0.9)],
        made_by=[ModelInfo(vendor=v, model="m", step="intent") for v in made_by],
    )
    path = tmp_path / "d.json"
    d.save(path)
    return path


@pytest.mark.parametrize("made_by, kind", [([], "sample"), (["fake"], "fake")])
def test_run_refuses_unverified_decisions_before_touching_editor(tmp_path, made_by, kind):
    class Untouchable:
        def invoke(self, *a, **k):
            raise AssertionError("不应在校验决策来源之前操作编辑器")

    path = _write_dec(tmp_path, made_by)
    with pytest.raises(ValueError, match=kind):
        run_ioc(IOC, page_uuid=PAGE, do_export=False, editor=Untouchable(), decisions=path)


def test_provenance_kinds(tmp_path):
    from code2board.agent.decisions import Decisions

    assert Decisions.load(_write_dec(tmp_path, [])).provenance() == "sample"
    assert Decisions.load(_write_dec(tmp_path, ["fake"])).provenance() == "fake"
    assert Decisions.load(_write_dec(tmp_path, ["deepseek"])).provenance() == "model"


def test_missing_outline_is_created_automatically(tmp_path):
    ed = FakeEditor(outline=0)
    res = run_ioc(IOC, page_uuid=PAGE, do_export=False, editor=ed)
    assert res.outline == "created"
    assert not any("板框" in w for w in res.warnings)


def test_outline_creation_failure_is_reported(tmp_path):
    res = run_ioc(IOC, page_uuid=PAGE, do_export=False, editor=FakeEditor(outline=0, outline_fails=True))
    assert res.outline is None
    assert any("板框" in w and "模拟失败" in w for w in res.warnings)
