from code2board.kb.loader import load_module
from code2board.synth.netlist import (
    BomPlan,
    check_i2c_addresses,
    check_pin_reuse,
    check_system_pin_conflict,
    plan_bom,
    summarize,
)


def _mods():
    return [
        load_module("ssd1306_oled_i2c"),
        load_module("sht30_i2c"),
        load_module("button"),
        load_module("led"),
    ]


def test_carrier_mode_one_line_per_module():
    plan = plan_bom(_mods())
    assert len(plan.lines) == 4
    assert all(l.mode == "carrier" for l in plan.lines)
    assert plan.ok
    assert "载板 4 项" in summarize(plan)


def test_chip_mode_expands_parts():
    mods = [load_module("ssd1306_oled_i2c")]
    plan = plan_bom(mods, chip_level=True)
    assert len(plan.lines) == len(mods[0].chip_level["parts"])
    assert all(l.mode == "chip" for l in plan.lines)


def test_i2c_address_conflict_detected():
    oled = load_module("ssd1306_oled_i2c")
    clash = type(oled)(
        id="fake_oled2",
        name="伪 OLED2",
        bus="i2c",
        pins=("SCL", "SDA"),
        default_address=oled.default_address,
    )
    errs = check_i2c_addresses([oled, clash])
    assert errs and "冲突" in errs[0]
    plan = plan_bom([oled, clash])
    assert not plan.ok


def test_pin_reuse_detected():
    errs = check_pin_reuse([("PA9", "led"), ("PA10", "button"), ("PA9", "relay")])
    assert len(errs) == 1 and "PA9" in errs[0]


def test_system_pin_conflict_detected():
    errs = check_system_pin_conflict({"PA13": "led", "PB6": "oled"}, {"PA13", "PA14", "PD0", "PD1"})
    assert len(errs) == 1 and "PA13" in errs[0]


def test_summary_reports_errors():
    plan = BomPlan(lines=[], warnings=[], errors=["x"])
    assert "1 个错误" in summarize(plan)
