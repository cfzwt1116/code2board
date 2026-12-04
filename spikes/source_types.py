"""分析 PCB 文档源文本的结构：有哪些 type、板框应该长什么样。"""

from __future__ import annotations

import json
import sys
from collections import Counter

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "7f25fdbbe3961458"

JS = """
const src = await eda.sys_FileManager.getDocumentSource();
return src;
"""


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)
    src = ed.invoke(JS, timeout_ms=180_000)
    if not isinstance(src, str):
        print("未取到源文本:", type(src))
        return 2

    lines = [ln for ln in src.split("\n") if ln.strip()]
    print(f"总行数 {len(lines)}，总长度 {len(src)}")

    types: Counter[str] = Counter()
    samples: dict[str, str] = {}

    for ln in lines:
        # 格式: <headJSON>||<bodyJSON>|  或单段
        parts = ln.split("||")
        for p in parts:
            p = p.strip().rstrip("|")
            if not p.startswith("{"):
                continue
            try:
                o = json.loads(p)
            except json.JSONDecodeError:
                continue
            t = o.get("type") or o.get("docType") or "?"
            types[t] += 1
            if t not in samples:
                samples[t] = json.dumps(o, ensure_ascii=False)[:220]

    print("\ntype 分布:")
    for t, n in types.most_common():
        print(f"  {t:24s} x{n}")

    print("\n样本:")
    for t in ("DOCHEAD", "CANVAS", "COMPONENT", "PAD", "LINE", "POLYLINE"):
        if t in samples:
            print(f"  [{t}] {samples[t]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
