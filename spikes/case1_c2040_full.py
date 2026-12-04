"""方案 C 收口：C2040 上带重试打标签 → 几何推导 → 导入 PCB → 三向比对，目标 0 差异。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402
from code2board.verify.net_from_geometry import (  # noqa: E402
    conflicts,
    nets_from_geometry,
    pins_from_raw,
    wires_from_raw,
)
from code2board.verify.pin_contract import compare  # noqa: E402

PAGE = "eb0ced0be71dab96"
OUT = Path(r"D:\code2board\spikes\out")

JS = """
const page = __PAGE__;
const targets = __TARGETS__;   // [{pinNumber, net}]
const maxTry = 4;
await eda.dmt_EditorControl.openDocument(page);
const out = { results: [] };

const wireCount = async () => ((await eda.sch_PrimitiveWire.getAll()) || []).length;

const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 57) { target = c; break; }
}
if (!target) return { error: "页上无 57 脚器件" };
out.compId = target.primitiveId;
out.designator = target.designator || null;

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(target.primitiveId) || [];
for (const t of targets) {
  const p = pins.find(q => String(q.pinNumber) === String(t.pinNumber));
  if (!p) { out.results.push({ ...t, ok: false, reason: "no pin" }); continue; }
  const L = p.pinLength || 10;
  const ddx = { 0: -1, 90: 0, 180: 1, 270: 0 }[p.rotation] ?? -1;
  const ddy = { 0: 0, 90: -1, 180: 0, 270: 1 }[p.rotation] ?? 0;
  const jitter = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]];
  let ok = false, tries = 0;
  for (let i = 0; i < maxTry && !ok; i++) {
    const [jx, jy] = jitter[i % jitter.length];
    const before = await wireCount();
    try { await eda.sch_PrimitiveAttribute.createNetLabel(p.x + ddx * L + jx, p.y + ddy * L + jy, t.net); } catch (e) {}
    const after = await wireCount();
    tries = i + 1;
    ok = after > before;
  }
  out.results.push({ pinNumber: String(p.pinNumber), net: t.net, ok: ok, tries: tries });
}
await eda.sch_Document.save();
return out;
"""


def main() -> int:
    ed = Editor()
    # 先读几何，挑还没连线的引脚
    data = ed.invoke(
        f"""const page = {json.dumps(PAGE)};
await eda.dmt_EditorControl.openDocument(page);
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let t = null;
for (const c of comps) {{
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 57) {{ t = c; break; }}
}}
return {{ designator: t.designator || null,
          pins: await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(t.primitiveId) || [],
          wires: await eda.sch_PrimitiveWire.getAll() || [] }};""",
        timeout_ms=180_000,
    )
    pins = pins_from_raw(data["pins"])
    wires = wires_from_raw(data["wires"])
    already = nets_from_geometry(pins, wires)
    free = [p.key for p in pins if p.rotation == 0 and p.key not in already]
    print("已连:", json.dumps(already, ensure_ascii=False), "| 可选空引脚:", free[:6])
    if len(free) < 3:
        print("空引脚不足")
        return 1

    targets = [{"pinNumber": free[i], "net": f"NET{i}"} for i in range(3)]
    print("目标:", targets)

    v = ed.invoke(
        JS.replace("__PAGE__", json.dumps(PAGE)).replace("__TARGETS__", json.dumps(targets)),
        timeout_ms=300_000,
    )
    if v.get("error"):
        print("错误:", v["error"])
        return 1
    for r in v.get("results", []):
        print(f"  {'✅' if r.get('ok') else '❌'} pin{r.get('pinNumber')} -> {r.get('net')} tries={r.get('tries')}")

    # 重新读几何
    data2 = ed.invoke(
        f"""const page = {json.dumps(PAGE)};
await eda.dmt_EditorControl.openDocument(page);
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let t = null;
for (const c of comps) {{
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 57) {{ t = c; break; }}
}}
return {{ designator: t.designator || null,
          pins: await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(t.primitiveId) || [],
          wires: await eda.sch_PrimitiveWire.getAll() || [] }};""",
        timeout_ms=180_000,
    )
    pins2 = pins_from_raw(data2["pins"])
    wires2 = wires_from_raw(data2["wires"])
    nets = nets_from_geometry(pins2, wires2)
    print("几何推导:", json.dumps(nets, ensure_ascii=False))
    print("冲突:", json.dumps(conflicts(pins2, wires2), ensure_ascii=False))

    ref = data2.get("designator") or "U1"
    board = pcb.list_boards(ed)[0]
    pcb.open_pcb(ed, board["pcbUuid"])
    print("导入 PCB:", pcb.import_changes(ed, board["schematicUuid"], True))
    padmap = pcb.pad_net_map(ed)
    pcb_side = padmap.get(ref, {})

    wanted = {r["pinNumber"]: r["net"] for r in v.get("results", []) if r.get("ok")}
    if not wanted:
        print("没有成功的标签，比对无意义")
        return 2
    diffs = compare({ref: wanted}, {ref: nets}, {ref: pcb_side})
    print(f"期望 {len(wanted)} 引脚 | 三向比对差异: {len(diffs)}")
    for d in diffs[:8]:
        print("  ", d.as_line())

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "case1_c2040_full.json").write_text(
        json.dumps({"targets": targets, "results": v.get("results"), "geom": nets,
                    "pcb": pcb_side, "diffs": [d.as_line() for d in diffs]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if not diffs else 3


if __name__ == "__main__":
    sys.exit(main())
