"""探测 dmt_Panel / dmt_Event / pcb_SelectControl 是否有可编程的 UI 命令入口（板框的最后一条路）。"""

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
for (const ns of ["dmt_Panel", "dmt_Event", "pcb_SelectControl", "pcb_Event",
                  "dmt_EditorControl", "sys_FileManager", "pcb_PrimitiveObject"]) {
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
        else:
            print(f"{ns} ({len(methods)}): {', '.join(methods)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
