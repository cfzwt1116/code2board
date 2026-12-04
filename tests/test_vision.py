from code2board.kb.loader import list_modules, load_module
from code2board.vision.breadboard import (
    BreadboardObservation,
    ComponentObs,
    WireObs,
    match_components,
    review,
    summarize,
)

MCU_PINS = ["PB6", "PB7", "PB12", "PC13", "PA9", "PA10", "3V3", "GND"]


def _library():
    return [load_module(m) for m in list_modules()]


def _obs(**kw):
    return BreadboardObservation(**kw)


def test_match_oled_by_label_and_pins():
    obs = _obs(components=[
        ComponentObs(label="OLED", pins_text=["SCL", "SDA", "VCC", "GND"], confidence=0.9)
    ])
    plan = match_components(obs, _library())
    assert plan.matches[0].matched
    assert plan.matches[0].spec.id == "ssd1306_oled_i2c"


def test_match_sht30_by_label():
    obs = _obs(components=[ComponentObs(label="SHT30", pins_text=["SCL", "SDA"])])
    plan = match_components(obs, _library())
    assert plan.matches[0].spec.id == "sht30_i2c"


def test_unknown_component_needs_confirmation():
    obs = _obs(components=[ComponentObs(label="XYZ-123", kind_hint="未知板卡")])
    plan = match_components(obs, _library())
    assert not plan.matches[0].matched
    assert plan.matches[0].needs_confirmation
    assert plan.warnings


def test_wire_with_known_endpoints_ok():
    obs = _obs(
        components=[ComponentObs(label="OLED", pins_text=["SCL", "SDA"])],
        wires=[WireObs(from_label="OLED.SDA", to_label="PB7", confidence=0.8)],
    )
    plan = review(obs, _library(), MCU_PINS)
    assert plan.wire_checks[0].ok


def test_wire_with_unknown_endpoint_flagged():
    obs = _obs(
        components=[ComponentObs(label="OLED", pins_text=["SCL", "SDA"])],
        wires=[WireObs(from_label="OLED.SDA", to_label="PZ9", confidence=0.6)],
    )
    plan = review(obs, _library(), MCU_PINS)
    assert not plan.wire_checks[0].ok
    assert "PZ9" in plan.wire_checks[0].reason


def test_summary_counts():
    obs = _obs(
        components=[
            ComponentObs(label="OLED", pins_text=["SCL", "SDA"]),
            ComponentObs(label="不知道啥"),
        ],
        wires=[WireObs(from_label="OLED.SCL", to_label="PB6")],
    )
    plan = review(obs, _library(), MCU_PINS)
    text = summarize(plan)
    assert "1/2" in text and "待确认 1" in text
