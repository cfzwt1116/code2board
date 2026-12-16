"""嘉立创EDA专业版命令行客户端（lceda-pro / easyeda-pro）的薄封装。

官方约定（见 prodocs cli-for-ai.md）：
- 每条命令都返回统一的 JSON 外壳，只需检查顶层 ok 字段；
- invoke 必须带 --ext-uuid eda，才能拿到完整的外部交互权限；
- 路径一律用正斜杠；修改后等 5–10 秒再查询状态。

注意：会话参数的确切写法（--session 还是位置参数）要以本机
`lceda-pro invoke --help` 的输出为准，M0 的 S0 脚本会把帮助全部存档，
确认后再改 SESSION_FLAG。
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

EXECUTABLE_NAMES = ("lceda-pro", "easyeda-pro")

# Windows 常见安装位置；PATH 里找不到时再按这些模式搜
_WINDOWS_GLOBS = (
    r"C:\Program Files\*\lceda-pro.exe",
    r"C:\Program Files\*\easyeda-pro.exe",
    r"D:\*\lceda-pro.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\*\lceda-pro.exe"),
)

# 嘉立创EDA 专业版 4.1.126 实测
SESSION_FLAG = os.environ.get("C2B_SESSION_FLAG", "--session")


class CliError(RuntimeError):
    pass


@dataclass
class CliResult:
    ok: bool
    value: Any = None
    error: Any = None
    raw: str = ""
    returncode: int = 0
    stderr: str = ""
    extra: dict = field(default_factory=dict)


def parse_envelope(stdout: str, returncode: int = 0, stderr: str = "") -> CliResult:
    """解析 CLI 的统一 JSON 外壳。非 JSON 输出（例如 --help）原样放在 raw 里。"""
    text = stdout.strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return CliResult(ok=returncode == 0, raw=stdout, returncode=returncode, stderr=stderr)
    if not isinstance(data, dict) or "ok" not in data:
        return CliResult(ok=returncode == 0, value=data, raw=stdout, returncode=returncode, stderr=stderr)
    extra = {k: v for k, v in data.items() if k not in ("ok", "value", "error")}
    return CliResult(
        ok=bool(data["ok"]),
        value=data.get("value"),
        error=data.get("error"),
        raw=stdout,
        returncode=returncode,
        stderr=stderr,
        extra=extra,
    )


def find_executable() -> str | None:
    override = os.environ.get("C2B_LCEDA_EXE")
    if override and Path(override).exists():
        return override
    for name in EXECUTABLE_NAMES:
        found = shutil.which(name)
        if found:
            return found
    if os.name == "nt":
        for pattern in _WINDOWS_GLOBS:
            hits = glob.glob(pattern)
            if hits:
                return hits[0]
    return None


class LcedaCli:
    def __init__(self, executable: str | None = None, timeout: float = 300.0):
        exe = executable or find_executable()
        if not exe:
            raise CliError(
                "找不到 lceda-pro / easyeda-pro。请安装嘉立创EDA专业版桌面客户端（≥ V4.1.70），"
                "或用环境变量 C2B_LCEDA_EXE 指定可执行文件路径。"
            )
        self.exe = exe
        self.timeout = timeout

    def run(self, *args: str, check: bool = False) -> CliResult:
        proc = subprocess.run(
            [self.exe, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.timeout,
        )
        result = parse_envelope(proc.stdout, proc.returncode, proc.stderr)
        if check and not result.ok:
            raise CliError(f"{' '.join(args[:2])} 失败：{result.error or proc.stderr or proc.stdout}")
        return result

    def help(self, *subcommand: str) -> str:
        r = self.run(*subcommand, "--help")
        return r.raw or r.stderr

    def doctor(self) -> CliResult:
        return self.run("doctor")

    def session_open(self, *args: str) -> CliResult:
        return self.run("open", *args)

    def invoke(self, code: str, session: str | None = None) -> CliResult:
        args = ["invoke", "--ext-uuid", "eda"]
        if session:
            args += [SESSION_FLAG, session]
        args += ["--code", code]
        return self.run(*args)
