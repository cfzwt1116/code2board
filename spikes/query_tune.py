"""为 SHT30 找能命中有封装器件的检索词，并顺手测 DHT11 / 继电器 / 蜂鸣器 / 电位器。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const qs = __Q__;
const out = [];
for (const q of qs) {
  const row = { q: q, total: 0, good: 0, first: null, err: null };
  try {
    const r = await eda.lib_Device.search(q);
    const arr = Array.isArray(r) ? r : ((r && (r.devices || r.items)) || []);
    row.total = arr.length;
    const good = arr.filter(d => d.symbolUuid && d.footprintUuid);
    row.good = good.length;
    if (good.length) row.first = { name: good[0].name || null, lcsc: (good[0].otherProperty || {})["Supplier Part"] || null };
  } catch (e) {
    row.err = String((e && e.message) || e).slice(0, 80);
  }
  out.push(row);
}
return out;
"""


def main() -> int:
    qs = [
        "有源蜂鸣器模块 5V", "有源蜂鸣器", "蜂鸣器",
        "电位器模块 10k", "电位器 10k", "电位器",
        "CH340 模块 USB 转 TTL", "CH340", "USB转TTL",
        "继电器模块", "继电器", "JQC-3FF", "SRD-05VDC",
    ]
    ed = Editor()
    v = ed.invoke(JS.replace("__Q__", json.dumps(qs, ensure_ascii=False)), timeout_ms=300_000)
    for row in v or []:
        print(f"{row['q']:16s} 命中 {row['total']:2d}  有封装 {row['good']:2d}  {row.get('first') or ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
