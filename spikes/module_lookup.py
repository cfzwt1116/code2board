"""探测：按模块检索词能否搜到"有封装"的器件（决定外设自动放置是否可行）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const queries = __Q__;
const out = [];
for (const q of queries) {
  const row = { query: q, count: 0, sample: [] };
  try {
    const r = await eda.lib_Device.search(q);
    const arr = Array.isArray(r) ? r : ((r && (r.devices || r.items)) || []);
    row.count = arr.length;
    for (const d of arr.slice(0, 4)) {
      const props = d.otherProperty || {};
      row.sample.push({
        name: d.name || null,
        lcsc: props["Supplier Part"] || null,
        symbolUuid: d.symbolUuid || null,
        footprintUuid: d.footprintUuid || null,
        hasBoth: !!(d.symbolUuid && d.footprintUuid),
      });
    }
  } catch (e) {
    row.err = String((e && e.message) || e).slice(0, 120);
  }
  out.push(row);
}
return out;
"""


def main() -> int:
    queries = [
        "0.96 OLED I2C 模块",
        "SHT30 温湿度模块 I2C",
        "按键模块 轻触",
        "LED 模块 3mm",
        "DHT11 温湿度模块",
    ]
    ed = Editor()
    v = ed.invoke(JS.replace("__Q__", json.dumps(queries, ensure_ascii=False)), timeout_ms=240_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
