"""找板框层并尝试画一个矩形板框（60x40），验证 polyline 可用于板框。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = {};
const layers = await eda.pcb_Layer.getAllLayers() || [];
out.layerCount = layers.length;
out.layers = layers.map(l => ({
  id: l.id ?? l.layerId ?? null,
  name: l.name ?? l.title ?? null,
  type: l.type ?? null,
})).slice(0, 40);

// 找板框候选
const cand = out.layers.filter(l => /board|outline|frame|edge|边框|板框/i.test(String(l.name || "")));
out.candidates = cand;

const pick = cand[0] || out.layers.find(l => Number(l.type) === 1) || null;
out.picked = pick;
if (!pick) return out;

const beforePoly = (await eda.pcb_PrimitivePolyline.getAll() || []).length;
const beforeRegion = (await eda.pcb_PrimitiveRegion.getAll() || []).length;

// 官方示例：先 createPolygon 生成多边形对象，再交给图元 create
const poly = eda.pcb_MathPolygon.createPolygon(['R', 0, 0, 600, 400, 0, 0]);
out.polygon = !!poly;

let regionOk = false, regionErr = null;
try { regionOk = !!(await eda.pcb_PrimitiveRegion.create(poly, pick.id)); }
catch (e1) {
  try { regionOk = !!(await eda.pcb_PrimitiveRegion.create(pick.id, poly)); }
  catch (e2) { regionErr = String((e2 && e2.message) || e2).slice(0, 160); }
}
out.regionOk = regionOk;
out.regionErr = regionErr;

let lineOk = false, lineErr = null;
try { lineOk = !!(await eda.pcb_PrimitivePolyline.create(pick.id, poly, 10)); }
catch (e) { lineErr = String((e && e.message) || e).slice(0, 160); }
out.lineOk = lineOk;
out.lineErr = lineErr;

out.beforePolyline = beforePoly;
out.beforeRegion = beforeRegion;
out.afterPolyline = (await eda.pcb_PrimitivePolyline.getAll() || []).length;
out.afterRegion = (await eda.pcb_PrimitiveRegion.getAll() || []).length;
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS, timeout_ms=180_000)
    brief = {
        k: v.get(k)
        for k in (
            "layerCount", "candidates", "picked", "polygon",
            "regionOk", "regionErr", "lineOk", "lineErr",
            "beforePolyline", "afterPolyline", "beforeRegion", "afterRegion",
        )
    }
    print(json.dumps(brief, ensure_ascii=False, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
