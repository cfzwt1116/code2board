"""M1 主链流水线：.ioc → 放器件 → 引脚映射契约 → 导入 PCB → DRC → 三件导出。

只使用经过实测验证的稳定接口：
- `.ioc` 本地解析
- `sch_PrimitiveComponent.create` / `getAllPinsByPrimitiveId`（pinName / pinNumber）
- `pcb_Document.importChanges(schematicUuid, True)`
- `pcb_PrimitiveComponent.getAllPinsByPrimitiveId`（padNumber / net）
- `pcb_Drc.getDrcResult` / Gerber / BOM / 坐标导出

刻意不依赖 `sch_Netlist` 与 NetLabel（实测不稳定，且引脚契约不需要网络名）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from code2board.eda import export, pcb, schematic
from code2board.eda.editor import Editor, EditorError
from code2board.ingest.ioc_parser import parse_ioc
from code2board.ir import PinKind
from code2board.kb.select import has_electrical_types
from code2board.verify.pin_mapping import assert_complete, build_mapping, summary

SKIP_KINDS = {PinKind.DEBUG, PinKind.OSCILLATOR}
DEFAULT_MCU = "C8734"  # STM32F103C8T6


@dataclass
class RunResult:
    ioc: str
    mcu_lcsc: str
    project_uuid: str | None = None
    page_uuid: str | None = None
    sch_designator: str | None = None
    pcb_designator: str | None = None
    mapping: list[dict] = field(default_factory=list)
    pin_summary: str = ""
    imported: dict | None = None
    drc_total: int | None = None
    artifacts: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    placements: list[dict] = field(default_factory=list)
    run_dir: str | None = None
    decisions_provenance: str | None = None  # model / fake / sample；None 表示没给决策文件
    outline: str | None = None  # existing / created；None 表示没有板框

    def as_dict(self) -> dict:
        return {
            "ioc": self.ioc,
            "mcuLcsc": self.mcu_lcsc,
            "projectUuid": self.project_uuid,
            "pageUuid": self.page_uuid,
            "schDesignator": self.sch_designator,
            "pcbDesignator": self.pcb_designator,
            "pinSummary": self.pin_summary,
            "decisionsProvenance": self.decisions_provenance,
            "outline": self.outline,
            "mapping": self.mapping,
            "imported": self.imported,
            "drcTotal": self.drc_total,
            "artifacts": self.artifacts,
            "warnings": self.warnings,
            "placements": self.placements,
            "runDir": self.run_dir,
        }


def _activate_page(editor: Editor, page_uuid: str | None) -> str:
    pages = schematic.list_pages(editor)
    if not pages:
        raise EditorError("工程里没有原理图页")
    candidates = [p["pageUuid"] for p in pages] if page_uuid is None else [page_uuid]

    errors: list[str] = []
    for uuid in candidates:
        try:
            schematic.open_page(editor, uuid)
        except EditorError as e:
            errors.append(f"{uuid}: {e}")
            continue
        doc = editor.current_document()
        if doc and doc.get("uuid") == uuid:
            return uuid
        errors.append(f"{uuid}: 打开后当前文档是 {(doc or {}).get('uuid')}")

    available = "、".join(
        f"{p['pageUuid']}({p.get('pageName') or '-'})" for p in pages[:5]
    )
    raise EditorError(
        f"无法激活原理图页 {page_uuid!r}；可用页：{available}；失败：{'；'.join(errors[:2])}"
    )


def run_ioc(
    ioc_path: str | Path,
    *,
    mcu_lcsc: str = DEFAULT_MCU,
    page_uuid: str | None = None,
    art_dir: str | Path | None = None,
    do_export: bool = True,
    editor: Editor | None = None,
    decisions: str | Path | None = None,
    allow_unverified_decisions: bool = False,
) -> RunResult:
    ioc_path = Path(ioc_path)
    dec = None
    if decisions is not None:
        from code2board.agent.decisions import Decisions

        dec = Decisions.model_validate_json(Path(decisions).read_text(encoding="utf-8"))
        kind = dec.provenance()
        if kind != "model" and not allow_unverified_decisions:
            # 先于任何编辑器操作检查：不让样例/假模型决策悄悄变成"正式产物"
            raise ValueError(
                f"{decisions} 不是真实大模型产出的决策（来源：{kind}）。"
                "请先用 c2b intent --model <厂商> 生成；仅调试时可加 --allow-sample"
            )
    ir = parse_ioc(ioc_path)
    firmware_pins = [(p.pin, p.label or p.signal) for p in ir.pins if p.kind not in SKIP_KINDS]

    res = RunResult(ioc=str(ioc_path), mcu_lcsc=mcu_lcsc)
    editor = editor or Editor()

    # 1) 打开原理图页
    res.page_uuid = _activate_page(editor, page_uuid)

    # 2) 找到或放置 MCU
    comps = editor.invoke(
        """const ps = await eda.sch_PrimitiveComponent.getAll() || [];
return ps.map(c => ({ id: c.primitiveId, des: c.designator || null, type: c.componentType || null }));"""
    )
    sch_comp = None
    for c in comps or []:
        pins = schematic.read_pins(editor, c["id"])
        if len(pins) == 48:
            sch_comp = (c["id"], pins)
            break
    if sch_comp is None:
        placed = schematic.place_component(editor, mcu_lcsc, 300, 300)
        sch_comp = (placed["primitiveId"], schematic.read_pins(editor, placed["primitiveId"]))
    comp_id, pins = sch_comp
    res.sch_designator = next((c["des"] for c in comps or [] if c["id"] == comp_id), None)
    symbol_pins = {str(p["pinName"]): str(p["pinNumber"]) for p in pins}
    if not has_electrical_types(pins):
        res.warnings.append(
            "符号 pinType 全 Undefined：引脚映射契约可用，但自动连线/网表校验不可用"
        )

    # 3) 外设模块放置（可选：给了 decisions.json 才做）
    if dec is not None:
        from code2board.kb.loader import load_mcu
        from code2board.synth.place import place_modules
        from code2board.synth.plan import plan_from_decisions

        res.decisions_provenance = dec.provenance()
        if res.decisions_provenance != "model":
            res.warnings.append(f"决策来源是 {res.decisions_provenance}（非真实模型），本次产物仅供调试")
        prep = plan_from_decisions(dec, load_mcu("stm32f103c8"))
        res.warnings.extend(prep.errors)
        placed = place_modules(editor, prep.modules, start_x=900, start_y=900)
        res.placements = [p.as_dict() for p in placed]
        failed = [p for p in placed if not p.ok]
        if failed:
            res.warnings.append(
                "外设放置失败 %d 个：%s" % (len(failed), ", ".join(p.module_id for p in failed))
            )

    # 3) PCB 侧焊盘
    boards = pcb.list_boards(editor)
    if not boards:
        raise EditorError("工程里没有 board/pcb")
    board = boards[0]
    pcb.open_pcb(editor, board["pcbUuid"])
    res.project_uuid = board.get("schematicUuid") and None  # 占位，真实值见 board
    pcb_comps = pcb.pad_nets(editor)
    target = next((c for c in pcb_comps if len(c.get("pads", [])) == 48), None)
    if target is None:
        res.warnings.append("PCB 上还没有 48 脚器件，先导入原理图变更")
        res.imported = pcb.import_changes(editor, board["schematicUuid"], True)
        pcb_comps = pcb.pad_nets(editor)
        target = next((c for c in pcb_comps if len(c.get("pads", [])) == 48), None)
    pads = {str(p["padNumber"]) for p in (target or {}).get("pads", [])}
    res.pcb_designator = (target or {}).get("designator")

    # 4) 引脚映射契约
    entries = build_mapping(firmware_pins, symbol_pins, pads)
    res.mapping = [
        {"irPin": e.ir_pin, "net": e.net, "symbolPin": e.symbol_pin, "inPcb": e.in_pcb}
        for e in entries
    ]
    res.pin_summary = summary(entries)
    assert_complete(entries)

    # 5) 板框：没有就按器件包围盒自动画一个（无板框时 DRC/自动布线结果不可靠）
    if pcb.has_outline(editor):
        res.outline = "existing"
    else:
        made = pcb.create_board_outline(editor)
        if made.get("created"):
            res.outline = "created"
        else:
            res.outline = None
            res.warnings.append(f"PCB 没有板框，且自动创建失败：{made.get('reason', made)}")

    # 6) DRC
    passed, drc = pcb.drc_clean(editor)
    if not passed:
        raise EditorError(f"DRC 未通过，停止导出：{drc.get('totalCount')}")
    res.drc_total = drc.get("totalCount")

    # 7) 导出
    if do_export:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        out_dir = Path(art_dir) if art_dir else Path("runs") / stamp
        try:
            res.artifacts = export.save_all(editor, out_dir)
        except Exception as e:  # 导出失败不阻断主结论
            res.warnings.append(f"导出失败: {str(e)[:200]}")
        res.run_dir = str(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "run.json").write_text(
            json.dumps(res.as_dict(), ensure_ascii=False, indent=1), encoding="utf-8"
        )

    return res
