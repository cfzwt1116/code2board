"""在现有工程里新建一页，放真实 STM32F103C8T6（C8734），读引脚看命名能否与 .ioc 对上。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const schUuid = __SCH__;
const out = {};

let page = null;
try {
  page = await eda.dmt_Schematic.createSchematicPage(schUuid);
  out.page = page;
  await eda.dmt_EditorControl.openDocument(page);
} catch (e) {
  out.pageErr = String((e && e.message) || e);
  return out;
}

const devs = await eda.lib_Device.getByLcscIds(["C8734"]);
if (!devs || !devs.length) { out.error = "查不到 C8734"; return out; }

const c = await eda.sch_PrimitiveComponent.create(devs[0], 300, 300);
if (!c) { out.error = "create 返回空"; return out; }
out.compId = c.primitiveId;
out.designator = c.designator || null;

const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
out.pinCount = pins.length;
const names = pins.map(p => String(p.pinName));
out.hasPA9 = names.includes("PA9");
out.hasPB6 = names.includes("PB6");
out.hasPC13 = names.includes("PC13");
out.first16 = pins.slice(0, 16).map(p => p.pinNumber + ":" + p.pinName);
out.nameSample = names.slice(0, 12);
return out;
"""


def main() -> int:
    sch = sys.argv[1] if len(sys.argv) > 1 else "1929d4a4750556fb"
    ed = Editor()
    v = ed.invoke(JS.replace("__SCH__", json.dumps(sch)), timeout_ms=180_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
