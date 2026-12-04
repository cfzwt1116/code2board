"""清空当前原理图页的全部器件，为产出干净产物做准备。

注意：不可逆。当前页是测试累积出来的（46 个器件、大量重叠），且 .ioc 与 decisions 都在仓库里，
随时可重建，所以直接清空比重建工程快（createProject 会阻塞 5 分钟）。
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
await eda.dmt_EditorControl.openDocument(__PAGE__);
const before = ((await eda.sch_PrimitiveComponent.getAll()) || []).length;
const comps = (await eda.sch_PrimitiveComponent.getAll()) || [];

let deleted = 0, failed = 0;
for (const c of comps) {
  try {
    const r = await eda.sch_PrimitiveComponent.delete(c.primitiveId);
    if (r) deleted++; else failed++;
  } catch (e) {
    failed++;
  }
}
const after = ((await eda.sch_PrimitiveComponent.getAll()) || []).length;
return { before: before, deleted: deleted, failed: failed, after: after };
"""


def main() -> int:
    dry = "--dry" in sys.argv
    if dry:
        ed = Editor()
        n = ed.invoke(
            "return ((await eda.sch_PrimitiveComponent.getAll()) || []).length;",
            timeout_ms=60_000,
        )
        print(f"当前器件数：{n}（dry run，未删除）")
        return 0

    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps("eb0ced0be71dab96")), timeout_ms=300_000)
    print(json.dumps(v, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
