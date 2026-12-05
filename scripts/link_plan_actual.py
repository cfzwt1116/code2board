"""在 docs/规划.md 末尾追加一行指向实况文档（幂等）。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PLAN = ROOT / "docs" / "规划.md"
LINE = "\n\n---\n\n> 实际进度与里程碑对齐见 [进度与里程碑实况.md](./进度与里程碑实况.md)（2026-12-04 更新）。\n"

text = PLAN.read_text(encoding="utf-8")
if "进度与里程碑实况.md" in text:
    print("已存在，跳过")
else:
    PLAN.write_text(text.rstrip() + LINE, encoding="utf-8")
    print("已追加指引")
