"""F103 参考设计生成器的纯函数测试（不需要编辑器）。"""

from pathlib import Path

import pytest

from code2board.agent.decisions import Decisions
from code2board.ingest.ioc_parser import parse_ioc
from code2board.synth.f103 import NAMES, PINS, Design, synthesize

ROOT = Path(__file__).resolve().parents[1]
CASE1 = ROOT / "cases" / "case1_ioc"


def _decisions() -> Decisions:
    return Decisions.load(CASE1 / "decisions.sample.json")


def test_pin_table_covers_48_pins():
    assert len(NAMES) == 48
    assert len(PINS) == 48
    assert PINS["PA9"] == "30"


def test_synthesize_case1_is_complete_and_deterministic():
    ir = parse_ioc(CASE1 / "case1.ioc")
    a = synthesize(ir, _decisions())
    b = synthesize(ir, _decisions())
    assert a.digest() == b.digest()
    refs = [p.ref for p in a.parts]
    assert len(refs) == len(set(refs))
    assert "U1" in refs
    # 每个网络至少两个端点（不留悬空网络）
    assert all(len(v) >= 2 for v in a.nets.values())
    # 所有器件坐标在原理图图框内
    for p in a.parts:
        assert 0 <= p.sx and 0 <= p.sy


def test_adding_duplicate_ref_is_rejected():
    d = Design()
    d.add("R1", "C25804", "10k", {"1": "A", "2": "B"}, 0, 0)
    with pytest.raises(ValueError):
        d.add("R1", "C25804", "10k", {"1": "A", "2": "B"}, 0, 0)


def test_header_width_must_match_pin_count():
    d = Design()
    with pytest.raises(KeyError):
        d.header("J1", "X", ["GND", "VCC", "SIG", "A", "B", "C"], 0, 0, "")  # 6 个端点无对应排针


def _actual(design):
    """按 check_terminals 期望的读回结构，从设计本身构造一份「正确」的读回。"""
    out = {}
    for p in design.parts:
        if p.ref == "U1":
            pads = {str(i): {"name": NAMES[i - 1] + "-X", "net": p.pins.get(str(i), "")}
                    for i in range(1, 49)}
        else:
            pads = {k: {"name": k, "net": v} for k, v in p.pins.items()}
        out[p.ref] = {"lcsc": p.lcsc, "pins": pads}
    return out


def test_check_terminals_accepts_matching_readback():
    from code2board.eda.generate import check_terminals

    ir = parse_ioc(CASE1 / "case1.ioc")
    d = synthesize(ir, _decisions())
    check_terminals(d, _actual(d))


def test_check_terminals_rejects_wrong_net():
    from code2board.eda.editor import EditorError
    from code2board.eda.generate import check_terminals

    ir = parse_ioc(CASE1 / "case1.ioc")
    d = synthesize(ir, _decisions())
    actual = _actual(d)
    actual["U1"]["pins"]["30"]["net"] = "WRONG"
    with pytest.raises(EditorError, match="逐针核验失败"):
        check_terminals(d, actual)


def test_check_terminals_rejects_missing_part():
    from code2board.eda.editor import EditorError
    from code2board.eda.generate import check_terminals

    ir = parse_ioc(CASE1 / "case1.ioc")
    d = synthesize(ir, _decisions())
    actual = _actual(d)
    actual.pop("U1")
    with pytest.raises(EditorError, match="位号不一致"):
        check_terminals(d, actual)


def test_unsupported_module_interface_is_rejected():
    from code2board.agent.decisions import ModuleDecision

    dec = _decisions()
    dec.intent.append(ModuleDecision(
        id="x1",
        module_type="relay",
        bus=None,
        address=None,
        pins={"GPIO": "PA4", "VCC": "3V3"},
        confidence=0.9,
        evidence=[],
        rationale="",
        needs_confirmation=False,
    ))
    ir = parse_ioc(CASE1 / "case1.ioc")
    # relay 在本版只接受 {"GPIO": ...}，多带电源引脚会因引脚键不符被规则层拒绝
    with pytest.raises(ValueError):
        synthesize(ir, dec)
