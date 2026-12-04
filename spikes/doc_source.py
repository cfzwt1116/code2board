"""探测 sys_FileManager.getDocumentSource() —— 可能能直接读写 PCB 文档源数据（绕过板框 API 限制）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "7f25fdbbe3961458"

JS = """
const out = {};
try {
  const src = await eda.sys_FileManager.getDocumentSource();
  out.type = typeof src;
  if (typeof src === "string") {
    out.length = src.length;
    out.head = src.slice(0, 400);
    try {
      const j = JSON.parse(src);
      out.jsonKeys = Object.keys(j).slice(0, 30);
    } catch (e) { out.parseErr = String((e && e.message) || e).slice(0, 100); }
  } else if (src && typeof src === "object") {
    out.objKeys = Object.keys(src).slice(0, 30);
  }
} catch (e) {
  out.err = String((e && e.message) || e).slice(0, 200);
}
return out;
"""


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)
    v = ed.invoke(JS, timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
