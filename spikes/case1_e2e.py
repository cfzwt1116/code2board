"""case1 全链路：.ioc → 放 MCU → 按引脚名打网络标签 → 导入 PCB → 三向比对。

用法: python spikes/case1_e2e.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb, schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402
from code2board.ingest.ioc_parser import parse_ioc  # noqa: E402
from code2board.ir import PinKind  # noqa: E402
from code2board.verify.pin_contract import compare  # noqa: E402

SCH_UUID = "1929d4a4750556fb"
MCU_LCSC = "C8734"
SKIP_KINDS = {PinKind.DEBUG, PinKind.OSCILLATOR}

JS_PLACE_AND_TAG = """
const [lcsc, wanted, x, y] = __ARGS__;
const devs = await eda.lib_Device.getByLcscIds([lcsc]);
if (!devs || !devs.length) return { error: "查不到 " + lcsc };
const c = await eda.sch_PrimitiveComponent.create(devs[0], x, y);
if (!c) return { error: "create 返回空" };
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
const norm = (s) => String(s).split("-")[0];
const tagged = [];
for (const w of wanted) {
  const p = pins.find(q => String(q.pinName) === w.pin) || pins.find(q => norm(q.pinName) === w.pin);
  if (!p) { tagged.push({ pin: w.pin, net: w.net, ok: false, reason: "符号无此引脚" }); continue; }
  const dx = { 0: -1, 1: 0, 2: 1, 3: 0 }[p.rotation] ?? -1;
  const dy = { 0: 0, 1: -1, 2: 0, 3: 1 }[p.rotation] ?? 0;
  const L = p.pinLength || 10;
  const r = await eda.sch_PrimitiveAttribute.createNetLabel(p.x + dx * L, p.y + dy * L, w.net);
  tagged.push({ pin: w.pin, pinName: p.pinName, pinNumber: String(p.pinNumber), net: w.net, ok: !!r });
}
return { compId: c.primitiveId, designator: c.designator || null, pinCount: pins.length, tagged: tagged };
"""


def main() -> int:
    ir = parse_ioc(Path(r"D:\code2board\cases\case1_ioc\case1.ioc"))
    wanted = [
        {"pin": p.pin, "net": (p.label or p.signal)}
        for p in ir.pins
        if p.kind not in SKIP_KINDS
    ]
    print("计划打标签:", json.dumps(wanted, ensure_ascii=False))

    ed = Editor()
    page = ed.invoke(
        f'const p = await eda.dmt_Schematic.createSchematicPage({json.dumps(SCH_UUID)});'
        f"await eda.dmt_EditorControl.openDocument(p); return p;",
        timeout_ms=120_000,
    )
    print("新页:", page)

    js = JS_PLACE_AND_TAG.replace("__ARGS__", json.dumps([MCU_LCSC, wanted, 300, 300]))
    placed = ed.invoke(js, timeout_ms=240_000)
    print("放置:", json.dumps({k: v for k, v in placed.items() if k != "tagged"}, ensure_ascii=False))
    for t in placed.get("tagged", []):
        print("  ", json.dumps(t, ensure_ascii=False))
    if placed.get("error"):
        return 1

    sch_nets = schematic.pin_nets(ed)
    print("原理图侧 designator:", list(sch_nets))

    boards = pcb.list_boards(ed)
    board = boards[0]
    pcb.open_pcb(ed, board["pcbUuid"])
    print("导入 PCB:", pcb.import_changes(ed, board["schematicUuid"], True))
    pcb_nets = pcb.pad_net_map(ed)

    # 期望表：符号引脚号 → net（由 .ioc 推出的用户引脚）
    # 放置后 designator 是 "U?"（未编号），netlist 里是 U1/U2/U3，
    # 所以按「哪个 ref 含期望网络」配对，不依赖 designator。
    net_names = {t["net"] for t in placed.get("tagged", []) if t.get("ok")}
    ref = next(
        (cand for cand, pins in sch_nets.items() if net_names & set(pins.values())),
        placed.get("designator") or "U1",
    )
    print("配对到 ref:", ref, "| 命中网络数:", len(net_names & set(sch_nets.get(ref, {}).values())))

    expected: dict[str, dict[str, str]] = {ref: {}}
    for t in placed.get("tagged", []):
        if t.get("ok") and t.get("pinNumber"):
            expected[ref][t["pinNumber"]] = t["net"]

    # 只比对这个器件，忽略工程里其他历史器件
    diffs = compare(
        expected, {ref: sch_nets.get(ref, {})}, {ref: pcb_nets.get(ref, {})}
    )
    print("期望引脚数:", len(expected[ref]))
    print("差异数:", len(diffs))
    for d in diffs[:10]:
        print("  ", d.as_line())
    return 0 if not diffs else 2


if __name__ == "__main__":
    sys.exit(main())
