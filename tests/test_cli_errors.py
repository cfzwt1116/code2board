"""CLI 错误路径测试：验证返回码与可读提示（不依赖编辑器）。"""

from __future__ import annotations

from pathlib import Path

from code2board.cli_main import main

ROOT = Path(__file__).resolve().parents[1]

IOC = ROOT / "cases" / "case1_ioc" / "case1.ioc"
DEC = ROOT / "cases" / "case1_ioc" / "decisions.sample.json"


def test_missing_file_returns_2(capsys):
    rc = main(["parse-ioc", "definitely-not-here.ioc"])
    assert rc == 2
    err = capsys.readouterr().err
    assert "文件不存在" in err
    assert "Traceback" not in err


def test_invalid_ioc_returns_2(tmp_path, capsys):
    bad = tmp_path / "bad.ioc"
    bad.write_text("File.Version=6\n", encoding="utf-8")
    rc = main(["parse-ioc", str(bad)])
    assert rc == 2
    err = capsys.readouterr().err
    assert "不是有效的 .ioc" in err


def test_missing_decisions_returns_2(capsys):
    rc = main(["plan", "no-such-decisions.json"])
    assert rc == 2
    assert "文件不存在" in capsys.readouterr().err


def test_valid_plan_returns_0(capsys):
    rc = main(["plan", str(DEC)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "BOM" in out


def test_valid_parse_ioc_returns_0():
    assert main(["parse-ioc", str(IOC)]) == 0


def test_vision_without_ioc_prints_warning(capsys):
    """不带 --ioc 时 MCU 引脚不可识别，必须提示，否则用户会把 0/N 误读成接线全错。"""
    obs = ROOT / "cases" / "case1_ioc" / "breadboard.sample.json"
    main(["vision", str(obs)])
    err = capsys.readouterr().err
    assert "未提供 --ioc" in err


def test_vision_with_ioc_has_no_warning(capsys):
    obs = ROOT / "cases" / "case1_ioc" / "breadboard.sample.json"
    main(["vision", str(obs), "--ioc", str(IOC)])
    err = capsys.readouterr().err
    assert "未提供 --ioc" not in err


def test_vision_unresolved_returns_5():
    """样本里有待确认器件与 BAD 连线 -> 返回 5（表示待人工确认，不是崩溃）。"""
    obs = ROOT / "cases" / "case1_ioc" / "breadboard.sample.json"
    assert main(["vision", str(obs), "--ioc", str(IOC)]) == 5


def test_doctor_reports_deps_and_kb(capsys):
    """doctor 应先报 Python 依赖与知识库（与编辑器无关），再报编辑器连接。"""
    rc = main(["doctor"])
    out = capsys.readouterr().out
    assert "依赖 yaml" in out
    assert "依赖 pydantic" in out
    assert "知识库:" in out
    assert rc in (0, 1)  # 0=全通过，1=编辑器侧有问题（本测试不依赖编辑器状态）
