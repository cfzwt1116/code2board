"""离线分析导出的 PCB 源文本：找板框图元应该长什么样。"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

SRC = Path(r"D:\code2board\runs\pcb_source_dump.txt")


def parse(path: Path):
    objs = []
    for ln in path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        for part in ln.split("||"):
            part = part.strip().rstrip("|")
            if part.startswith("{"):
                try:
                    objs.append(json.loads(part))
                except json.JSONDecodeError:
                    pass
    return objs


def main() -> int:
    objs = parse(SRC)
    print(f"解析出 {len(objs)} 个对象\n")

    prims = [o for o in objs if o.get("type") == "PRIMITIVE"]
    print(f"PRIMITIVE {len(prims)} 个，前 4 个：")
    for o in prims[:4]:
        print("  " + json.dumps(o, ensure_ascii=False)[:260])

    layers = [o for o in objs if o.get("type") == "LAYER"]
    print(f"\nLAYER {len(layers)} 个，含 OUTLINE 的：")
    for o in layers:
        s = json.dumps(o, ensure_ascii=False)
        if "OUTLINE" in s.upper():
            print("  " + s[:260])

    kinds = Counter(o.get("primitiveType") or o.get("kind") or o.get("name") or "?"
                    for o in prims)
    print("\nPRIMITIVE 里的类型分布：")
    for k, n in kinds.most_common():
        print(f"  {k:20s} x{n}")

    # 看看 PAD_NET 样本（网络是怎么存的）
    pads = [o for o in objs if o.get("type") == "PAD_NET"]
    if pads:
        print(f"\nPAD_NET 样本（共 {len(pads)}）：")
        print("  " + json.dumps(pads[0], ensure_ascii=False)[:300])
    return 0


if __name__ == "__main__":
    main()
