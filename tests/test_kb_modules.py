import pytest

from code2board.kb.loader import list_modules, load_module


def test_list_modules_contains_core_four():
    mods = list_modules()
    for name in ("ssd1306_oled_i2c", "sht30_i2c", "button", "led"):
        assert name in mods


def test_oled_spec():
    m = load_module("ssd1306_oled_i2c")
    assert m.bus == "i2c"
    assert m.pins == ("SCL", "SDA")
    assert m.default_address == "0x3C"
    assert m.search_query and "OLED" in m.search_query
    assert m.evidence.get("i2c_addresses")


def test_sht30_spec():
    m = load_module("sht30_i2c")
    assert m.default_address == "0x44"
    assert "sht30" in " ".join(m.evidence.get("includes") or []).lower()


def test_button_and_led_are_gpio():
    b = load_module("button")
    led = load_module("led")
    assert b.bus == "gpio_in" and b.pins == ("GPIO",)
    assert led.bus == "gpio_out"
    assert any("限流电阻" in c for c in led.checks)


def test_missing_module_raises():
    with pytest.raises(FileNotFoundError):
        load_module("not-exist")


def test_module_by_id_alias():
    assert load_module("led").id == "led"
