"""编辑器会话封装：把 invoke 的样板代码收在这里。

实测约束（见 docs/S0-技术验证结论.md）：
- `invoke` 必须带 `--session`，值取自 `session list`；
- `ok:true` 只代表 JS 跑完，业务结果在 value 里，要自己判；
- 默认 budget 60 秒，长任务必须显式传 timeout；
- 大段 JS 走 `--code-file`（命令行长度上限约 32 KB）。
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from code2board.eda.cli import CliError, LcedaCli


class EditorError(RuntimeError):
    """编辑器返回 ok=false，或业务结果不符合预期。"""


class Editor:
    """一个已登录的编辑器窗口（GUI 打开的窗口也有 session）。"""

    def __init__(self, cli: LcedaCli | None = None, session: str | None = None):
        self.cli = cli or LcedaCli(timeout=600)
        self._session = session

    # --- session ---------------------------------------------------------
    @property
    def session(self) -> str:
        if self._session:
            return self._session
        r = self.cli.run("session", "list")
        if not r.ok or not isinstance(r.value, list):
            raise EditorError(f"session list 失败：{r.error or r.raw[:200]}")
        alive = [s for s in r.value if s.get("status") == "alive"]
        if not alive:
            raise EditorError("没有 alive 会话：请先打开嘉立创EDA 客户端并打开一个工程")
        self._session = alive[0]["sessionId"]
        return self._session

    # --- invoke ----------------------------------------------------------
    def invoke(self, js: str, timeout_ms: int = 120_000) -> Any:
        """执行一段 async 函数体 JS，返回其返回值（已解析）。"""
        with tempfile.NamedTemporaryFile(
            "w", suffix=".js", delete=False, encoding="utf-8", newline="\n"
        ) as f:
            f.write(js)
            path = f.name
        try:
            r = self.cli.run(
                "invoke",
                "--ext-uuid",
                "eda",
                "--session",
                self.session,
                "--timeout",
                str(timeout_ms),
                "--code-file",
                path,
            )
        finally:
            Path(path).unlink(missing_ok=True)
        if not r.ok:
            raise EditorError(str(r.error or (r.raw or "")[:300]))
        return r.value

    def invoke_check(self, js: str, expect: str | None = None, timeout_ms: int = 120_000) -> Any:
        """调用并检查业务结果里 `expect` 字段为真值。"""
        value = self.invoke(js, timeout_ms=timeout_ms)
        if expect and not (isinstance(value, dict) and value.get(expect)):
            raise EditorError(f"业务结果未通过检查（{expect}）：{json.dumps(value, ensure_ascii=False)[:400]}")
        return value

    # --- 常用只读 --------------------------------------------------------
    def doctor(self) -> dict:
        r = self.cli.doctor()
        if not r.ok:
            raise EditorError(f"doctor 失败：{r.error or r.raw[:200]}")
        return r.value or {}

    def current_document(self) -> dict | None:
        v = self.invoke("const c = await eda.dmt_SelectControl.getCurrentDocumentInfo();\nreturn c === undefined ? null : c;")
        return v or None

    def sessions(self) -> list[dict]:
        r = self.cli.run("session", "list")
        return r.value if r.ok and isinstance(r.value, list) else []
