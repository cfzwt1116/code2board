"""定位 createNetLabel 的正确锚点方向：四方向各打一个不同名网络，用网表计数判定。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const page = __PAGE__;
const out = { dirs: [] };
await eda.dmt_EditorControl.openDocument(page);

const devs = await eda.lib_Device.getByLcscIds(["C8734"]);
const c = await eda.sch_PrimitiveComponent.create(devs[0], 700, 400);
if (!c) { out.error = "create 空"; return out; }
out.compId = c.primitiveId;

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
const p = pins.find(q => String(q.pinName) === "PB6");
if (!p) { out.error = "无 PB6"; return out; }
out.pin = { x: p.x, y: p.y, rotation: p.rotation, pinLength: p.pinLength, pinNumber: p.pinNumber };
out.rotationHistogram = pins.reduce((m, q) => { m[q.rotation] = (m[q.rotation] || 0) + 1; return m; }, {});

const L = p.pinLength || 10;
const count = (s, net) => (typeof s === "string" ? s : JSON.stringify(s)).split(net).length - 1;

const dirs = [
  { name: "N_left", dx: -1, dy: 0 },
  { name: "N_right", dx: 1, dy: 0 },
  { name: "N_up", dx: 0, dy: -1 },
  { name: "N_down", dx: 0, dy: 1 },
];
for (const d of dirs) {
  const net = d.name;
  const ax = p.x + d.dx * L;
  const ay = p.y + d.dy * L;
  let created = false;
  try {
    created = !!(await eda.sch_PrimitiveAttribute.createNetLabel(ax, ay, net));
  } catch (e) {
    out.dirs.push({ name: d.name, created: false, err: String((e && e.message) || e).slice(0, 80) });
    continue;
  }
  const nl = await eda.sch_Netlist.getNetlist();
  out.dirs.push({ name: d.name, anchor: [ax, ay], created, inNetlist: count(nl, net) });
}
return out;
"""


def main() -> int:
    page = sys.argv[1] if len(sys.argv) > 1 else "eb0ced0be71dab96"
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(page)), timeout_ms=240_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
