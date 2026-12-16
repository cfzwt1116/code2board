"""制造文件核验（verify.manufacture）的纯函数测试：BOM / 坐标表 / 飞针 / 钻孔。"""

import pytest

pytest.importorskip("openpyxl")

from openpyxl import Workbook

from code2board.synth.f103 import Design
from code2board.verify.manufacture import _check_probe, _drill, check_bom, check_pnp


def _design():
    d = Design()
    d.add("U1", "C8734", "STM32F103C8T6", {"1": "A"}, 1000, 2000)
    d.add("R1", "C25804", "10k", {"1": "A", "2": "B"}, 500, 400)
    return d


def _xlsx(path, header, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(header)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return path


def test_bom_matches_design(tmp_path):
    f = _xlsx(tmp_path / "bom.xlsx", ["Designator", "Quantity", "Supplier Part"],
              [["U1", 1, "C8734"], ["R1", 1, "C25804"]])
    assert check_bom(f, _design()) == 2


def test_bom_quantity_mismatch_is_rejected(tmp_path):
    f = _xlsx(tmp_path / "bom.xlsx", ["Designator", "Quantity", "Supplier Part"],
              [["U1,R1", 1, "C8734"]])
    with pytest.raises(ValueError, match="数量"):
        check_bom(f, _design())


def test_bom_wrong_part_is_rejected(tmp_path):
    f = _xlsx(tmp_path / "bom.xlsx", ["Designator", "Quantity", "Supplier Part"],
              [["U1", 1, "C8734"], ["R1", 1, "C00000"]])
    with pytest.raises(ValueError, match="不一致"):
        check_bom(f, _design())


def test_pnp_matches_design(tmp_path):
    f = _xlsx(tmp_path / "pnp.xlsx",
              ["Designator", "Mid X", "Mid Y", "Layer", "Pins", "Rotation"],
              [["U1", "25.4mm", "-50.8mm", "T", 48, 0],
               ["R1", "12.7mm", "-10.16mm", "T", 2, 0]])
    assert check_pnp(f, _design()) == 2


def test_pnp_wrong_position_is_rejected(tmp_path):
    f = _xlsx(tmp_path / "pnp.xlsx",
              ["Designator", "Mid X", "Mid Y", "Layer", "Pins", "Rotation"],
              [["U1", "25.4mm", "-50.8mm", "T", 48, 0],
               ["R1", "9.9mm", "-10.16mm", "T", 2, 0]])
    with pytest.raises(ValueError, match="位置或方向"):
        check_pnp(f, _design())


def test_pnp_missing_row_is_rejected(tmp_path):
    f = _xlsx(tmp_path / "pnp.xlsx",
              ["Designator", "Mid X", "Mid Y", "Layer", "Pins", "Rotation"],
              [["U1", "25.4mm", "-50.8mm", "T", 48, 0]])
    with pytest.raises(ValueError, match="缺少"):
        check_pnp(f, _design())


def test_probe_matches_board():
    board = {"parts": {"U1": {"pins": {"1": {"x": 100, "y": 200, "net": "A"}}}}}
    probe = {
        "lengthUnit": "mil",
        "pins": {
            "fields": ["PIN_NAME", "PIN_TYPE", "PIN_X", "PIN_Y", "NET_NAME"],
            "rows": [["U1_1", "SMD", 100, -200, "A"]],
        },
    }
    assert _check_probe(probe, board) == 1


def test_probe_wrong_net_is_rejected():
    board = {"parts": {"U1": {"pins": {"1": {"x": 100, "y": 200, "net": "A"}}}}}
    probe = {
        "lengthUnit": "mil",
        "pins": {
            "fields": ["PIN_NAME", "PIN_TYPE", "PIN_X", "PIN_Y", "NET_NAME"],
            "rows": [["U1_1", "SMD", 100, -200, "B"]],
        },
    }
    with pytest.raises(ValueError, match="飞针端点不符"):
        _check_probe(probe, board)


def test_drill_points_must_match():
    data = b"METRIC\nT1\nX25.4Y-50.8\nM30\n"
    assert _drill(data, [(1000, 2000)]) == 1


def test_drill_missing_point_is_rejected():
    data = b"METRIC\nT1\nX25.4Y-50.8\nM30\n"
    with pytest.raises(ValueError, match="缺少"):
        _drill(data, [(1000, 2000), (0, 0)])


def test_drill_unknown_point_is_rejected():
    data = b"METRIC\nT1\nX1.0Y-1.0\nM30\n"
    with pytest.raises(ValueError, match="未知孔位"):
        _drill(data, [(1000, 2000)])
