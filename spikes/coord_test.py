"""新假设：器件放得太远超出图纸范围，导致不参与网表计算。

把 C8734 放到图纸原点附近（150,150），PB6 打标签，再读 pins[].net。
"""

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

const devs = await eda.lib_Device.getByLcscIds(["C8734"]);
if (!devs || !devs.length) return { error: "查不到 C8734" };
const c = await eda.sch_PrimitiveComponent.create(devs[0], 150, 150);
if (!c) return { error: "create 空" };

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
const p = pins.find(q => String(q.pinName) === "PB6");
if (!p) return { error: "无 PB6" };

const L = p.pinLength || 10;
const dx = { 0: -1, 90: 0, 180: 1, 270: 0 }[p.rotation] ?? -1;
const dy = { 0: 0, 90: -1, 180: 0, 270: 1 }[p.rotation] ?? 0;
const lbl = await eda.sch_PrimitiveAttribute.createNetLabel(p.x + dx * L, p.y + dy * L, net);

return { compId: c.primitiveId, designator: c.designator || null, pinNumber: String(p.pinNumber),
         pinAt: [p.x, p.y], rotation: p.rotation, label: !!lbl };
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
    print("该引脚 net:", json.dumps(hits, ensure_ascii=False))
    ok = NET in hits.values()
    print("结论:", "原点附近生效 ✅（之前是坐标越界）" if ok else "原点附近仍不生效 ❌")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
