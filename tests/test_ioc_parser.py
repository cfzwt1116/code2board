from pathlib import Path

import pytest

from code2board.ingest.ioc_parser import parse_ioc, parse_ioc_text, read_properties
from code2board.ir import PinKind

CASE1 = Path(__file__).resolve().parents[1] / "cases" / "case1_ioc" / "case1.ioc"


@pytest.fixture(scope="module")
def ir():
    return parse_ioc(CASE1)


def test_mcu_and_project(ir):
    assert ir.source == "ioc"
    assert ir.mcu.part == "STM32F103C8Tx"
    assert ir.mcu.package == "LQFP48"
    assert ir.project_name == "case1_oled_sht30"


def test_clock(ir):
    assert ir.clock.hse_hz == 8_000_000
    assert ir.clock.sysclk_hz == 72_000_000


def test_peripherals_exclude_nvic(ir):
    assert ir.peripherals == ["I2C1", "RCC", "SYS", "USART1"]


def test_virtual_pins_are_skipped(ir):
    assert all(p.pin.startswith("P") and not p.raw_name.startswith("VP_") for p in ir.pins)


def test_pin_classification(ir):
    pm = ir.pin_map()
    assert set(pm) == {"PA9", "PA10", "PA13", "PA14", "PB6", "PB7", "PB12", "PC13", "PD0", "PD1"}

    assert pm["PB6"].kind is PinKind.ALTERNATE
    assert (pm["PB6"].peripheral, pm["PB6"].function) == ("I2C1", "SCL")
    assert (pm["PA9"].peripheral, pm["PA9"].function) == ("USART1", "TX")

    assert pm["PC13"].kind is PinKind.GPIO_OUTPUT
    assert pm["PC13"].raw_name == "PC13-TAMPER-RTC"
    assert pm["PC13"].label == "LED"
    assert pm["PB12"].kind is PinKind.GPIO_INPUT
    assert pm["PB12"].label == "KEY"

    assert pm["PA13"].kind is PinKind.DEBUG
    assert pm["PD0"].kind is PinKind.OSCILLATOR


def test_by_peripheral(ir):
    groups = ir.by_peripheral()
    assert sorted(p.function for p in groups["I2C1"]) == ["SCL", "SDA"]
    assert sorted(p.function for p in groups["USART1"]) == ["RX", "TX"]


def test_pins_sorted_by_port_then_number(ir):
    order = [p.pin for p in ir.pins]
    assert order == ["PA9", "PA10", "PA13", "PA14", "PB6", "PB7", "PB12", "PC13", "PD0", "PD1"]


@pytest.mark.parametrize(
    "signal, kind, peripheral, function",
    [
        ("ADC1_IN0", PinKind.ANALOG, "ADC1", "IN0"),
        ("S_TIM3_CH1", PinKind.ALTERNATE, "TIM3", "CH1"),
        ("GPXTI0", PinKind.GPIO_EXTI, "EXTI0", None),
        ("GPIO_Analog", PinKind.ANALOG, None, None),
        ("SPI1_MOSI", PinKind.ALTERNATE, "SPI1", "MOSI"),
    ],
)
def test_signal_classification(signal, kind, peripheral, function):
    ir = parse_ioc_text(f"Mcu.UserName=STM32F103C8Tx\nPA0.Signal={signal}\n")
    (pin,) = ir.pins
    assert (pin.kind, pin.peripheral, pin.function) == (kind, peripheral, function)


def test_properties_escaping_and_continuation():
    props = read_properties("# comment\nA.B=x\\:y\nLong=one \\\n    two\nEmpty=\n")
    assert props == {"A.B": "x:y", "Long": "one two", "Empty": ""}


def test_invalid_ioc_raises():
    with pytest.raises(ValueError):
        parse_ioc_text("PA0.Signal=GPIO_Output\n")
