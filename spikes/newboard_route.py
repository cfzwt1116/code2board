"""在新干净板上试 autoLayout + autoRouting（之前只在旧板上试过）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "7f25fdbbe3961458"


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)

    v = ed.invoke(
        "const out = {};"
        "const n = () => ((eda.pcb_PrimitiveComponent.getAll()) || []).length;"
        "out.beforeCount = ((await eda.pcb_PrimitiveComponent.getAll()) || []).length;"
        "try { out.layout = await eda.pcb_Document.autoLayout(); }"
        "catch (e) { out.layoutErr = String((e && e.message) || e).slice(0, 150); }"
        "try { out.route = await eda.pcb_Document.autoRouting(); }"
        "catch (e) { out.routeErr = String((e && e.message) || e).slice(0, 150); }"
        "try { out.drc = await eda.pcb_Drc.getDrcResult(); }"
        "catch (e) { out.drcErr = String((e && e.message) || e).slice(0, 150); }"
        "const lines = (await eda.pcb_PrimitiveLine.getAll()) || [];"
        "out.trackCount = lines.length;"
        "return out;",
        timeout_ms=600_000,
    )
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1800])
    return 0


if __name__ == "__main__":
    sys.exit(main())
