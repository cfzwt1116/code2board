"""最小端到端：用真实客户端把「原理图 ↔ PCB」两侧网表读出来比对，并跑 DRC + 三件导出。

用法: python spikes/e2e_min.py
产物: runs/<时间戳>/（BOM、Gerber、坐标文件、report.json）
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, r"D:\code2board")

from code2board.eda import export, pcb, schematic  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402
from code2board.verify.pin_contract import compare  # noqa: E402

RUNS = Path(r"D:\code2board\runs")


def main() -> int:
    ed = Editor()
    report: dict = {}

    report["doctor"] = ed.doctor()

    pages = schematic.list_pages(ed)
    report["pages"] = pages
    if not pages:
        print("没有原理图页，先建一个工程")
        return 1
    page = pages[0]

    boards = pcb.list_boards(ed)
    report["boards"] = boards
    if not boards:
        print("没有 board/pcb")
        return 1
    board = boards[0]

    # 原理图侧
    doc = schematic.open_page(ed, page["pageUuid"])
    report["openedPage"] = doc
    sch_nets = schematic.pin_nets(ed)
    report["schNets"] = sch_nets

    # PCB 侧
    pcb.open_pcb(ed, board["pcbUuid"])
    imported = pcb.import_changes(ed, board["schematicUuid"], True)
    report["importChanges"] = imported
    pcb_nets = pcb.pad_net_map(ed)
    report["pcbNets"] = pcb_nets

    # 三向比对（固件侧暂时用原理图自身占位，先把两侧一致性判出来）
    diffs = compare(sch_nets, sch_nets, pcb_nets)
    report["diffCount"] = len(diffs)
    report["diffs"] = [d.as_line() for d in diffs]

    # DRC
    ok, drc = pcb.drc_clean(ed)
    report["drcClean"] = ok
    report["drcTotalCount"] = drc.get("totalCount")

    # 导出
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = RUNS / stamp
    try:
        report["artifacts"] = export.save_all(ed, out_dir)
    except Exception as e:  # 导出失败不阻断主结论
        report["artifactError"] = str(e)[:300]

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in report.items() if k not in ("schNets", "pcbNets", "pages", "boards")}, ensure_ascii=False, indent=1))
    print("report:", out_dir / "report.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
