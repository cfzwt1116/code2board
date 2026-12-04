"""决定性问题：C8734 上打标签，是否会生成 wire？

有 wire → 连接真实存在（此前只是 netlist 不更新）
无 wire → 该符号不接受标签连线
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402
from code2board.verify.net_from_geometry import (  # noqa: E402
    nets_from_geometry,
    pins_from_raw,
    wires_from_raw,
)

PAGE = "eb0ced0be71dab96"
NET = "C8734_TEST"

JS = """
const page = __PAGE__;
const net = __NET__;
await eda.dmt_EditorControl.openDocument(page);
const out = {};

const wires0 = await eda.sch_PrimitiveWire.getAll() || [];
out.wireBefore = wires0.length;

const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null, pin = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length !== 48) continue;
  const p = pins.find(q => String(q.pinName) === "PB6");
  if (p) { target = c; pin = p; break; }
}
if (!pin) return { error: "找不到 48 脚的 PB6" };

out.compId = target.primitiveId;
out.pinNumber = String(pin.pinNumber);
out.pinRotation = pin.rotation;
out.pinAt = [pin.x, pin.y];

const L = pin.pinLength || 10;
const dx = { 0: -1, 90: 0, 180: 1, 270: 0 }[pin.rotation] ?? -1;
const dy = { 0: 0, 90: -1, 180: 0, 270: 1 }[pin.rotation] ?? 0;
out.anchor = [pin.x + dx * L, pin.y + dy * L];
out.label = !!(await eda.sch_PrimitiveAttribute.createNetLabel(out.anchor[0], out.anchor[1], net));
await eda.sch_Document.save();

const wires1 = await eda.sch_PrimitiveWire.getAll() || [];
out.wireAfter = wires1.length;
out.newWires = wires1.filter(w => (w.net || "") === net).length;
out.pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(target.primitiveId) || [];
out.wires = wires1;
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(PAGE)).replace("__NET__", json.dumps(NET)), timeout_ms=240_000)
    if v.get("error"):
        print("错误:", v["error"])
        return 1

    print(f"wire 数: {v['wireBefore']} → {v['wireAfter']}（新增同名 {v['newWires']} 条）")
    print(f"标签创建返回: {v['label']}  引脚: {v['pinNumber']} rotation={v['pinRotation']} anchor={v['anchor']}")

    pins = pins_from_raw(v["pins"])
    wires = wires_from_raw(v["wires"])
    nets = nets_from_geometry(pins, wires)
    print("几何推导该器件引脚网络:", json.dumps(nets, ensure_ascii=False))

    if v["wireAfter"] > v["wireBefore"]:
        print("结论: 标签生成了 wire —— 连接真实存在 ✅")
        return 0
    print("结论: 标签未生成 wire —— 该符号不接受标签连线 ❌")
    return 2


if __name__ == "__main__":
    sys.exit(main())
