"""尝试直接往文档源里插入一条板框图元记录（在旧测试工程上做，安全）。

流程：备份源文本 → 追加一条 BOARDOUTLINE 记录 → 写回 → 检查是否生效 → 不生效则恢复。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda import pcb  # noqa: E402
from code2board.eda.editor import Editor  # noqa: E402

PCB_UUID = "7f25fdbbe3961458"   # 当前工程 PCB（旧工程 uuid 在新上下文下打不开）
BAC = Path(r"D:\code2board\runs\outline_backup.txt")

JS_READ = "return await eda.sys_FileManager.getDocumentSource();"
JS_WRITE = "return await eda.sys_FileManager.setDocumentSource(__SRC__);"
JS_CHECK = """
const p = ((await eda.pcb_PrimitivePolyline.getAll()) || []).length;
const r = ((await eda.pcb_PrimitiveRegion.getAll()) || []).length;
return { polyline: p, region: r };
"""


def main() -> int:
    ed = Editor()
    pcb.open_pcb(ed, PCB_UUID)

    src = ed.invoke(JS_READ, timeout_ms=180_000)
    if not isinstance(src, str) or len(src) < 100:
        print("取源失败")
        return 2
    BAC.write_text(src, encoding="utf-8")
    print(f"已备份源文本 {len(src)} 字符 -> {BAC}")

    before = ed.invoke(JS_CHECK, timeout_ms=60_000)
    print("插入前:", before)

    # 构造一条板框记录（最小猜测形态）
    head = json.dumps({"type": "BOARDOUTLINE", "ticket": 9001, "id": "c2boutline01"},
                      ensure_ascii=False)
    body = json.dumps({
        "layerId": 11,
        "points": [[1000, 1000], [3000, 1000], [3000, 2500], [1000, 2500]],
        "closed": True,
        "strokeWidth": 10,
    }, ensure_ascii=False)
    new_line = f"{head}||{body}|"

    new_src = src.rstrip("\n") + "\n" + new_line + "\n"
    r = ed.invoke(JS_WRITE.replace("__SRC__", json.dumps(new_src)), timeout_ms=180_000)
    print("写回结果:", r)

    after = ed.invoke(JS_CHECK, timeout_ms=60_000)
    print("插入后:", after)

    if (after or {}).get("polyline", 0) == (before or {}).get("polyline", 0):
        print("没有生效，恢复原源文本")
        ed.invoke(JS_WRITE.replace("__SRC__", json.dumps(src)), timeout_ms=180_000)
        return 3

    print("生效了：板框图元已插入")
    return 0


if __name__ == "__main__":
    sys.exit(main())
