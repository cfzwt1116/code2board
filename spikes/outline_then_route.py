"""板框 + 自动布线复测（只在 c2b-* 测试工程上跑）。

步骤：读取所有器件坐标 → 外扩 400 生成矩形板框（第 11 层）→ autoRouting → 统计铜层走线数。
旧结论认为布线 duration=0 的唯一原因是没有板框；本脚本验证这一点。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from code2board.eda.editor import Editor  # noqa: E402

JS = r"""
const out = {};
const proj = await eda.dmt_Project.getCurrentProjectInfo();
out.project = proj && (proj.friendlyName || proj.name);
if (!/^c2b-/.test(String(out.project))) { out.error = "只在 c2b-* 测试工程上运行"; return out; }
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 3) { out.error = "当前不是 PCB 文档"; return out; }

const comps = (await eda.pcb_PrimitiveComponent.getAll()) || [];
const xs = comps.map(c => c.x), ys = comps.map(c => c.y);
const M = 400;
const x0 = Math.min(...xs) - M, x1 = Math.max(...xs) + M;
const y0 = Math.min(...ys) - M, y1 = Math.max(...ys) + M;
out.bbox = { x0, y0, x1, y1 };

const existing = ((await eda.pcb_PrimitivePolyline.getAll()) || []).filter(p => p.layer === 11);
out.outlineExisting = existing.length;
if (!existing.length) {
  const poly = eda.pcb_MathPolygon.createPolygon([x0, y0, 'L', x1, y0, x1, y1, x0, y1, x0, y0]);
  const p = await eda.pcb_PrimitivePolyline.create("", 11, poly, 10, false);
  out.outlineCreated = !!p;
}

const tracks = async () => ((await eda.pcb_PrimitiveLine.getAll()) || []).filter(l => l.layer !== 11).length;
out.tracksBefore = await tracks();
try { out.route = await eda.pcb_Document.autoRouting(); }
catch (e) { out.routeErr = String((e && e.message) || e).slice(0, 200); }
out.tracksAfter = await tracks();
return out;
"""

if __name__ == "__main__":
    print(json.dumps(Editor().invoke(JS, timeout_ms=600_000), ensure_ascii=False, indent=1)[:3000])
