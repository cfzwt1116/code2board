"""真机验证：用 wire 几何推导引脚网络，与已知事实（pin 9 = SDA_TEST）对照。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402
from code2board.verify.net_from_geometry import (  # noqa: E402
    conflicts,
    nets_from_geometry,
    pins_from_raw,
    wires_from_raw,
)

PAGE = "eb0ced0be71dab96"

JS = """
const page = __PAGE__;
await eda.dmt_EditorControl.openDocument(page);
const out = {};

const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 57) { target = c; out.pins = pins; break; }
}
out.compId = target ? target.primitiveId : null;
out.wires = await eda.sch_PrimitiveWire.getAll() || [];
out.wireCount = out.wires.length;
out.pinCount = out.pins ? out.pins.length : 0;
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(PAGE)), timeout_ms=180_000)
    if not v.get("pins"):
        print("没有 57 脚器件")
        return 1

    pins = pins_from_raw(v["pins"])
    wires = wires_from_raw(v["wires"])
    nets = nets_from_geometry(pins, wires)
    conf = conflicts(pins, wires)

    print("器件:", v["compId"], "| 引脚:", len(pins), "| 导线:", v["wireCount"])
    print("几何推导出网络的引脚数:", len(nets))
    print("推导结果:", json.dumps(nets, ensure_ascii=False))
    print("几何冲突:", json.dumps(conf, ensure_ascii=False))

    expect = nets.get("9") == "SDA_TEST"
    print("pin9 是否为 SDA_TEST:", "✅" if expect else f"❌ (实际 {nets.get('9')!r})")
    return 0 if expect else 2


if __name__ == "__main__":
    sys.exit(main())
