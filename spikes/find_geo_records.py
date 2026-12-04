"""打印带坐标的图元的完整记录行（头 + 体），用于推断板框实例的记录格式。"""

from __future__ import annotations

import json
from pathlib import Path

SRC = Path(r"D:\code2board\runs\pcb_source_dump.txt")


def main() -> int:
    lines = [ln for ln in SRC.read_text(encoding="utf-8").splitlines() if ln.strip()]
    shown = 0

    for ln in lines:
        parts = [p.strip().rstrip("|") for p in ln.split("||")]
        if len(parts) != 2:
            continue
        head_s, body_s = parts
        if not (head_s.startswith("{") and body_s.startswith("{")):
            continue
        try:
            head = json.loads(head_s)
            body = json.loads(body_s)
        except json.JSONDecodeError:
            continue
        if "layerId" in body and ("x" in body or "points" in body):
            print(f"head: {json.dumps(head, ensure_ascii=False)[:180]}")
            print(f"body: {json.dumps(body, ensure_ascii=False)[:280]}")
            print()
            shown += 1
            if shown >= 4:
                break

    if shown == 0:
        print("没找到带坐标的完整记录")
    return 0


if __name__ == "__main__":
    main()
