"""固件 GPIO 标签（LED/KEY/RELAY/BEEP/DHT/POT）与模块类型的一致性规则。"""

from pathlib import Path

from code2board.agent.decisions import Decisions
from code2board.agent.intent import validate
from code2board.ingest.firmware_scan import scan_firmware
from code2board.ingest.ioc_parser import parse_ioc

ROOT = Path(__file__).resolve().parents[1]


def _case(n: int):
    base = ROOT / "cases" / f"case{n}_ioc"
    dec = Decisions.load(base / "decisions.sample.json")
    return parse_ioc(base / f"case{n}.ioc"), scan_firmware(base / "firmware"), dec.intent


def test_labels_match_all_three_cases():
    for n in (1, 2, 3):
        ir, clues, modules = _case(n)
        assert validate(ir, modules, clues) == []


def test_relay_on_led_pin_is_rejected():
    ir, clues, modules = _case(1)
    for m in modules:
        if m.module_type == "led":
            m.module_type = "relay"
    issues = validate(ir, modules, clues)
    assert any("LED" in i and "relay" in i for i in issues)
