"""方案 A：找 pinType 正常的 STM32 符号（含 Card 模块），并在其上实测 NetLabel 是否进网表。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

PAGE = "eb0ced0be71dab96"

JS = """
const page = __PAGE__;
const kws = __KWS__;
await eda.dmt_EditorControl.openDocument(page);
const out = { candidates: [] };

async function lcscOf(kw) {
  try {
    const r = await eda.lib_Device.search(kw);
    const arr = Array.isArray(r) ? r : (r && (r.devices || r.items)) || [];
    for (const d of arr) {
      const sp = (d.otherProperty || {})["Supplier Part"] || d.supplierPart || null;
      if (sp && /^C\\d+$/.test(sp)) return { kw: kw, lcsc: sp, name: d.name || null };
    }
  } catch (e) {}
  return { kw: kw, lcsc: null };
}

let x = 1200;
for (const kw of kws) {
  const info = await lcscOf(kw);
  if (!info.lcsc) { out.candidates.push({ kw: kw, found: false }); continue; }

  let devs = null;
  try { devs = await eda.lib_Device.getByLcscIds([info.lcsc]); } catch (e) {}
  if (!devs || !devs.length) { out.candidates.push({ ...info, loadable: false }); continue; }

  const c = await eda.sch_PrimitiveComponent.create(devs[0], x, 700);
  x += 300;
  if (!c) { out.candidates.push({ ...info, loadable: true, created: false }); continue; }

  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  const types = pins.reduce((m, p) => { m[p.pinType] = (m[p.pinType] || 0) + 1; return m; }, {});
  const undefinedOnly = Object.keys(types).length === 1 && types["Undefined"];

  let tested = null;
  if (!undefinedOnly && pins.length) {
    const p = pins.find(q => q.rotation === 0 && !q.noConnected) || pins[0];
    const L = p.pinLength || 10;
    const dx = { 0: -1, 90: 0, 180: 1, 270: 0 }[p.rotation] ?? -1;
    const dy = { 0: 0, 90: -1, 180: 0, 270: 1 }[p.rotation] ?? 0;
    const net = "NT" + info.lcsc.slice(-4);
    const lbl = await eda.sch_PrimitiveAttribute.createNetLabel(p.x + dx * L, p.y + dy * L, net);
    const nl = JSON.parse(await eda.sch_Netlist.getNetlist());
    let hit = 0;
    for (const ref of Object.keys(nl.components || {})) {
      const pins2 = (nl.components[ref] || {}).pins || {};
      for (const k of Object.keys(pins2)) if ((pins2[k] || {}).net === net) hit++;
    }
    tested = { label: !!lbl, net: net, pinNumber: String(p.pinNumber), inPins: hit };
  }
  out.candidates.push({ ...info, created: true, pinCount: pins.length, pinTypes: types,
                        undefinedOnly: !!undefinedOnly, netLabelTest: tested });
}
return out;
"""


def main() -> int:
    kws = ["STM32F103CBT6", "STM32F103C8T6-Card", "STM32F103C6T6"]
    ed = Editor()
    js = JS.replace("__PAGE__", json.dumps(PAGE)).replace("__KWS__", json.dumps(kws))
    v = ed.invoke(js, timeout_ms=300_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
