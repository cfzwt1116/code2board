"""独立铜层连通性检查（verify.copper）的纯函数测试。"""

import pytest

shapely = pytest.importorskip("shapely")

from code2board.synth.f103 import Design
from code2board.verify.copper import verify_copper

W = H = 1000


def _design():
    d = Design(width=W, height=H)
    d.add("U1", "C1", "x", {"1": "A", "2": "A"}, 100, 100)
    return d


def _pad(x, y, net):
    return {"net": net, "x": x, "y": y, "layer": 1, "pad": ["RECT", 60, 60], "angle": 0, "hole": None}


def _board(net="A", lines=(( "A", 1, 100, 100, 300, 100, 20),), extra=None):
    parts = {"U1": {"pins": {"1": _pad(100, 100, net), "2": _pad(300, 100, net)}}}
    if extra:
        parts.update(extra)
    return {
        "outline": [[0, 0, "L", W, 0, W, -H, 0, -H, 0, 0]],
        "parts": parts,
        "lines": [list(x) for x in lines],
        "vias": [],
        "holes": [],
    }


def test_connected_two_pads_pass():
    result = verify_copper(_design(), _board())
    assert result["A"]["pads"] == 2
    assert result["A"]["length_mm"] == pytest.approx(5.08, abs=0.01)


def test_missing_track_is_broken():
    with pytest.raises(ValueError, match="断路|端点"):
        verify_copper(_design(), _board(lines=[]))


def test_foreign_copper_short_is_rejected():
    other = {"X1": {"pins": {"1": _pad(200, 100, "B")}}}
    with pytest.raises(ValueError, match="短接"):
        verify_copper(_design(), _board(extra=other))


def test_track_outside_outline_is_rejected():
    bad = (("A", 1, 100, 100, 1200, 100, 20),)
    with pytest.raises(ValueError, match="越出板框"):
        verify_copper(_design(), _board(lines=bad))


def test_outline_mismatch_is_rejected():
    board = _board()
    board["outline"] = [[0, 0, "L", W, 0, W, -H]]
    with pytest.raises(ValueError, match="板框"):
        verify_copper(_design(), board)


def test_unknown_net_track_is_rejected():
    bad = (("A", 1, 100, 100, 300, 100, 20), ("NOPE", 1, 100, 100, 300, 100, 20))
    with pytest.raises(ValueError, match="网络"):
        verify_copper(_design(), _board(lines=bad))
