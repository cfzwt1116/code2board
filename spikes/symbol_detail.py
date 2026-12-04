"""新怀疑点：多 part 符号（subPartName）导致标签连不上。

读 C8734 与 C2040 的 subPartName 和 componentDetail，对比结构差异。
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

PAGE = "eb0ced0be71dab96"

JS = """
const page = __PAGE__;
await eda.dmt_EditorControl.openDocument(page);
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
const out = [];

for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length !== 57 && pins.length !== 48) continue;
  const row = {
    id: c.primitiveId,
    designator: c.designator || null,
    pinCount: pins.length,
    subPartName: c.subPartName ?? null,
    componentType: c.componentType ?? null,
  };
  try {
    const d = await eda.sch_PrimitiveComponent.getComponentDetail(c.primitiveId);
    row.detailKeys = d ? Object.keys(d).slice(0, 25) : null;
    row.detail = d ? JSON.stringify(d).slice(0, 500) : null;
  } catch (e) {
    row.detailErr = String((e && e.message) || e).slice(0, 120);
  }
  out.push(row);
  if (out.length >= 3) break;
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(PAGE)), timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
