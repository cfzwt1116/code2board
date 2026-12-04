"""实跑：把 case1 的模块按知识库检索词放到原理图上，验证副作用（器件数增量）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402
from code2board.kb.loader import load_module  # noqa: E402
from code2board.synth.place import place_modules  # noqa: E402

PAGE = "eb0ced0be71dab96"
MODULES = ["buzzer_active", "potentiometer", "usb_uart_debug"]


def main() -> int:
    ed = Editor()
    schematic.open_page(ed, PAGE)

    before = ed.invoke("return ((await eda.sch_PrimitiveComponent.getAll()) || []).length;")
    specs = [load_module(m) for m in MODULES]
    results = place_modules(ed, specs, start_x=900, start_y=900)
    after = ed.invoke("return ((await eda.sch_PrimitiveComponent.getAll()) || []).length;")

    print(f"器件数: {before} -> {after}")
    for r in results:
        mark = "OK  " if r.ok else "FAIL"
        print(f"  [{mark}] {r.module_id:18s} -> {r.device_name}  ({r.reason or 'added'})")
    print(json.dumps([r.as_dict() for r in results], ensure_ascii=False)[:600])
    return 0 if all(r.ok for r in results) else 2


if __name__ == "__main__":
    sys.exit(main())
