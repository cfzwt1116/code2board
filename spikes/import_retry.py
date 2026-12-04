"""单独再调一次 importChanges，看是否能导入原理图上的其余器件。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "31cdc1a34302098e"
SCH_UUID = "c1dbdddf64e322b5"   # 该 PCB 关联的 schematic


def count(ed: Editor) -> int:
    return int(ed.invoke("return ((await eda.pcb_PrimitiveComponent.getAll()) || []).length;") or 0)


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)
    print("导入前 PCB 器件数:", count(ed))

    for i in range(2):
        try:
            v = ed.invoke(
                "const [sch, force] = " + json.dumps([SCH_UUID, True]) + ";"
                "const before = ((await eda.pcb_PrimitiveComponent.getAll()) || []).length;"
                "const r = await eda.pcb_Document.importChanges(sch, force);"
                "const after = ((await eda.pcb_PrimitiveComponent.getAll()) || []).length;"
                "return { r: r, before: before, after: after };",
                timeout_ms=240_000,
            )
            print(f"第 {i + 1} 次 import -> {json.dumps(v, ensure_ascii=False)}")
        except Exception as e:  # noqa: BLE001
            print(f"第 {i + 1} 次 import 异常: {e}")
    print("导入后 PCB 器件数:", count(ed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
