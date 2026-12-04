"""查 autoRouting 失败原因：试 autoLayout、读 job log、再试布线。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = {};
await eda.dmt_EditorControl.openDocument(__PCB__);

const tryCall = async (key, fn) => {
  try {
    const r = await fn();
    out[key] = r === undefined ? null : r;
  } catch (e) {
    out[key + "Err"] = String((e && e.message) || e).slice(0, 200);
  }
};

await tryCall("jobLogBefore", () => eda.pcb_Document.getAutoJobLog());
await tryCall("layout", () => eda.pcb_Document.autoLayout());
await tryCall("jobStatus", () => eda.pcb_Document.getAutoJobStatus());
await tryCall("route", () => eda.pcb_Document.autoRouting());
await tryCall("jobLogAfter", () => eda.pcb_Document.getAutoJobLog());

// 顺便看看元件与板框状态
await tryCall("components", async () => {
  const cs = (await eda.pcb_PrimitiveComponent.getAll()) || [];
  return cs.map(c => ({ d: c.designator || null, x: c.x, y: c.y, layer: c.layer }));
});
await tryCall("outline", async () => {
  const p = (await eda.pcb_PrimitivePolyline.getAll()) || [];
  const r = (await eda.pcb_PrimitiveRegion.getAll()) || [];
  return { polyline: p.length, region: r.length };
});
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PCB__", json.dumps("593b6be0768de50d")), timeout_ms=300_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
