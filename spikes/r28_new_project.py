"""新工程验证：干净环境下 6 个标签能否全部成功（验证「状态退化」假设）。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402
from code2board.ingest.ioc_parser import parse_ioc  # noqa: E402
from code2board.ir import PinKind  # noqa: E402
from code2board.verify.net_from_geometry import (  # noqa: E402
    nets_from_geometry,
    pins_from_raw,
    wires_from_raw,
)

SKIP = {PinKind.DEBUG, PinKind.OSCILLATOR}
OUT = Path(r"D:\code2board\spikes\out")

JS = """
const plan = __PLAN__;
const mcu = __MCU__;
const maxTry = 4;
const out = { steps: [] };

const step = async (name, fn) => {
  try { const v = await fn(); out.steps.push({ name: name, ok: true }); return v; }
  catch (e) { out.steps.push({ name: name, ok: false, err: String((e && e.message) || e).slice(0, 150) }); throw e; }
};

const wireCount = async () => ((await eda.sch_PrimitiveWire.getAll()) || []).length;

try {
  const proj = await step("createProject", () => eda.dmt_Project.createProject("c2b-r28-" + Date.now()));
  out.projectUuid = proj;
  await step("openProject", () => eda.dmt_Project.openProject(proj));
  const sch = await step("createSchematic", () => eda.dmt_Schematic.createSchematic("main"));
  out.schematicUuid = sch;
  const page = await step("createPage", () => eda.dmt_Schematic.createSchematicPage(sch));
  out.pageUuid = page;
  await step("openDocument", () => eda.dmt_EditorControl.openDocument(page));

  const devs = await step("getDevice", () => eda.lib_Device.getByLcscIds([mcu]));
  if (!devs || !devs.length) { out.error = "查不到 " + mcu; return out; }
  const c = await step("createComponent", () => eda.sch_PrimitiveComponent.create(devs[0], 300, 300));
  out.compId = c.primitiveId;

  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  out.pinCount = pins.length;
  const norm = (s) => String(s).split("-")[0];

  out.results = [];
  for (const item of plan) {
    const p = pins.find(q => String(q.pinName) === item.pin) || pins.find(q => norm(q.pinName) === item.pin);
    if (!p) { out.results.push({ pin: item.pin, net: item.net, ok: false, reason: "no pin" }); continue; }
    const L = p.pinLength || 10;
    const ddx = { 0: -1, 90: 0, 180: 1, 270: 0 }[p.rotation] ?? -1;
    const ddy = { 0: 0, 90: -1, 180: 0, 270: 1 }[p.rotation] ?? 0;
    const jitter = [[0, 0], [1, 0], [-1, 0], [0, 1]];
    let ok = false, tries = 0;
    for (let i = 0; i < maxTry && !ok; i++) {
      const [jx, jy] = jitter[i % jitter.length];
      const before = await wireCount();
      try { await eda.sch_PrimitiveAttribute.createNetLabel(p.x + ddx * L + jx, p.y + ddy * L + jy, item.net); } catch (e) {}
      const after = await wireCount();
      tries = i + 1;
      ok = after > before;
    }
    out.results.push({ pin: item.pin, net: item.net, pinNumber: String(p.pinNumber), ok: ok, tries: tries });
  }
  await eda.sch_Document.save();

  out.pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  out.wires = await eda.sch_PrimitiveWire.getAll() || [];
} catch (e) {
  out.error = String((e && e.message) || e).slice(0, 200);
}
return out;
"""


def main() -> int:
    ir = parse_ioc(Path(r"D:\code2board\cases\case1_ioc\case1.ioc"))
    plan = [{"pin": p.pin, "net": (p.label or p.signal)} for p in ir.pins if p.kind not in SKIP]

    ed = Editor()
    v = ed.invoke(
        JS.replace("__PLAN__", json.dumps(plan)).replace("__MCU__", json.dumps("C8734")),
        timeout_ms=600_000,
    )
    for s in v.get("steps", []):
        print(f"  {'✅' if s['ok'] else '❌'} {s['name']} {s.get('err','')}")
    print("工程:", v.get("projectUuid"), "| 页:", v.get("pageUuid"), "| 脚数:", v.get("pinCount"))
    if v.get("error"):
        print("错误:", v["error"])

    ok_count = 0
    for r in v.get("results", []):
        if r.get("ok"):
            ok_count += 1
        print(f"  {'✅' if r.get('ok') else '❌'} {r['pin']}->{r['net']} (pin{r.get('pinNumber')}) tries={r.get('tries')}")
    total = len(plan)
    print(f"标签成功 {ok_count}/{total}")

    if v.get("pins"):
        pins = pins_from_raw(v["pins"])
        wires = wires_from_raw(v.get("wires") or [])
        nets = nets_from_geometry(pins, wires)
        print("几何推导:", json.dumps(nets, ensure_ascii=False))
        print("wire 总数:", len(wires))

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "r28_new_project.json").write_text(
        json.dumps({k: v.get(k) for k in ("projectUuid", "pageUuid", "pinCount", "results", "error")},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if ok_count == total else 2


if __name__ == "__main__":
    sys.exit(main())
