"""试高层自动布线/自动布局接口（pcb_Document 里有 autoRouting / startAutoRouting / autoLayout）。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

JS = """
const out = {};
await eda.dmt_EditorControl.openDocument(__PCB__);
const cur = await eda.dmt_SelectControl.getCurrentDocumentInfo();
out.current = cur ? cur.uuid : null;

const tryCall = async (name, fn) => {
  try {
    const r = await fn();
    out[name] = { ok: true, value: r === undefined ? null : r };
  } catch (e) {
    out[name] = { ok: false, err: String((e && e.message) || e).slice(0, 200) };
  }
};

await tryCall("getAutoRouteBoardSources", () => eda.pcb_Document.getAutoRouteBoardSources());
await tryCall("getAutoJobStatus", () => eda.pcb_Document.getAutoJobStatus());
await tryCall("startAutoRouting", () => eda.pcb_Document.startAutoRouting());
await tryCall("autoRouting", () => eda.pcb_Document.autoRouting());
await tryCall("jobStatusAfter", () => eda.pcb_Document.getAutoJobStatus());
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PCB__", json.dumps("593b6be0768de50d")), timeout_ms=300_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2400])
    return 0


if __name__ == "__main__":
    sys.exit(main())
