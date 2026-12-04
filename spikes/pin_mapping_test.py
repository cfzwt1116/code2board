"""M1 契约的真正确认方式：.ioc 引脚名 ↔ 符号 pinNumber ↔ PCB padNumber。

项目要求是「板上引脚与固件逐一对应」，这本质是**引脚映射**，不是网络名。
如果符号 pinNumber 与 PCB padNumber 一致，那么契约校验可以完全绕开标签/netlist/net 这套不可靠通道。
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

PAGE = "eb0ced0be71dab96"
SKIP = {PinKind.DEBUG, PinKind.OSCILLATOR}
OUT = Path(r"D:\code2board\spikes\out")

JS = """
await eda.dmt_Project.openProject(__PROJ__);
const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo() || [];
if (!pages.length) return { error: "工程里没有原理图页" };
const tryPages = [__PAGE__].concat(pages.map(p => p.uuid)).filter(Boolean);
let activated = null;
const want = await eda.dmt_EditorControl.openDocument(tryPages[0]);
for (const u of tryPages) {
  await eda.dmt_EditorControl.openDocument(u);
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (cur && cur.uuid === u) { activated = u; break; }
}
if (!activated) return { error: "无法激活任何原理图页", tried: tryPages.slice(0, 4) };
const page = activated;
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
let target = null;
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  if (pins.length === 48) { target = c; break; }
}
if (!target) return { error: "页上无 48 脚器件" };
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(target.primitiveId) || [];
return {
  compId: target.primitiveId,
  designator: target.designator || null,
  pins: pins.map(p => ({ pinNumber: String(p.pinNumber), pinName: String(p.pinName),
                         rotation: p.rotation, x: p.x, y: p.y })),
};
"""


def main() -> int:
    ir = parse_ioc(Path(r"D:\code2board\cases\case1_ioc\case1.ioc"))
    wanted = [(p.pin, p.label or p.signal) for p in ir.pins if p.kind not in SKIP]
    print("固件使用的引脚:", wanted)

    ed = Editor()
    v = ed.invoke(
        JS.replace("__PAGE__", json.dumps(PAGE)).replace(
            "__PROJ__",
            json.dumps("c28736fdaacb83bdf5ac2b1fd9841c36161914f4406786cd1dbfc227f4dcdebc"),
        ),
        timeout_ms=240_000,
    )
    if v.get("error"):
        print("错误:", v["error"])
        return 1
    sym = {p["pinName"]: p["pinNumber"] for p in v["pins"]}
    print(f"符号引脚数: {len(v['pins'])}  器件: {v.get('designator')}")

    # .ioc 引脚 → 符号 pinNumber（精确 / 前缀）
    mapping = {}
    for name, net in wanted:
        num = sym.get(name)
        if num is None:
            num = next((n for k, n in sym.items() if k.split("-")[0] == name), None)
        mapping[name] = {"net": net, "symbolPin": num}

    # PCB 侧 padNumber
    boards = pcb.list_boards(ed)
    board = boards[0]
    pcb.open_pcb(ed, board["pcbUuid"])
    comps = pcb.pad_nets(ed)
    target = next((c for c in comps if len(c.get("pads", [])) == 48), None)
    if not target:
        print("PCB 上找不到 48 脚器件；当前 PCB 器件数:", [len(c.get("pads", [])) for c in comps])
        return 2
    pads = {str(p["padNumber"]) for p in target["pads"]}
    print(f"PCB 器件 {target.get('designator')} 焊盘数: {len(pads)}")

    ok = 0
    for name, info in mapping.items():
        num = info["symbolPin"]
        in_pcb = num in pads if num else False
        info["pcbPad"] = in_pcb
        if num and in_pcb:
            ok += 1
        print(f"  {'✅' if in_pcb else '❌'} {name} ({info['net']}) → 符号 pin{num} → PCB pad{'有' if in_pcb else '无'}")

    print(f"引脚映射一致 {ok}/{len(mapping)}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pin_mapping.json").write_text(
        json.dumps({"mapping": mapping, "pcbDesignator": target.get("designator")},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if ok == len(mapping) else 3


if __name__ == "__main__":
    sys.exit(main())
