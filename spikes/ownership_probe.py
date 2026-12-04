"""探测：页信息/当前文档/板信息里的工程归属字段，用于补 PCB 归属校验。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = {};
const trim = (o) => {
  if (!o || typeof o !== "object") return o;
  const r = {};
  for (const k of Object.keys(o)) {
    const v = o[k];
    if (v && typeof v === "object") {
      if (Array.isArray(v)) r[k] = "[array " + v.length + "]";
      else r[k] = trim(v);
    } else {
      r[k] = v;
    }
  }
  return r;
};

try {
  const pages = await eda.dmt_Schematic.getAllSchematicPagesInfo();
  out.pagesCount = Array.isArray(pages) ? pages.length : null;
  out.page0 = Array.isArray(pages) && pages.length ? trim(pages[0]) : null;
} catch (e) { out.pagesErr = String((e && e.message) || e).slice(0, 120); }

try {
  const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  out.current = trim(cur);
} catch (e) { out.curErr = String((e && e.message) || e).slice(0, 120); }

try {
  const boards = await eda.dmt_Board.getAllBoardsInfo();
  out.boardsCount = Array.isArray(boards) ? boards.length : null;
  out.board0 = Array.isArray(boards) && boards.length ? trim(boards[0]) : null;
} catch (e) { out.boardsErr = String((e && e.message) || e).slice(0, 120); }

try {
  const projs = await eda.dmt_Project.getAllProjectsInfo?.();
  out.projects = Array.isArray(projs) ? projs.map(p => trim(p)).slice(0, 4) : projs;
} catch (e) { out.projErr = String((e && e.message) || e).slice(0, 120); }

return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
