"""官方语义验证：NetLabel 用于「给导线命名」。先拉 Wire，再把标签落在导线中点上，看引脚 net 是否被赋值。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PAGE = "eb0ced0be71dab96"
NET = "I2C1_SCL"

JS = """
const page = __PAGE__;
const net = __NET__;
await eda.dmt_EditorControl.openDocument(page);

// 取一个 48 脚 C8734 器件上的 PB6
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let pin = null, cid = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length !== 48) continue;
  const p = pins.find(q => String(q.pinName) === "PB6");
  if (p) { pin = p; cid = c.primitiveId; break; }
}
if (!pin) return { error: "找不到 48 脚的 PB6" };

const L = pin.pinLength || 10;
const dx = { 0: -1, 90: 0, 180: 1, 270: 0 }[pin.rotation] ?? -1;
const dy = { 0: 0, 90: -1, 180: 0, 270: 1 }[pin.rotation] ?? 0;
const x1 = pin.x + dx * L, y1 = pin.y + dy * L;
const x2 = pin.x + dx * L * 5, y2 = pin.y + dy * L * 5;

const w = await eda.sch_PrimitiveWire.create([x1, y1, x2, y2], "");
const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
const lbl = await eda.sch_PrimitiveAttribute.createNetLabel(mx, my, net);

return { compId: cid, pinNumber: String(pin.pinNumber), pinName: pin.pinName, rotation: pin.rotation,
         wire: !!w, wireErr: w ? null : "wire 空", label: !!lbl, labelAt: [mx, my], line: [x1, y1, x2, y2] };
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(PAGE)).replace("__NET__", json.dumps(NET)), timeout_ms=240_000)
    print("执行:", json.dumps(v, ensure_ascii=False))
    if v.get("error"):
        return 1

    ed.invoke("return await eda.sch_Document.save();")
    nets = schematic.pin_nets(ed)
    hits = {ref: pins.get(v["pinNumber"]) for ref, pins in nets.items() if v["pinNumber"] in pins}
    print("该引脚在各 ref 的 net:", json.dumps(hits, ensure_ascii=False))
    ok = NET in hits.values()
    print("结论:", "Wire + NetLabel 组合生效 ✅" if ok else "仍无 net ❌")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
