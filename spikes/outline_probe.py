"""列出 eda 的所有命名空间，找板框/铺铜/焊盘相关的入口。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = { rootKeys: [], ns: {} };
const collect = (obj) => {
  const s = new Set();
  let p = obj;
  while (p && p !== Object.prototype) {
    Object.getOwnPropertyNames(p).forEach(k => s.add(k));
    p = Object.getPrototypeOf(p);
  }
  return [...s];
};

try {
  out.rootKeys = Object.getOwnPropertyNames(eda).filter(k => /^(pcb|sch|dmt|lib|sys)_/.test(k)).sort();
} catch (e) {
  out.rootErr = String((e && e.message) || e).slice(0, 120);
}

for (const ns of ["pcb_PrimitiveBoardOutline", "pcb_BoardOutline", "pcb_Board",
                  "pcb_PrimitiveRegion", "pcb_PrimitiveFill", "pcb_PrimitivePour",
                  "pcb_PrimitivePad", "pcb_PrimitiveVia", "pcb_PrimitiveString"]) {
  out.ns[ns] = eda[ns] ? collect(eda[ns]).slice(0, 20) : null;
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=120_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
