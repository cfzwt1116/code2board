"""把 PCB 文档源文本导出到本地文件，便于离线分析板框图元的结构。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "7f25fdbbe3961458"
OUT = Path(r"D:\code2board\runs\pcb_source_dump.txt")


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)
    src = ed.invoke("return await eda.sys_FileManager.getDocumentSource();", timeout_ms=180_000)
    if not isinstance(src, str):
        print("未取到源文本:", type(src))
        return 2

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(src, encoding="utf-8")
    print(f"已写入 {OUT}（{len(src)} 字符，{len(src.splitlines())} 行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
