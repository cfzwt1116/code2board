"""给 PCB 焊盘设同一个网络，造出两端网络，再试自动布线。

思路：原理图侧打通网络不稳定（round 9-28 的教训），但 PCB 侧焊盘 net 是可靠可读的。
如果 pcb_PrimitivePad.modify 能写 net，就能直接造出可布线的网络。
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = {};
await eda.dmt_EditorControl.openDocument(__PCB__);

const collect = (obj) => {
  const s = new Set();
  let p = obj;
  while (p && p !== Object.prototype) {
    Object.getOwnPropertyNames(p).forEach(k => s.add(k));
    p = Object.getPrototypeOf(p);
  }
  return [...s].filter(k => k !== "constructor").sort();
};
out.padMethods = eda.pcb_PrimitivePad ? collect(eda.pcb_PrimitivePad) : null;

// 找一个 48 脚器件的两个空焊盘
const comps = (await eda.pcb_PrimitiveComponent.getAll()) || [];
let target = null, pads = [];
for (const c of comps) {
  const ps = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId)) || [];
  if (ps.length === 48) { target = c; pads = ps; break; }
}
if (!target) { out.error = "PCB 上没有 48 脚器件"; return out; }

const free = pads.filter(p => !p.net).slice(0, 2);
out.freePads = free.map(p => ({ id: p.primitiveId, num: p.padNumber, x: p.x, y: p.y }));

const hex = "1A2B";
let modified = 0;
for (const p of free) {
  try {
    const r = await eda.pcb_PrimitivePad.modify(p.primitiveId, { net: "ROUTE_TEST" });
    if (r) modified++;
  } catch (e) {
    out.modifyErr = String((e && e.message) || e).slice(0, 150);
    break;
  }
}
out.modified = modified;

// 回读确认
const ps2 = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(target.primitiveId)) || [];
out.afterNets = ps2.filter(p => p.net).map(p => p.padNumber + ":" + p.net);

// 试自动布线
try {
  out.autoRoute = await eda.pcb_Document.autoRouting();
} catch (e) {
  out.autoRouteErr = String((e && e.message) || e).slice(0, 150);
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PCB__", json.dumps("593b6be0768de50d")), timeout_ms=300_000)
    brief = {
        k: v.get(k)
        for k in ("padMethods", "error", "freePads", "modified", "modifyErr", "afterNets",
                  "autoRoute", "autoRouteErr")
    }
    print(json.dumps(brief, ensure_ascii=False, indent=1)[:2200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
