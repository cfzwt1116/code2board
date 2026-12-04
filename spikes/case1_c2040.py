"""方案 C 修正版：在**工程既有页**上用 C2040 打标签（新页不参与网表已被本轮证实）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb, schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402
from code2board.verify.pin_contract import compare  # noqa: E402

PAGE = "eb0ced0be71dab96"
OUT = Path(r"D:\code2board\spikes\out")

JS = """
const page = __PAGE__;
const freePins = __FREE__;
await eda.dmt_EditorControl.openDocument(page);

const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 57) { target = c; break; }
}
if (!target) return { error: "页上没有 57 脚器件(C2040)" };

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(target.primitiveId) || [];
const picks = pins.filter(p => freePins.includes(String(p.pinNumber)) && p.rotation === 0).slice(0, 6);
if (!picks.length) return { error: "没有可用的空引脚", free: freePins.slice(0, 8) };

const out = { compId: target.primitiveId, tagged: [] };
for (let i = 0; i < picks.length; i++) {
  const p = picks[i];
  const L = p.pinLength || 10;
  const net = "NET" + i;
  const r = await eda.sch_PrimitiveAttribute.createNetLabel(p.x - L, p.y, net);
  out.tagged.push({ pinNumber: String(p.pinNumber), net: net, ok: !!r });
}
await eda.sch_Document.save();
return out;
"""


def main() -> int:
    ed = Editor()
    ed.invoke(f'await eda.dmt_EditorControl.openDocument({json.dumps(PAGE)}); return 1;', timeout_ms=60_000)
    nets = schematic.pin_nets(ed)
    u1 = next((p for r, p in nets.items() if len(p) == 57), None)
    if not u1:
        print("找不到 57 脚器件")
        return 1
    free = sorted((k for k, v in u1.items() if not v), key=lambda s: int(s))[:8]
    print("空引脚候选:", free)

    v = ed.invoke(
        JS.replace("__PAGE__", json.dumps(PAGE)).replace("__FREE__", json.dumps(free)),
        timeout_ms=240_000,
    )
    print("打标签:", json.dumps(v, ensure_ascii=False)[:500])
    if v.get("error"):
        return 2

    after = schematic.pin_nets(ed)
    ref = next((r for r, p in after.items() if len(p) == 57), None)
    wanted = {t["pinNumber"]: t["net"] for t in v.get("tagged", []) if t.get("ok")}
    got = {p: after[ref].get(p, "") for p in wanted}
    print("读回:", json.dumps(got, ensure_ascii=False))
    hit = sum(1 for p, n in got.items() if n == wanted[p])
    print(f"命中 {hit}/{len(wanted)}")

    if hit == 0:
        print("结论：既有页 + C2040 + NetLabel 仍不生效 ❌")
        return 3

    board = pcb.list_boards(ed)[0]
    pcb.open_pcb(ed, board["pcbUuid"])
    print("导入 PCB:", pcb.import_changes(ed, board["schematicUuid"], True))
    pcb_nets = pcb.pad_net_map(ed)
    diffs = compare({ref: wanted}, {ref: after.get(ref, {})}, {ref: pcb_nets.get(ref, {})})
    print("三向比对差异:", len(diffs))
    for d in diffs[:6]:
        print("  ", d.as_line())
    ok, drc = pcb.drc_clean(ed)
    print("DRC totalCount:", drc.get("totalCount"))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "case1_c2040.json").write_text(
        json.dumps({"wanted": wanted, "got": got, "diffs": [d.as_line() for d in diffs],
                    "drc": drc.get("totalCount")}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if not diffs else 4


if __name__ == "__main__":
    sys.exit(main())
