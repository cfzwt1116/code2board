"""case1 全链路（Wire 版）：.ioc → 放 MCU → 导线带网名 → 导入 PCB → 三向比对。"""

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
FIXED_PAGE = "eb0ced0be71dab96"
MCU_LCSC = "C8734"
SKIP = {PinKind.DEBUG, PinKind.OSCILLATOR}


def main() -> int:
    ir = parse_ioc(Path(r"D:\code2board\cases\case1_ioc\case1.ioc"))
    wanted = [(p.pin, p.label or p.signal) for p in ir.pins if p.kind not in SKIP]
    print("计划:", wanted)

    ed = Editor()
    # 用既有页（新建页不参与网表计算，见 docs/M1-round16-Wire通过.md 与 round 12/17 实验）
    page = ed.invoke(
        f"await eda.dmt_EditorControl.openDocument({json.dumps(FIXED_PAGE)});"
        f"const c = await eda.dmt_SelectControl.getCurrentDocumentInfo();"
        f"return c ? c.uuid : null;",
        timeout_ms=120_000,
    )
    print("使用页面:", page)
    placed = schematic.place_component(ed, MCU_LCSC, 400, 400)
    cid = placed["primitiveId"]
    print("页面:", page, "器件:", cid, "脚数:", placed.get("pinCount", "?"))

    tagged = []
    for pin, net in wanted:
        try:
            r = schematic.attach_net_by_pin_name(ed, cid, pin, net)
            tagged.append({"pin": pin, "net": net, "pinNumber": r["pinNumber"], "ok": True})
        except Exception as e:
            tagged.append({"pin": pin, "net": net, "ok": False, "err": str(e)[:120]})
    for t in tagged:
        print("  ", json.dumps(t, ensure_ascii=False))

    ed.invoke("return await eda.sch_Document.save();")
    sch_nets = schematic.pin_nets(ed)

    board = pcb.list_boards(ed)[0]
    pcb.open_pcb(ed, board["pcbUuid"])
    print("导入:", pcb.import_changes(ed, board["schematicUuid"], True))
    pcb_nets = pcb.pad_net_map(ed)

    net_names = {t["net"] for t in tagged if t.get("ok")}
    ref = next(
        (c for c, pins in sch_nets.items() if net_names & set(pins.values())),
        placed.get("designator") or "U1",
    )
    print("配对 ref:", ref, "| 命中:", len(net_names & set(sch_nets.get(ref, {}).values())))

    expected = {ref: {t["pinNumber"]: t["net"] for t in tagged if t.get("ok")}}
    diffs = compare(expected, {ref: sch_nets.get(ref, {})}, {ref: pcb_nets.get(ref, {})})
    print("期望引脚:", len(expected[ref]), "| 差异:", len(diffs))
    for d in diffs[:8]:
        print("  ", d.as_line())
    return 0 if not diffs else 2


if __name__ == "__main__":
    sys.exit(main())
