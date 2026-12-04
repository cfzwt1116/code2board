"""探测 sch_PrimitiveComponent.getAll() 返回对象里哪些字段能标识器件型号。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
await eda.dmt_EditorControl.openDocument("fbac678afd984b09");
const cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
const out = { count: cs.length, sample: [] };
for (const c of cs.slice(0, 4)) {
  const keys = Object.keys(c).sort();
  const row = { keys: keys };
  for (const k of keys) {
    const v = c[k];
    if (v === null || typeof v !== "object") row[k] = v;
    else if (Array.isArray(v)) row[k] = "[array " + v.length + "]";
    else row[k] = "[obj]";
  }
  out.sample.push(row);
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=120_000)
    print("器件数:", v.get("count"))
    for s in (v.get("sample") or [])[:3]:
        keys = s.pop("keys")
        print("\n字段:", keys)
        print("值:", json.dumps(s, ensure_ascii=False)[:600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
