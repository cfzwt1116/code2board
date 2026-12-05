"""从零重建：createProject → openProject → 取新 PCB 关联的页，输出干净页 uuid。

用法: python scripts/rebuild.py
成功会打印一行 CLEAN_PAGE=<uuid>，随后用它跑 c2b run。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from code2board.eda.editor import Editor  # noqa: E402

NAME = f"c2b-r82-{int(time.time())}"

JS_CREATE = """
const out = {};
const uuid = await eda.dmt_Project.createProject(__NAME__);
out.projectUuid = uuid === undefined ? null : uuid;
if (out.projectUuid) {
  await eda.dmt_Project.openProject(out.projectUuid);
  out.opened = true;
}
return out;
"""

JS_BOARD = """
const proj = __PROJ__;
const boards = (await eda.dmt_Board.getAllBoardsInfo()) || [];
const mine = boards.filter(b => {
  const p1 = b.parentProjectUuid || null;
  const p2 = (b.pcb && b.pcb.parentProjectUuid) || null;
  return p1 === proj || p2 === proj;
});
const out = { total: boards.length, mine: mine.length, pageUuid: null, pcbUuid: null, schUuid: null };
if (mine.length) {
  const b = mine[0];
  out.pcbUuid = (b.pcb && b.pcb.uuid) || b.uuid || null;
  out.schUuid = (b.schematic && b.schematic.uuid) || null;
  const pages = (b.schematic && b.schematic.page) || [];
  out.pageUuid = pages.length ? pages[0].uuid : null;
  // 新工程的板没有页，补一个
  if (!out.pageUuid && out.schUuid) {
    try {
      const newPage = await eda.dmt_Schematic.createSchematicPage(out.schUuid);
      out.pageUuid = newPage || null;
      out.pageCreated = true;
    } catch (e) {
      out.pageErr = String((e && e.message) || e).slice(0, 120);
    }
  }
}
return out;
"""


def main() -> int:
    ed = Editor()

    v1 = ed.invoke(JS_CREATE.replace("__NAME__", json.dumps(NAME)), timeout_ms=900_000)
    proj = (v1 or {}).get("projectUuid")
    print(f"projectUuid={proj}  opened={(v1 or {}).get('opened')}")
    if not proj:
        return 2

    v2 = ed.invoke(JS_BOARD.replace("__PROJ__", json.dumps(proj)), timeout_ms=180_000)
    print(f"boards: total={v2.get('total')} mine={v2.get('mine')} pcb={v2.get('pcbUuid')}")

    page = v2.get("pageUuid")
    if not page:
        print("新工程没有自动创建 PCB/页，需要先 createSchematic + createPcb")
        return 3

    print(f"CLEAN_PAGE={page}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
