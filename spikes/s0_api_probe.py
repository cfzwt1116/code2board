"""S0 第二步：读取编辑器 eda.* 命名空间的方法清单，检索 S1-S5 需要的方法。

用法：python spikes/s0_api_probe.py
前置：嘉立创EDA 专业版已启动（GUI 窗口存在），doctor 通过。
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.eda.cli import LcedaCli  # noqa: E402

OUT = Path(r"D:\code2board\spikes\out")

INTROSPECT_JS = r"""
const out = {};
for (const ns of Object.keys(eda)) {
  if (!/^(sch|pcb|lib|dmt|sys)_/.test(ns)) continue;
  const obj = eda[ns];
  const names = new Set();
  let p = obj;
  while (p && p !== Object.prototype) {
    for (const k of Object.getOwnPropertyNames(p)) if (k !== 'constructor') names.add(k);
    p = Object.getPrototypeOf(p);
  }
  out[ns] = [...names].sort();
}
return out;
"""

KEYWORDS = {
    "S1 按C号放器件/读引脚": r"Lcsc|getByLcsc|create|getAllPins",
    "S2 网络标签/网表": r"NetFlag|NetLabel|NetPort|Netlist|Wire",
    "S3 导入PCB/自动布线": r"import|Import|AutoRoute|autoRoute|Route|route",
    "S4 DRC/导出": r"Drc|DRC|check|Gerber|Bom|BOM|PickAndPlace|Coordinate",
    "S5 保存/工程": r"save|Save|Project",
}


def pick_session(cli: LcedaCli) -> str:
    r = cli.run("session", "list")
    if not r.ok or not isinstance(r.value, list):
        raise SystemExit("session list 失败: " + str(r.error or r.raw)[:300])
    alive = [s for s in r.value if s.get("status") == "alive"]
    if not alive:
        raise SystemExit("没有 alive 会话：请先在 GUI 里打开一个编辑器窗口")
    return alive[0]["sessionId"]


def main() -> int:
    cli = LcedaCli(timeout=180)
    sid = pick_session(cli)
    print("session:", sid)

    r = cli.run("invoke", "--ext-uuid", "eda", "--session", sid, "--code", INTROSPECT_JS)
    print("invoke ok=", r.ok, "| error=", str(r.error)[:300])
    if not r.ok or not isinstance(r.value, dict):
        print("raw=", (r.raw or "")[:800])
        return 1

    tree = r.value
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "api_tree.json").write_text(
        json.dumps(tree, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print("命名空间数:", len(tree), "| 方法总数:", sum(len(v) for v in tree.values()))
    print()
    for title, pat in KEYWORDS.items():
        rx = re.compile(pat)
        rows = []
        for ns in sorted(tree):
            hits = [m for m in tree[ns] if rx.search(m)]
            if hits:
                rows.append(ns + ": " + ", ".join(hits[:10]))
        print("##", title, "->", len(rows), "个命名空间命中")
        for line in rows[:8]:
            print("   ", line)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
