"""case1 六引脚：带重试的标签创建（用 wire 数量增量判定成败），再用几何推导取结果。

策略见 docs/M1-round25-判据换掉后连接可见.md。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402
from code2board.ingest.ioc_parser import parse_ioc  # noqa: E402
from code2board.ir import PinKind  # noqa: E402
from code2board.verify.net_from_geometry import (  # noqa: E402
    conflicts,
    nets_from_geometry,
    pins_from_raw,
    wires_from_raw,
)
from code2board.verify.pin_contract import compare  # noqa: E402

PAGE = "eb0ced0be71dab96"
MCU = "C8734"
SKIP = {PinKind.DEBUG, PinKind.OSCILLATOR}
OUT = Path(r"D:\code2board\spikes\out")

JS = """
const page = __PAGE__;
const plan = __PLAN__;   // [{pin, net}]
const mcu = __MCU__;
const maxTry = 3;
await eda.dmt_EditorControl.openDocument(page);
const out = { results: [] };

const wireCount = async () => ((await eda.sch_PrimitiveWire.getAll()) || []).length;

// 找或放 MCU
let target = null;
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 48) { target = c; break; }
}
if (!target) {
  const devs = await eda.lib_Device.getByLcscIds([mcu]);
  if (!devs || !devs.length) return { error: "查不到 " + mcu };
  target = await eda.sch_PrimitiveComponent.create(devs[0], 250, 250);
  if (!target) return { error: "放置失败" };
}
out.compId = target.primitiveId;

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(target.primitiveId) || [];
const norm = (s) => String(s).split("-")[0];

for (const item of plan) {
  const p = pins.find(q => String(q.pinName) === item.pin) || pins.find(q => norm(q.pinName) === item.pin);
  if (!p) { out.results.push({ pin: item.pin, net: item.net, ok: false, reason: "符号无此引脚" }); continue; }

  const L = p.pinLength || 10;
  const ddx = { 0: -1, 90: 0, 180: 1, 270: 0 }[p.rotation] ?? -1;
  const ddy = { 0: 0, 90: -1, 180: 0, 270: 1 }[p.rotation] ?? 0;
  const jitter = [[0, 0], [1, 0], [-1, 0], [0, 1]];
  let ok = false, tries = 0, anchor = null;

  for (let i = 0; i < maxTry && !ok; i++) {
    const [jx, jy] = jitter[i % jitter.length];
    const ax = p.x + ddx * L + jx;
    const ay = p.y + ddy * L + jy;
    const before = await wireCount();
    try { await eda.sch_PrimitiveAttribute.createNetLabel(ax, ay, item.net); } catch (e) {}
    const after = await wireCount();
    tries = i + 1;
    if (after > before) { ok = true; anchor = [ax, ay]; }
  }
  out.results.push({ pin: item.pin, net: item.net, pinNumber: String(p.pinNumber),
                     ok: ok, tries: tries, anchor: anchor });
}
await eda.sch_Document.save();
return out;
"""


def main() -> int:
    ir = parse_ioc(Path(r"D:\code2board\cases\case1_ioc\case1.ioc"))
    plan = [{"pin": p.pin, "net": (p.label or p.signal)} for p in ir.pins if p.kind not in SKIP]
    print("计划:", [f"{x['pin']}->{x['net']}" for x in plan])

    ed = Editor()
    v = ed.invoke(
        JS.replace("__PAGE__", json.dumps(PAGE))
        .replace("__PLAN__", json.dumps(plan))
        .replace("__MCU__", json.dumps(MCU)),
        timeout_ms=300_000,
    )
    if v.get("error"):
        print("错误:", v["error"])
        return 1
    print("器件:", v.get("compId"))
    ok_count = 0
    for r in v.get("results", []):
        mark = "✅" if r.get("ok") else "❌"
        if r.get("ok"):
            ok_count += 1
        print(f"  {mark} {r['pin']} -> {r['net']} (pin{r.get('pinNumber')}) tries={r.get('tries')} {r.get('reason','')}")
    print(f"标签成功 {ok_count}/{len(plan)}")

    # 几何推导
    data = ed.invoke(
        f"""const page = {json.dumps(PAGE)};
await eda.dmt_EditorControl.openDocument(page);
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let t = null;
for (const c of comps) {{
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 48) {{ t = c; break; }}
}}
return {{ pins: await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(t.primitiveId) || [],
          wires: await eda.sch_PrimitiveWire.getAll() || [] }};""",
        timeout_ms=180_000,
    )
    pins = pins_from_raw(data["pins"])
    wires = wires_from_raw(data["wires"])
    nets = nets_from_geometry(pins, wires)
    conf = conflicts(pins, wires)
    print("几何推导:", json.dumps(nets, ensure_ascii=False))
    print("冲突:", json.dumps(conf, ensure_ascii=False))

    wanted = {r["pinNumber"]: r["net"] for r in v.get("results", []) if r.get("ok")}
    hit = {p: nets.get(p) for p in wanted}
    same = sum(1 for p, n in hit.items() if n == wanted[p])
    print(f"几何命中 {same}/{len(wanted)}")

    board = pcb.list_boards(ed)[0]
    pcb.open_pcb(ed, board["pcbUuid"])
    print("导入 PCB:", pcb.import_changes(ed, board["schematicUuid"], True))
    padmap = pcb.pad_net_map(ed)
    ref = next((r for r in padmap if set(padmap[r]) >= set(wanted)), None)
    print("PCB 侧 ref:", ref)
    if ref:
        diffs = compare({ref: wanted}, {ref: nets}, {ref: padmap[ref]})
        print("三向比对差异:", len(diffs))
        for d in diffs[:6]:
            print("  ", d.as_line())

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "case1_geom.json").write_text(
        json.dumps({"results": v.get("results"), "geom": nets, "conflicts": conf},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
