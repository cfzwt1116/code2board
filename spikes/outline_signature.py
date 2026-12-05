"""只读：打印板框相关 create 函数的真实参数签名，不修改工程。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from code2board.eda.editor import Editor  # noqa: E402

JS = r"""
const sig = (f) => {
  if (typeof f !== "function") return String(typeof f);
  let s = ""; try { s = String(f); } catch (e) { s = "toString failed: " + e; }
  const m = s.match(/^[^(]*\(([^)]*)\)/);
  return { length: f.length, params: m ? m[1].slice(0, 200) : s.slice(0, 200) };
};
const out = {};
for (const [cls, fn] of [
  ["pcb_PrimitivePolyline", "create"], ["pcb_PrimitiveRegion", "create"],
  ["pcb_PrimitiveLine", "create"], ["pcb_PrimitiveFill", "create"],
  ["pcb_MathPolygon", "createPolygon"], ["pcb_MathPolygon", "createComplexPolygon"],
]) {
  const o = eda[cls];
  out[cls + "." + fn] = o ? sig(o[fn] && o[fn].bind ? o[fn] : o[fn]) : "missing";
}
out.doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return out;
"""

if __name__ == "__main__":
    print(json.dumps(Editor().invoke(JS), ensure_ascii=False, indent=1))
