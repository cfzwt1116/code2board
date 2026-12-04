"""对照实验 v2：在 C2040 的**空引脚**上用 Wire 连一条网络，看 pins[].net 是否被赋值。

v1 的教训：选的引脚已经被 NetLabel 连了 SDA_TEST，新增 Wire 不会覆盖已有网络。
必须挑 net 为空的引脚。
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PAGE = "eb0ced0be71dab96"
NET = "W_TEST"

JS = """
const page = __PAGE__;
const net = __NET__;
const wantPin = __PIN__;
const freePins = __FREE__;
await eda.dmt_EditorControl.openDocument(page);

const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null, pin = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length !== 57) continue;
  target = c;
  // 优先选 rotation===0 的空引脚（方向已知：端点 = x - pinLength）
  pin = pins.find(p => freePins.includes(String(p.pinNumber)) && p.rotation === 0)
     || pins.find(p => freePins.includes(String(p.pinNumber)));
  break;
}
if (!pin) return { error: "找不到目标引脚 " + wantPin };

const L = pin.pinLength || 10;
const dx = { 0: -1, 1: 0, 2: 1, 3: 0 }[pin.rotation] ?? -1;
const dy = { 0: 0, 1: -1, 2: 0, 3: 1 }[pin.rotation] ?? 0;
const x1 = pin.x + dx * L, y1 = pin.y + dy * L;
const x2 = pin.x + dx * L * 3, y2 = pin.y + dy * L * 3;
const w = await eda.sch_PrimitiveWire.create([x1, y1, x2, y2], net);
return { compId: target.primitiveId, pinNumber: String(pin.pinNumber), pinName: pin.pinName,
         rotation: pin.rotation, line: [x1, y1, x2, y2], wire: !!w };
"""


def main() -> int:
    ed = Editor()
    nets = schematic.pin_nets(ed)
    u1 = next((pins for ref, pins in nets.items() if len(pins) == 57), None)
    free = [p for p, v in sorted((u1 or {}).items(), key=lambda kv: int(kv[0])) if not v]
    if not free:
        print("没有空引脚可测")
        return 1
    want = free[0]
    print("选中空引脚:", want)

    v = ed.invoke(
        JS.replace("__PAGE__", json.dumps(PAGE))
        .replace("__NET__", json.dumps(NET))
        .replace("__PIN__", json.dumps(want))
        .replace("__FREE__", json.dumps(free)),
        timeout_ms=180_000,
    )
    print("wire:", json.dumps(v, ensure_ascii=False))

    after = schematic.pin_nets(ed)
    u1_after = next((pins for ref, pins in after.items() if len(pins) == 57), {})
    got = u1_after.get(want, "")
    print(f"引脚 {want} 的 net: {got!r}")
    print("结论:", "Wire 能改 pins[].net ✅" if got == NET else "Wire 改了 wire.net 但引脚仍是空 ❌")
    return 0 if got == NET else 2


if __name__ == "__main__":
    sys.exit(main())
