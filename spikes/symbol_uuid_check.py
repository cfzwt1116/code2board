"""验证 symbolUuid 在 search 结果与页上器件之间是否一致（幂等匹配的回退方案前提）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
await eda.dmt_EditorControl.openDocument("fbac678afd984b09");
const out = {};

// search 侧
const r = await eda.lib_Device.search("0.96 OLED I2C 模块");
const arr = Array.isArray(r) ? r : ((r && (r.devices || r.items)) || []);
const d = arr[0] || {};
out.search = { name: d.name || null, symbolUuid: d.symbolUuid || null,
               supplierId: d.supplierId || null, uuid: d.uuid || null };

// 页上侧
const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
const oleds = cs.filter(c => String(c.subPartName || "").toUpperCase().includes("OLED"));
out.onPage = oleds.map(c => ({
  des: c.designator || null,
  subPartName: c.subPartName || null,
  manufacturerId: c.manufacturerId || null,
  supplierId: c.supplierId || null,
  symbolUuid: (c.symbol && (c.symbol.uuid || c.symbol.id)) || null,
  symKeys: c.symbol ? Object.keys(c.symbol).slice(0, 8) : null,
}));
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
