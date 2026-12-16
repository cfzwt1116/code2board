"""`c2b board`（rev 参考设计流水线）的参数解析测试，不触碰编辑器。"""

import argparse

import pytest

from code2board.cli_main import main
from code2board.synth.rev import add_args


def test_board_args_parse():
    p = argparse.ArgumentParser()
    add_args(p)
    a = p.parse_args(["1", "--root", "runs/rev2-1", "--verify"])
    assert a.case == 1
    assert a.root == "runs/rev2-1"
    assert a.verify is True
    assert a.decisions is None


def test_board_help_exits_zero():
    with pytest.raises(SystemExit) as e:
        main(["board", "--help"])
    assert e.value.code == 0


def test_board_rejects_case_out_of_range():
    with pytest.raises(SystemExit) as e:
        main(["board", "9"])
    assert e.value.code == 2
