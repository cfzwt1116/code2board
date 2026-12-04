"""按型号搜器件，拿立创 C 号（避免凭记忆写错编号）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const kw = __KW__;
const out = {};
let r = null;
try {
  r = await eda.lib_Device.search(kw);
} catch (e) {
  out.searchErr = String((e && e.message) || e);
}
if (r === null) {
  try {
    r = await eda.lib_Device.batchSearchDevices([kw]);
  } catch (e) {
    out.batchErr = String((e && e.message) || e);
  }
}
let arr = r;
if (arr && !Array.isArray(arr)) {
  arr = arr.devices || arr.items || arr.list || null;
}
out.count = Array.isArray(arr) ? arr.length : null;
out.sample = Array.isArray(arr) ? arr.slice(0, 6).map(d => ({
  name: d.name || null,
  supplierPart: (d.otherProperty && (d.otherProperty["Supplier Part"] || d.otherProperty["supplierPart"])) || null,
  lcsc: (d.otherProperty && (d.otherProperty["LCSC Part"] || d.otherProperty["lcsc"])) || null,
  uuid: d.uuid || null,
})) : null;
if (!out.sample) out.rawPreview = JSON.stringify(r === undefined ? null : r).slice(0, 400);
return out;
"""


def main() -> int:
    kw = sys.argv[1] if len(sys.argv) > 1 else "STM32F103C8T6"
    ed = Editor()
    v = ed.invoke(JS.replace("__KW__", json.dumps(kw)), timeout_ms=120_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
