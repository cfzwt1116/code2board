"""跑一段 JS（走 --code-file，避免命令行长度与引号问题）。

用法:
  python spikes/step.py <js文件> [--timeout=毫秒]
JS 内容是一个 async 函数体，返回值会被打印（JSON）。
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda.cli import LcedaCli  # noqa: E402

OUT = Path(r"D:\code2board\spikes\out")


def pick_session(cli: LcedaCli) -> str:
    r = cli.run("session", "list")
    if not r.ok or not isinstance(r.value, list):
        raise SystemExit("session list 失败: " + str(r.error or r.raw)[:300])
    alive = [s for s in r.value if s.get("status") == "alive"]
    if not alive:
        raise SystemExit("没有 alive 会话（GUI 是否已关闭？）")
    return alive[0]["sessionId"]


def main() -> int:
    args = [a for a in sys.argv[1:]]
    if not args:
        raise SystemExit("用法: python spikes/step.py <js文件> [--timeout=毫秒]")
    js_path = Path(args[0])
    if not js_path.exists():
        raise SystemExit("找不到 JS 文件: " + str(js_path))
    timeout_ms = 120000
    for a in args[1:]:
        if a.startswith("--timeout="):
            timeout_ms = int(a.split("=", 1)[1])

    cli = LcedaCli(timeout=timeout_ms / 1000 + 90)
    sid = pick_session(cli)
    print(f"[session {sid[:8]}…] timeout={timeout_ms}ms")

    r = cli.run(
        "invoke",
        "--ext-uuid",
        "eda",
        "--session",
        sid,
        "--timeout",
        str(timeout_ms),
        "--code-file",
        str(js_path),
    )
    print("ok=", r.ok, "| error=", str(r.error)[:250])
    if not r.ok:
        print("raw=", (r.raw or "")[:600])
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "last_step.json").write_text(
        json.dumps(r.value, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(r.value, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
