"""验证 Wire 路线：用 sch_PrimitiveWire.create(line, net) 直接连线并带网名，看是否进网表。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const page = __PAGE__;
const out = {};
await eda.dmt_EditorControl.openDocument(page);

const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null, pin = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  const p = pins.find(x => String(x.pinName) === "PB6");
  if (p) { target = c; pin = p; break; }
}
if (!pin) { out.error = "页上找不到 PB6"; return out; }

const L = pin.pinLength || 10;
const x1 = pin.x - L, y1 = pin.y;
const x2 = pin.x - 3 * L, y2 = pin.y;
out.pin = { x: pin.x, y: pin.y, rotation: pin.rotation, L: L, compId: target.primitiveId };
out.line = [x1, y1, x2, y2];

try {
  const w = await eda.sch_PrimitiveWire.create([x1, y1, x2, y2], "I2C1_SCL");
  out.wire = !!w;
  out.wireKeys = w ? Object.keys(w).slice(0, 15) : null;
} catch (e) {
  out.wireErr = String((e && e.message) || e).slice(0, 160);
}

const nl = await eda.sch_Netlist.getNetlist();
const s = typeof nl === "string" ? nl : JSON.stringify(nl);
out.inNetlist = s.split("I2C1_SCL").length - 1;
out.netlistLen = s.length;
return out;
"""


def main() -> int:
    page = sys.argv[1] if len(sys.argv) > 1 else "eb0ced0be71dab96"
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(page)), timeout_ms=240_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
