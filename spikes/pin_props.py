"""对照实验：读页上各器件引脚的 noConnected / pinType / pinShape，比较 C8734 与 C2040。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const page = __PAGE__;
await eda.dmt_EditorControl.openDocument(page);
const comps = await eda.sch_PrimitiveComponent.getAll() || [];
const out = { compCount: comps.length, comps: [] };
for (const c of comps) {
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  const pick = (n) => pins.find(p => String(p.pinName) === n);
  const p = pick("PB6") || pick("PA9") || pins[10] || null;
  out.comps.push({
    id: c.primitiveId,
    designator: c.designator || null,
    pinCount: pins.length,
    noConnectedCount: pins.filter(x => x.noConnected).length,
    pinTypes: pins.reduce((m, x) => { m[x.pinType] = (m[x.pinType] || 0) + 1; return m; }, {}),
    sample: p ? { pinName: p.pinName, pinNumber: p.pinNumber, noConnected: p.noConnected,
                  pinType: p.pinType, pinShape: p.pinShape, pinLength: p.pinLength,
                  rotation: p.rotation } : null,
  });
}
return out;
"""


def main() -> int:
    page = sys.argv[1] if len(sys.argv) > 1 else "eb0ced0be71dab96"
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(page)), timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
