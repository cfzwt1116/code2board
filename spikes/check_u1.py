from __future__ import annotations

import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

ed = Editor()
nets = schematic.pin_nets(ed)
u1 = next((pins for ref, pins in nets.items() if len(pins) == 57), None)
if not u1:
    print("no 57-pin comp")
    raise SystemExit(1)
nonempty = {k: v for k, v in u1.items() if v}
print("non-empty nets:", nonempty)
print("pin7:", repr(u1.get("7")))
