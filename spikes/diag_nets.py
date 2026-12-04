"""诊断：网表里到底有哪些 ref、各有多少引脚、是否含目标网络。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

TARGETS = {"USART1_TX", "I2C1_SCL", "KEY", "LED", "I2C1_SDA", "USART1_RX"}


def main() -> int:
    ed = Editor()
    ed.invoke(
        'await eda.dmt_EditorControl.openDocument("eb0ced0be71dab96"); return 1;',
        timeout_ms=60_000,
    )
    nets = schematic.pin_nets(ed)
    rows = []
    for ref, pins in nets.items():
        vals = set(pins.values())
        rows.append(
            {
                "ref": ref,
                "pinCount": len(pins),
                "hit": sorted(vals & TARGETS),
                "netSample": sorted(v for v in vals if v)[:4],
            }
        )
    print(json.dumps(rows, ensure_ascii=False, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
