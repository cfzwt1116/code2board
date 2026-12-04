"""试可制造性检查 pcb_Dfm（从未验证过），看它能否直接给出"能不能下单"的判定。"""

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

await tryCall("availability", () => eda.pcb_Dfm.getDfmAvailability());
await tryCall("rules", async () => {
  const r = await eda.pcb_Dfm.getDfmRules();
  return Array.isArray(r) ? r.slice(0, 12) : r;
});
await tryCall("check", () => eda.pcb_Dfm.checkDfm());
return out;
"""


def main() -> int:
    ed = Editor()
    v = ed.invoke(JS.replace("__PCB__", json.dumps("593b6be0768de50d")), timeout_ms=300_000)
    print(json.dumps(v, ensure_ascii=False, indent=1)[:2600])
    return 0


if __name__ == "__main__":
    sys.exit(main())
