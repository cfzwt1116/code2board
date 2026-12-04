"""列出当前原理图页上的全部器件（只读），为清理做准备。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
await eda.dmt_EditorControl.openDocument(__PAGE__);
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];
const out = [];
for (const c of comps) {
  let pins = 0;
  try {
    pins = ((await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || []).length;
  } catch (e) { pins = -1; }
  out.push({
    id: c.primitiveId,
    des: c.designator || null,
    name: c.name || c.deviceName || null,
    x: c.x, y: c.y, pins: pins,
  });
}
return { total: out.length, comps: out };
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps("eb0ced0be71dab96")), timeout_ms=180_000)
    print("器件数:", v.get("total"))
    for c in v.get("comps") or []:
        print(f"  {str(c['des']):10s} {str(c['name'])[:32]:34s} pins={c['pins']:3d} "
              f"({c['x']}, {c['y']})  id={c['id']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
