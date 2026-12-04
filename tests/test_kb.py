import pytest

from code2board.kb.loader import list_mcus, load_mcu
from code2board.kb.select import (
    SymbolQualityError,
    assert_symbol_electrical_types,
    electrical_type_histogram,
    has_electrical_types,
)


def test_list_and_load_mcu():
    assert "stm32f103c8" in list_mcus()
    mcu = load_mcu("stm32f103c8")
    assert mcu.part == "STM32F103C8T6"
    assert mcu.lcsc == "C8734"
    assert mcu.package == "LQFP48"


def test_load_by_part_name():
    mcu = load_mcu("STM32F103C8T6")
    assert mcu.part == "STM32F103C8T6"


def test_system_pins_cover_debug_osc_boot_power():
    mcu = load_mcu("stm32f103c8")
    pins = mcu.system_pins
    assert {"PA13", "PA14"} <= pins        # SWD
    assert {"PD0", "PD1"} <= pins          # 晶振
    assert "BOOT0" in pins
    assert "VBAT" in pins and "VDD_1" in pins
    assert mcu.power_pins("GND") == ["VSS_1", "VSS_2", "VSS_3", "VSSA"]


def test_missing_mcu_raises():
    with pytest.raises(FileNotFoundError):
        load_mcu("not-exist")


GOOD_PINS = [{"pinType": "BI"}, {"pinType": "IN"}, {"pinType": "OUT"}]
UNDEFINED_PINS = [{"pinType": "Undefined"}] * 48


def test_electrical_type_detection():
    assert has_electrical_types(GOOD_PINS) is True
    assert has_electrical_types(UNDEFINED_PINS) is False
    assert electrical_type_histogram(UNDEFINED_PINS) == {"Undefined": 48}


def test_undefined_symbol_rejected():
    assert_symbol_electrical_types(GOOD_PINS, part="C2040")
    with pytest.raises(SymbolQualityError) as exc:
        assert_symbol_electrical_types(UNDEFINED_PINS, part="C8734")
    assert "Undefined" in str(exc.value)


def test_empty_pins_rejected():
    with pytest.raises(SymbolQualityError):
        assert_symbol_electrical_types([], part="X")
