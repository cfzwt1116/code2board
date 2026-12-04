"""定位布线不启动的原因：两端 net 是否都在、两个焊盘坐标是否重叠。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "7f25fdbbe3961458"

JS = """
const out = {};
const comps = (await eda.pcb_PrimitiveComponent.getAll()) || [];
const u1 = comps.find(c => c.designator === "U1");
const oled = comps.find(c => /OLED/.test(String(c.designator || "")));
if (!u1 || !oled) { out.err = "找不到 U1 或 OLED"; return out; }

out.compPos = {
  U1: { x: u1.x, y: u1.y },
  OLED: { x: oled.x, y: oled.y },
};

const u1pads = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(u1.primitiveId)) || [];
const opads = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(oled.primitiveId)) || [];

const shape = (p) => ({ id: p.primitiveId, num: p.padNumber || null,
                        net: p.net || null, x: p.x, y: p.y });

const p42 = u1pads.find(p => String(p.padNumber) === "42");
const p4 = opads.find(p => String(p.padNumber) === "4");

// 两端都设 net（上次只查了 U1，这次补上 OLED 并回读）
if (p42 && p4) {
  await eda.pcb_PrimitivePad.modify(p42.primitiveId, { net: "I2C1_SCL" });
  await eda.pcb_PrimitivePad.modify(p4.primitiveId, { net: "I2C1_SCL" });
}

const u1b = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(u1.primitiveId)) || [];
const ob = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(oled.primitiveId)) || [];
out.u1_42 = shape(u1b.find(p => String(p.padNumber) === "42") || {});
out.oled_4 = shape(ob.find(p => String(p.padNumber) === "4") || {});

out.netCount = (u1b.concat(ob)).filter(p => p.net).length;

try { out.route = await eda.pcb_Document.autoRouting(); }
catch (e) { out.routeErr = String((e && e.message) || e).slice(0, 150); }
return out;
"""


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)
    v = ed.invoke(JS, timeout_ms=600_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1800])
    return 0


if __name__ == "__main__":
    sys.exit(main())
