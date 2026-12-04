"""查干净 PCB 上实际有哪些器件（对比 BOM 只有 1 行的问题）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "31cdc1a34302098e"
PAGE = "fbac678afd984b09"


def main() -> int:
    ed = Editor()

    sch = ed.invoke(
        f'await eda.dmt_EditorControl.openDocument({json.dumps(PAGE)});'
        "const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];"
        "return cs.map(c => ({ id: c.primitiveId, des: c.designator || null }));"
    )
    print(f"原理图页器件 {len(sch or [])} 个:")
    for c in sch or []:
        print(f"   {c['des']}  {c['id']}")

    pcb.open_pcb(ed, PCB_UUID)
    comps = ed.invoke("const cs = (await eda.pcb_PrimitiveComponent.getAll()) || [];"
                      "return cs.map(c => ({ id: c.primitiveId, des: c.designator || null }));")
    print(f"\nPCB 器件 {len(comps or [])} 个:")
    for c in comps or []:
        print(f"   {c['des']}  {c['id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
