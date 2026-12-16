"""可复现的「固件决策 → 参考设计 → 立创EDA 工程 → 制造文件核验」流程（兼容入口）。

等价于 `c2b board`：实现已移到 `code2board/synth/rev.py`。

用法：
    python scripts/rev_build.py 1 --root runs/rev2-1          # 新建并全量构建
    python scripts/rev_build.py 1 --root runs/rev2-1 --verify # 只重开已建好的工程做核验与导出
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from code2board.synth.rev import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
