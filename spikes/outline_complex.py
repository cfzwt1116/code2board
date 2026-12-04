"""决定性问题：用 createComplexPolygon（带 getSource）而非 createPolygon，再试 Region/Polyline。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = {};
await eda.dmt_EditorControl.openDocument(__PCB__);

const OUTLINE_LAYER = 11;
const beforeRegion = ((await eda.pcb_PrimitiveRegion.getAll()) || []).length;
const beforePoly = ((await eda.pcb_PrimitivePolyline.getAll()) || []).length;
out.before = { region: beforeRegion, polyline: beforePoly };

// 关键：createComplexPolygon 返回带 getSource/addSource 的对象
const cp = eda.pcb_MathPolygon.createComplexPolygon(['R', 1000, 1000, 3000, 2000, 0, 0]);
out.cpType = cp === null ? "null" : typeof cp;
out.cpMethods = cp ? Object.getOwnPropertyNames(Object.getPrototypeOf(cp)).slice(0, 12) : null;
out.hasGetSource = cp && typeof cp.getSource === "function";

try {
  const r = await eda.pcb_PrimitiveRegion.create(OUTLINE_LAYER, cp);
  out.regionOk = !!r;
} catch (e) {
  out.regionErr = String((e && e.message) || e).slice(0, 180);
}

try {
  const p = await eda.pcb_PrimitivePolyline.create(OUTLINE_LAYER, cp, 10);
  out.polyOk = !!p;
} catch (e) {
  out.polyErr = String((e && e.message) || e).slice(0, 180);
}

out.after = {
  region: ((await eda.pcb_PrimitiveRegion.getAll()) || []).length,
  polyline: ((await eda.pcb_PrimitivePolyline.getAll()) || []).length,
};
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PCB__", json.dumps("593b6be0768de50d")), timeout_ms=300_000)
    brief = {
        k: v.get(k)
        for k in ("before", "cpType", "cpMethods", "hasGetSource",
                  "regionOk", "regionErr", "polyOk", "polyErr", "after")
    }
    print(json.dumps(brief, ensure_ascii=False, indent=1)[:1800])
    return 0


if __name__ == "__main__":
    sys.exit(main())
