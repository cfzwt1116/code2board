"""决定性实验：新建页上打标签后，save 前后网表是否出现该网络。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const schUuid = __SCH__;
const out = {};
const page = await eda.dmt_Schematic.createSchematicPage(schUuid);
out.page = page;
await eda.dmt_EditorControl.openDocument(page);

const devs = await eda.lib_Device.getByLcscIds(["C8734"]);
if (!devs || !devs.length) { out.error = "查不到 C8734"; return out; }
const c = await eda.sch_PrimitiveComponent.create(devs[0], 300, 300);
if (!c) { out.error = "create 空"; return out; }
out.compId = c.primitiveId;

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
const p = pins.find(q => String(q.pinName) === "PB6");
if (!p) { out.error = "无 PB6"; return out; }
const L = p.pinLength || 10;
const tag = await eda.sch_PrimitiveAttribute.createNetLabel(p.x - L, p.y, "I2C1_SCL");
out.tagOk = !!tag;

const count = (s) => (typeof s === "string" ? s : JSON.stringify(s)).split("I2C1_SCL").length - 1;
out.before = count(await eda.sch_Netlist.getNetlist());

out.saved = !!(await eda.sch_Document.save());
await new Promise(r => setTimeout(r, 1500));
out.after = count(await eda.sch_Netlist.getNetlist());
return out;
"""


def main() -> int:
    sch = sys.argv[1] if len(sys.argv) > 1 else "1929d4a4750556fb"
    ed = Editor()
    v = ed.invoke(JS.replace("__SCH__", json.dumps(sch)), timeout_ms=240_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:1200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
