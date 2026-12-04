"""新建一个干净工程（会阻塞数分钟，属已知行为）。

成功后继续建 原理图 → 页 → PCB，并输出 uuid，供后续 c2b run 使用。
"""

from __future__ import annotations

import json
import sys
import time

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

NAME = f"c2b-clean-r74-{int(time.time())}"

JS_CREATE = """
const out = {};
try {
  const uuid = await eda.dmt_Project.createProject(__NAME__);
  out.uuid = uuid === undefined ? null : uuid;
  // 关键：createProject 只建工程记录，不切上下文；必须 openProject 之后
  // 后续 createSchematic 才会建在新工程里（否则会落到当前工程上）
  if (out.uuid) {
    try {
      await eda.dmt_Project.openProject(out.uuid);
      out.opened = true;
    } catch (e2) {
      out.openErr = String((e2 && e2.message) || e2).slice(0, 150);
    }
  }
} catch (e) {
  out.err = String((e && e.message) || e).slice(0, 200);
}
return out;
"""

JS_SCHEM = """
const out = {};
try {
  const sch = await eda.dmt_Schematic.createSchematic();
  out.schematicUuid = sch || null;
  if (sch) {
    const page = await eda.dmt_Schematic.createSchematicPage(sch);
    out.pageUuid = page || null;
    const info = await eda.dmt_Schematic.getAllSchematicPagesInfo();
    out.pages = Array.isArray(info) ? info.map(p => ({ sch: p.schematicUuid, page: p.pageUuid, name: p.pageName })) : info;
  }
} catch (e) {
  out.err = String((e && e.message) || e).slice(0, 200);
}
return out;
"""

JS_PCB = """
const out = {};
try {
  const boards = await eda.dmt_Board.getAllBoardsInfo();
  out.boards = boards;
} catch (e) {
  out.err = String((e && e.message) || e).slice(0, 200);
}
return out;
"""


def main() -> int:
    ed = Editor()

    t0 = time.time()
    print(f"createProject({NAME}) ... 可能阻塞数分钟", flush=True)
    v1 = ed.invoke(JS_CREATE.replace("__NAME__", json.dumps(NAME)), timeout_ms=900_000)
    print(f"  用时 {time.time() - t0:.0f}s -> {json.dumps(v1, ensure_ascii=False)}", flush=True)

    if not (v1 or {}).get("uuid"):
        print("建工程失败，停止")
        return 2

    v2 = ed.invoke(JS_SCHEM, timeout_ms=300_000)
    print(f"  原理图 -> {json.dumps(v2, ensure_ascii=False)[:400]}", flush=True)

    v3 = ed.invoke(JS_PCB, timeout_ms=180_000)
    print(f"  PCB -> {json.dumps(v3, ensure_ascii=False)[:400]}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
