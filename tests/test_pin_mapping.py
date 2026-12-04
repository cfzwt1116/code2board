import pytest

from code2board.verify.pin_mapping import (
    assert_complete,
    build_mapping,
    match_symbol_pin,
    summary,
)

SYMBOL = {
    "PA9": "30",
    "PA10": "31",
    "PB6": "42",
    "PB7": "43",
    "PB12": "25",
    "PC13-TAMPER-RTC": "2",
}
PADS = {"30", "31", "42", "43", "25", "2"}


def test_exact_and_prefix_match():
    assert match_symbol_pin("PA9", SYMBOL.keys()) == "PA9"
    assert match_symbol_pin("PC13", SYMBOL.keys()) == "PC13-TAMPER-RTC"
    assert match_symbol_pin("PX9", SYMBOL.keys()) is None


def test_full_mapping_ok():
    fw = [("PA9", "USART1_TX"), ("PA10", "USART1_RX"), ("PB6", "I2C1_SCL"),
          ("PB7", "I2C1_SDA"), ("PB12", "KEY"), ("PC13", "LED")]
    entries = build_mapping(fw, SYMBOL, PADS)
    assert all(e.ok for e in entries)
    assert summary(entries) == "引脚映射一致 6/6"
    assert_complete(entries)


def test_missing_pad_detected():
    fw = [("PA9", "USART1_TX")]
    entries = build_mapping(fw, SYMBOL, {"31"})
    assert entries[0].symbol_pin == "30"
    assert entries[0].in_pcb is False
    with pytest.raises(AssertionError):
        assert_complete(entries)


def test_unknown_ir_pin_detected():
    fw = [("PZ1", "X")]
    entries = build_mapping(fw, SYMBOL, PADS)
    assert entries[0].symbol_pin is None
    assert entries[0].ok is False
