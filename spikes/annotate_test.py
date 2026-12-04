"""找编号(annotate/designator)相关接口，并把未编号器件编上号，看是否进网表。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PAGE = "eb0ced0be71dab96"

JS = """
const page = __PAGE__;
await eda.dmt_EditorControl.openDocument(page);

const hits = {};
for (const ns of ["sch_PrimitiveComponent", "sch_Document", "dmt_Schematic", "sch_Project"]) {
  if (!eda[ns]) continue;
  const s = new Set();
  let p = eda[ns];
  while (p && p !== Object.prototype) {
    Object.getOwnPropertyNames(p).forEach(k => s.add(k));
    p = Object.getPrototypeOf(p);
  }
  hits[ns] = [...s].filter(k => /annot|designat|number|renam/i.test(k)).sort();
}

// 找未编号器件
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
const unnumbered = comps.filter(c => !c.designator || /\\?/.test(String(c.designator)));

const out = { hits: hits, unnumberedCount: unnumbered.length,
              unnumbered: unnumbered.slice(0, 3).map(c => ({ id: c.primitiveId, des: c.designator || null })) };

// 尝试用 modify 设置 designator
if (unnumbered.length) {
  const target = unnumbered[0];
  const tries = [];
  for (const prop of ["designator", "Designator", "reference"]) {
    try {
      const r = await eda.sch_PrimitiveComponent.modify(target.primitiveId, { [prop]: "U99" });
      tries.push({ prop: prop, ok: !!r });
    } catch (e) {
      tries.push({ prop: prop, err: String((e && e.message) || e).slice(0, 90) });
    }
  }
  out.modifyTries = tries;
  const after = await eda.sch_PrimitiveComponent.getAll() || [];
  const same = after.find(c => c.primitiveId === target.primitiveId);
  out.designatorAfter = same ? (same.designator || null) : null;
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(PAGE)), timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1800])
    return 0


if __name__ == "__main__":
    sys.exit(main())
