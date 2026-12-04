"""按引脚契约建第一个网络（U1.pad42 ↔ OLED1.SCL），再看 autoRouting 是否开始计算。"""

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
out.designators = comps.map(c => c.designator || null);

const u1 = comps.find(c => c.designator === "U1");
const oled = comps.find(c => /OLED/.test(String(c.designator || "")));
if (!u1 || !oled) { out.err = "找不到 U1 或 OLED"; return out; }

const u1pads = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(u1.primitiveId)) || [];
const opads = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(oled.primitiveId)) || [];

const padShape = (p) => ({
  id: p.primitiveId, num: p.padNumber || null,
  name: p.padName || p.name || p.number || null, net: p.net || null,
});
out.u1sample = u1pads.slice(0, 2).map(padShape);
out.oledPads = opads.map(padShape);

const p42 = u1pads.find(p => String(p.padNumber) === "42");
// OLED 焊盘没有名字字段（padName/name/number 全为 null），只有 padNumber，
// 所以这里先用 pad 4 做机制验证；正确配对要用原理图的 pinName→pinNumber 映射。
const scl = opads.find(p => String(p.padNumber) === "4");
out.p42 = p42 ? padShape(p42) : null;
out.scl = scl ? padShape(scl) : null;

if (p42 && scl) {
  try {
    await eda.pcb_PrimitivePad.modify(p42.primitiveId, { net: "I2C1_SCL" });
    await eda.pcb_PrimitivePad.modify(scl.primitiveId, { net: "I2C1_SCL" });
    const after1 = (await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(u1.primitiveId)) || [];
    out.readback = after1.filter(p => p.net).map(p => p.padNumber + ":" + p.net);
  } catch (e) {
    out.modifyErr = String((e && e.message) || e).slice(0, 150);
  }
  try { out.route = await eda.pcb_Document.autoRouting(); }
  catch (e) { out.routeErr = String((e && e.message) || e).slice(0, 150); }
}
return out;
"""


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)
    v = ed.invoke(JS, timeout_ms=600_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
