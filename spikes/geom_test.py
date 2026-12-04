"""验证几何对象可读性：wire / attribute 是否带坐标，能否用来自己推网络。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

PAGE = "eb0ced0be71dab96"

JS = """
const page = __PAGE__;
await eda.dmt_EditorControl.openDocument(page);
const out = {};

const trim = (o, n) => {
  try { return JSON.parse(JSON.stringify(o).slice(0, n)); } catch (e) { return "<unserializable>"; }
};

try {
  const w = await eda.sch_PrimitiveWire.getAll();
  out.wireCount = Array.isArray(w) ? w.length : null;
  out.wireSample = Array.isArray(w) ? trim(w.slice(0, 3), 700) : null;
} catch (e) { out.wireErr = String((e && e.message) || e).slice(0, 120); }

try {
  const a = await eda.sch_PrimitiveAttribute.getAll();
  out.attrCount = Array.isArray(a) ? a.length : null;
  out.attrSample = Array.isArray(a) ? trim(a.slice(0, 3), 700) : null;
} catch (e) { out.attrErr = String((e && e.message) || e).slice(0, 120); }

try {
  const c = await eda.sch_PrimitiveComponent.getAll();
  out.compCount = Array.isArray(c) ? c.length : null;
} catch (e) {}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(PAGE)), timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
