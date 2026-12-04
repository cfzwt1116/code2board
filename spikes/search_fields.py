"""探测 lib_Device.search() 返回对象的字段结构（找稳定的料号标识）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const qs = ["按键", "0.96 OLED I2C 模块"];
const out = [];
for (const q of qs) {
  const r = await eda.lib_Device.search(q);
  const arr = Array.isArray(r) ? r : ((r && (r.devices || r.items)) || []);
  const row = { query: q, count: arr.length, first: null, keys: null };
  if (arr.length) {
    const d = arr[0];
    row.keys = Object.keys(d).sort();
    const flat = {};
    for (const k of Object.keys(d)) {
      const v = d[k];
      if (v === null || typeof v !== "object") flat[k] = v;
      else if (Array.isArray(v)) flat[k] = "[array " + v.length + "]";
      else flat[k] = "[obj]";
    }
    row.first = flat;
  }
  out.push(row);
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=180_000)
    for row in v or []:
        print(f"\n=== query={row['query']} 命中 {row['count']} ===")
        print("字段:", row.get("keys"))
        print("值:", json.dumps(row.get("first"), ensure_ascii=False)[:700])
    return 0


if __name__ == "__main__":
    sys.exit(main())
