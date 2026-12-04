"""用已验证可用的 pcb_PrimitiveLine 画 4 条边组成板框，看是否能被识别。

思路：PrimitiveLine.create 在 round 5 已验证可用（在铜层画线成功）。
板框层（id=11）同样可以画线，四条首尾相接的线可能被当作闭合板框。
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = { segs: [] };
// 写操作前必须激活 PCB 文档（与原理图 createComponent 同理）
await eda.dmt_EditorControl.openDocument(__PCB__);
const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
out.current = cur ? { uuid: cur.uuid, type: cur.documentType } : null;

const LAYER = 11;           // Board Outline Layer
const W = 600, H = 400;
const segs = [[0,0,W,0],[W,0,W,H],[W,H,0,H],[0,H,0,0]];

const countLines = async () => ((await eda.pcb_PrimitiveLine.getAll()) || []).length;
out.before = await countLines();

for (const s of segs) {
  try {
    const r = await eda.pcb_PrimitiveLine.create("", LAYER, s[0], s[1], s[2], s[3], 10);
    out.segs.push({ seg: s, ok: !!r });
  } catch (e) {
    out.segs.push({ seg: s, ok: false, err: String((e && e.message) || e).slice(0, 120) });
  }
}
out.after = await countLines();
out.polylineCount = ((await eda.pcb_PrimitivePolyline.getAll()) || []).length;

// 板框是否被识别：能导出自动布线输入就说明有板框
try {
  const f = await eda.pcb_ManufactureData.getAutoRouteJsonFile();
  out.autoRouteFile = f ? { name: f.name, size: f.size } : null;
} catch (e) {
  out.autoRouteErr = String((e && e.message) || e).slice(0, 120);
}
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PCB__", json.dumps("593b6be0768de50d")), timeout_ms=240_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
