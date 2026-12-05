"""板框复测：按真实签名 pcb_PrimitivePolyline.create(net, layer, polygon, lineWidth, lock) 调用。

旧结论（docs/板框API最终结论.md）用的是 create(layer, polygon, width)，少了 net，
参数整体错位一格，polygon 位置收到的是数字 10，才报 "this.polygon.getSource is not a function"。

本脚本：在当前打开的 PCB 上画一个矩形板框 → 回读 → 默认删除（--keep 保留），不污染工程。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from code2board.eda.editor import Editor  # noqa: E402

JS = r"""
const KEEP = __KEEP__;
const out = { attempts: [] };
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
out.doc = doc;
if (!doc || doc.documentType !== 3) { out.error = "当前不是 PCB 文档"; return out; }

const before = ((await eda.pcb_PrimitivePolyline.getAll()) || []).map(p => p.primitiveId);
const shapes = {
  rect: ['R', 0, 0, 2000, 1500, 0],
  points: [0, 0, 'L', 2000, 0, 2000, -1500, 0, -1500, 0, 0],
};
for (const [name, src] of Object.entries(shapes)) {
  const a = { name };
  try {
    const poly = eda.pcb_MathPolygon.createPolygon(src);
    a.polyIsNull = poly == null;
    const p = await eda.pcb_PrimitivePolyline.create("", 11, poly, 10, false);
    a.ok = !!p;
    a.id = p && p.primitiveId;
    a.layer = p && (p.layer ?? (p.getState_Layer && p.getState_Layer()));
  } catch (e) {
    a.err = String((e && e.message) || e).slice(0, 200);
  }
  out.attempts.push(a);
  if (a.ok) break;
}
const after = (await eda.pcb_PrimitivePolyline.getAll()) || [];
out.newOnes = after.filter(p => !before.includes(p.primitiveId)).map(p => ({
  id: p.primitiveId, layer: p.layer ?? null,
}));
if (!KEEP) {
  for (const n of out.newOnes) {
    try { await eda.pcb_PrimitivePolyline.delete([n.id]); } catch (e) { out.deleteErr = String(e).slice(0, 160); }
  }
  out.afterCleanup = ((await eda.pcb_PrimitivePolyline.getAll()) || []).length;
  out.beforeCount = before.length;
}
return out;
"""

if __name__ == "__main__":
    keep = "--keep" in sys.argv
    print(json.dumps(Editor().invoke(JS.replace("__KEEP__", "true" if keep else "false"), timeout_ms=120_000),
                     ensure_ascii=False, indent=1)[:3000])
