import pytest

from code2board.eda import cli as cli_mod
from code2board.eda.cli import CliError, LcedaCli, parse_envelope


def test_envelope_ok():
    r = parse_envelope('{"ok": true, "value": {"connected": true}, "meta": 1}')
    assert r.ok and r.value == {"connected": True} and r.extra == {"meta": 1}


def test_envelope_error():
    r = parse_envelope('{"ok": false, "error": {"message": "no session"}}', returncode=1)
    assert not r.ok and r.error == {"message": "no session"}


def test_non_json_output_is_kept_raw():
    r = parse_envelope("Usage: lceda-pro [command]\n", returncode=0)
    assert r.ok and r.raw.startswith("Usage")


def test_missing_executable_gives_install_hint(monkeypatch):
    monkeypatch.setattr(cli_mod, "find_executable", lambda: None)
    with pytest.raises(CliError, match="V4.1.70"):
        LcedaCli()
