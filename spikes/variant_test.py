"""换 STM32F103C8T6 的其它符号变体，看 pinType 是否正常、标签是否进网表。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const page = __PAGE__;
await eda.dmt_EditorControl.openDocument(page);
const ids = __IDS__;
const out = { attempts: [] };
const count = (s, net) => (typeof s === "string" ? s : JSON.stringify(s)).split(net).length - 1;

for (const id of ids) {
  let devs = null;
  try { devs = await eda.lib_Device.getByLcscIds([id]); } catch (e) { devs = null; }
  if (!devs || !devs.length) { out.attempts.push({ id: id, found: false }); continue; }

  const c = await eda.sch_PrimitiveComponent.create(devs[0], 900, 500);
  if (!c) { out.attempts.push({ id: id, found: true, created: false }); continue; }
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  const types = pins.reduce((m, x) => { m[x.pinType] = (m[x.pinType] || 0) + 1; return m; }, {});
  const p = pins.find(x => String(x.pinName) === "PB6") || pins.find(x => String(x.pinName).indexOf("PB6") === 0);
  let inNet = null;
  let tagOk = null;
  if (p) {
    const L = p.pinLength || 10;
    const net = "V" + id.slice(-5);
    try { tagOk = !!(await eda.sch_PrimitiveAttribute.createNetLabel(p.x - L, p.y, net)); } catch (e) { tagOk = "ERR"; }
    const nl = await eda.sch_Netlist.getNetlist();
    inNet = count(nl, net);
  }
  out.attempts.push({ id: id, found: true, compId: c.primitiveId, pinCount: pins.length,
                      pinTypes: types, hasPB6: !!p, tagOk: tagOk, inNetlist: inNet });
}
return out;
"""


def main() -> int:
    page = sys.argv[1] if len(sys.argv) > 1 else "eb0ced0be71dab96"
    ed = Editor()
    js = JS.replace("__PAGE__", json.dumps(page)).replace(
        "__IDS__", json.dumps(["C9900100366", "C9900088487"])
    )
    v = ed.invoke(js, timeout_ms=300_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
