"""探测 pcb_PrimitivePolyline（板框候选）与 pcb_Dfm（可制造性）的方法。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const collect = (obj) => {
  const s = new Set();
  let p = obj;
  while (p && p !== Object.prototype) {
    Object.getOwnPropertyNames(p).forEach(k => s.add(k));
    p = Object.getPrototypeOf(p);
  }
  return [...s];
};
const pick = (ns, re) => eda[ns] ? collect(eda[ns]).filter(m => re.test(m)) : null;

return {
  polyline: pick("pcb_PrimitivePolyline", /create|getAll|modify|delete|Board|outline/i),
  dfm: pick("pcb_Dfm", /.*/).slice(0, 25),
  layer: pick("pcb_Layer", /get|list|board|outline/i).slice(0, 20),
  lineAll: (await eda.pcb_PrimitiveLine.getAll() || []).length,
  polylineAll: eda.pcb_PrimitivePolyline && eda.pcb_PrimitivePolyline.getAll
    ? (await eda.pcb_PrimitivePolyline.getAll() || []).length : null,
};
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=120_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
