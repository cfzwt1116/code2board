import json
from pathlib import Path

from code2board.agent.decisions import Decisions
from code2board.kb.loader import load_mcu
from code2board.synth.plan import plan_from_decisions

ROOT = Path(__file__).resolve().parents[1]

SAMPLE = ROOT / "cases" / "case1_ioc" / "decisions.sample.json"


def _mcu():
    return load_mcu("stm32f103c8")


def _dec(modules):
    payload = {
        "schema_version": 1,
        "input_digest": "sha256:test",
        "intent": modules,
    }
    return Decisions.model_validate_json(json.dumps(payload))


def test_sample_decisions_plan_is_clean():
    dec = Decisions.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
    rep = plan_from_decisions(dec, _mcu())
    assert rep.ok, rep.errors
    assert len(rep.modules) == 5
    assert len(rep.bom.lines) == 5
    assert len(rep.pin_assignments) == 8


def test_i2c_shared_pins_are_not_conflict():
    """OLED 与 SHT30 共用 PB6/PB7 是正常的（同一条 I2C 总线）。"""
    dec = Decisions.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
    rep = plan_from_decisions(dec, _mcu())
    assert not any("PB6" in e or "PB7" in e for e in rep.errors)


def test_two_modules_on_same_gpio_conflict():
    dec = _dec([
        {"id": "led1", "module_type": "led", "pins": {"GPIO": "PC13"}, "confidence": 0.9},
        {"id": "led2", "module_type": "led", "pins": {"GPIO": "PC13"}, "confidence": 0.9},
    ])
    rep = plan_from_decisions(dec, _mcu())
    assert any("PC13" in e and "重复占用" in e for e in rep.errors)


def test_module_on_system_pin_conflict():
    dec = _dec([
        {"id": "led1", "module_type": "led", "pins": {"GPIO": "PA13"}, "confidence": 0.9},
    ])
    rep = plan_from_decisions(dec, _mcu())
    assert any("PA13" in e and "最小系统" in e for e in rep.errors)


def test_unknown_module_is_warning_not_error():
    dec = _dec([
        {"id": "x1", "module_type": "unknown", "pins": {}, "confidence": 0.2},
    ])
    rep = plan_from_decisions(dec, _mcu())
    assert rep.ok
    assert rep.unknown_modules == ["x1"]
    assert rep.warnings


def test_duplicate_i2c_address_detected():
    dec = _dec([
        {"id": "oled1", "module_type": "ssd1306_oled_i2c", "address": "0x3C",
         "pins": {"SCL": "PB6", "SDA": "PB7"}, "confidence": 0.9},
        {"id": "other", "module_type": "sht30_i2c", "address": "0x3C",
         "pins": {"SCL": "PB6", "SDA": "PB7"}, "confidence": 0.9},
    ])
    rep = plan_from_decisions(dec, _mcu())
    assert any("0X3C" in e.upper() and "多个模块" in e for e in rep.errors)


def test_chip_level_expands_more_lines():
    dec = Decisions.model_validate_json(SAMPLE.read_text(encoding="utf-8"))
    carrier = plan_from_decisions(dec, _mcu())
    chip = plan_from_decisions(dec, _mcu(), chip_level=True)
    assert len(chip.bom.lines) > len(carrier.bom.lines)
    assert chip.ok
