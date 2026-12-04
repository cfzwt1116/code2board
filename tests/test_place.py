"""place.py 的纯函数部分测试（不依赖编辑器）。"""

from __future__ import annotations

from code2board.kb.loader import load_module
from code2board.synth.place import Placement, _voltage_warnings, grid_position


def test_grid_position_first_row():
    assert grid_position(0) == (300, 800)
    assert grid_position(1) == (700, 800)
    assert grid_position(2) == (1100, 800)


def test_grid_position_wraps_to_next_row():
    assert grid_position(3) == (300, 1100)
    assert grid_position(4) == (700, 1100)


def test_grid_position_custom_spacing():
    assert grid_position(1, start_x=0, start_y=0, per_row=2, dx=100, dy=50) == (100, 0)
    assert grid_position(2, start_x=0, start_y=0, per_row=2, dx=100, dy=50) == (0, 50)


def test_voltage_warning_for_3v_buzzer():
    spec = load_module("buzzer_active")   # limits.supply = [4.5, 5.5]
    warns = _voltage_warnings("有源蜂鸣器直径9*5.5mm3V", spec)
    assert warns and "3.0V" in warns[0]


def test_no_warning_when_voltage_matches():
    spec = load_module("buzzer_active")
    assert _voltage_warnings("有源蜂鸣器5V", spec) == []


def test_no_warning_when_undeterminable():
    spec = load_module("potentiometer")
    assert _voltage_warnings("PX9210K", spec) == []


def test_placement_as_dict_includes_new_fields():
    p = Placement(
        module_id="m1",
        module_type="led",
        query="LED",
        device_name="LED-TH",
        ok=True,
        candidates=[{"name": "LED-TH", "score": 1}],
        warnings=["x"],
    )
    d = p.as_dict()
    assert d["candidates"] == [{"name": "LED-TH", "score": 1}]
    assert d["warnings"] == ["x"]
    assert d["device"] == "LED-TH"
