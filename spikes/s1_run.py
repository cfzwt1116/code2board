"""S1 实跑：建工程 → 建原理图页 → 按 C 号放器件 → 回读引脚。

用法:
  python spikes/s1_run.py C2040                 # 新建工程再跑
  python spikes/s1_run.py C2040 --no-project    # 复用当前已打开的工程（更快）
  python spikes/s1_run.py C2040 --no-project --only-page   # 只建原理图页，用来定位慢步骤

结果写入 spikes/out/s1_result.json
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda.cli import LcedaCli  # noqa: E402

OUT = Path(r"D:\code2board\spikes\out")

JS = r"""
const log = [];
const SKIP_PROJECT = __SKIP_PROJECT__;
const ONLY_PAGE = __ONLY_PAGE__;
const lcsc = __LCSC__;

const step = async (name, fn) => {
  try {
    const v = await fn();
    let brief = null;
    try {
      brief = (v === undefined || v === null) ? v : (typeof v === "string" ? v : JSON.parse(JSON.stringify(v).slice(0, 300)));
    } catch (e) { brief = "<unserializable>"; }
    log.push({ step: name, ok: true, v: brief });
    return v;
  } catch (e) {
    log.push({ step: name, ok: false, err: String((e && e.message) || e) });
    throw e;
  }
};

try {
  if (!SKIP_PROJECT) {
    const projName = "c2b-s1-" + Date.now();
    const proj = await step("createProject", () => eda.dmt_Project.createProject(projName));
    await step("openProject", () => eda.dmt_Project.openProject(proj));
  } else {
    await step("currentProjectInfo", () => eda.dmt_Project.getCurrentProjectInfo());
  }

  const sch = await step("createSchematic", () => eda.dmt_Schematic.createSchematic("main"));
  await step("createSchematicPage", () => eda.dmt_Schematic.createSchematicPage(sch));

  if (!ONLY_PAGE) {
    const devs = await step("getByLcscIds", () => eda.lib_Device.getByLcscIds([lcsc]));
    if (!devs || !devs.length) throw new Error("没有查到器件 " + lcsc);

    const comp = await step("createComponent", () => eda.sch_PrimitiveComponent.create(devs[0], 100, 100));
    let compId = null;
    if (comp) {
      compId = comp.primitiveId || comp.uuid || comp.id || null;
      log.push({ step: "componentKeys", keys: Object.keys(comp).slice(0, 25) });
    }
    log.push({ step: "componentId", v: compId });

    if (compId) {
      const pins = await step("getPins", () => eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(compId));
      log.push({ step: "pinCount", v: pins ? pins.length : 0 });
      if (pins && pins[0]) {
        log.push({ step: "pinKeys", keys: Object.keys(pins[0]).slice(0, 25) });
        try {
          log.push({ step: "pinSample", v: JSON.parse(JSON.stringify(pins.slice(0, 2)).slice(0, 500)) });
        } catch (e) {}
      }
    }
  }
} catch (e) {
  log.push({ step: "aborted", err: String((e && e.message) || e) });
}
return log;
"""


def pick_session(cli: LcedaCli) -> str:
    r = cli.run("session", "list")
    if not r.ok or not isinstance(r.value, list):
        raise SystemExit("session list 失败: " + str(r.error or r.raw)[:300])
    alive = [s for s in r.value if s.get("status") == "alive"]
    if not alive:
        raise SystemExit("没有 alive 会话")
    return alive[0]["sessionId"]


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    lcsc = args[0] if args else "C2040"

    cli = LcedaCli(timeout=400)
    sid = pick_session(cli)

    js = (
        JS.replace("__SKIP_PROJECT__", "true" if "--no-project" in flags else "false")
        .replace("__ONLY_PAGE__", "true" if "--only-page" in flags else "false")
        .replace("__LCSC__", json.dumps(lcsc))
    )

    res = cli.run(
        "invoke", "--ext-uuid", "eda", "--session", sid, "--timeout", "300000", "--code", js
    )
    print("invoke ok=", res.ok, "| error=", str(res.error)[:220])
    if not res.ok:
        print("raw=", (res.raw or "")[:600])
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "s1_result.json").write_text(
        json.dumps(res.value, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    for row in res.value or []:
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
