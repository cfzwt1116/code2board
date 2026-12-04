"""在既有页（非新建页）上打标签，验证标签是否能进网表。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const page = __PAGE__;
const out = {};
await eda.dmt_EditorControl.openDocument(page);
const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
out.current = cur ? cur.uuid : null;

const devs = await eda.lib_Device.getByLcscIds(["C8734"]);
const c = await eda.sch_PrimitiveComponent.create(devs[0], 600, 300);
if (!c) { out.error = "create 空"; return out; }
out.compId = c.primitiveId;

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
const p = pins.find(q => String(q.pinName) === "PB6");
if (!p) { out.error = "无 PB6"; return out; }
const L = p.pinLength || 10;
out.tagOk = !!(await eda.sch_PrimitiveAttribute.createNetLabel(p.x - L, p.y, "I2C1_SCL"));

const count = (s) => (typeof s === "string" ? s : JSON.stringify(s)).split("I2C1_SCL").length - 1;
out.afterTag = count(await eda.sch_Netlist.getNetlist());
out.saved = !!(await eda.sch_Document.save());
await new Promise(r => setTimeout(r, 1500));
out.afterSave = count(await eda.sch_Netlist.getNetlist());
return out;
"""


def main() -> int:
    page = sys.argv[1] if len(sys.argv) > 1 else "eb0ced0be71dab96"
    ed = Editor()
    v = ed.invoke(JS.replace("__PAGE__", json.dumps(page)), timeout_ms=240_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
