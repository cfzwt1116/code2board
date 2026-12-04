"""列出 pcb_Document / dmt_SourcePcb / dmt_Pcb 的全部方法，找板框的可能入口。"""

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
  return [...s].filter(k => k !== "constructor").sort();
};
const out = {};
for (const ns of ["pcb_Document", "dmt_SourcePcb", "dmt_Pcb", "pcb_MathPolygon", "pcb_PrimitiveRegion"]) {
  out[ns] = eda[ns] ? collect(eda[ns]) : null;
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=120_000)
    for ns, methods in (v or {}).items():
        if methods is None:
            print(f"{ns}: (不存在)")
            continue
        print(f"{ns} ({len(methods)}):")
        print("  " + ", ".join(methods))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
