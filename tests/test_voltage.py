from code2board.kb.voltage import check_device_voltage, extract_voltage, voltage_ok


def test_extract_simple_volts():
    assert extract_voltage("有源蜂鸣器直径9*5.5mm3V") == 3.0
    assert extract_voltage("继电器模块 5V") == 5.0
    assert extract_voltage("12V 风扇") == 12.0


def test_extract_decimal_volts():
    assert extract_voltage("3.3V LDO") == 3.3
    assert extract_voltage("AMS1117-3.3V") == 3.3


def test_extract_vdc_form():
    assert extract_voltage("SRD-05VDC-SL-A") == 5.0
    assert extract_voltage("HT46F-DC12V-SHAG") == 12.0


def test_extract_3v3_form():
    assert extract_voltage("模块3V3") == 3.3


def test_no_voltage_returns_none():
    assert extract_voltage("STM32F103C8T6") is None
    assert extract_voltage("PX9210K") is None
    assert extract_voltage("") is None


def test_voltage_range_check():
    assert voltage_ok(5.0, [4.5, 5.5]) is True
    assert voltage_ok(3.0, [4.5, 5.5]) is False
    assert voltage_ok(3.3, [3.0, 3.6]) is True
    assert voltage_ok(5.0, None) is True


def test_check_device_voltage_warns_on_mismatch():
    warn = check_device_voltage("有源蜂鸣器直径9*5.5mm3V", [4.5, 5.5])
    assert warn and "3.0V" in warn

    assert check_device_voltage("有源蜂鸣器5V", [4.5, 5.5]) is None
    assert check_device_voltage("PX9210K", [3.0, 3.6]) is None  # 判不了，不报
