"""S1 探测：按立创 C 号取器件，看返回结构，判断能否直接喂给 sch_PrimitiveComponent.create。

用法: python spikes/s1_probe.py [C号...]
"""

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.cli import LcedaCli  # noqa: E402


def pick_session(cli: LcedaCli) -> str:
    r = cli.run("session", "list")
    if not r.ok or not isinstance(r.value, list):
        raise SystemExit("session list 失败: " + str(r.error or r.raw)[:300])
    alive = [s for s in r.value if s.get("status") == "alive"]
    if not alive:
        raise SystemExit("没有 alive 会话")
    return alive[0]["sessionId"]


def main() -> int:
    ids = sys.argv[1:] or ["C2040"]
    cli = LcedaCli(timeout=180)
    sid = pick_session(cli)

    js = """
const ids = %s;
const r = await eda.lib_Device.getByLcscIds(ids);
let sample = null, keys = null;
try {
  if (r && r[0]) {
    keys = Object.keys(r[0]).slice(0, 40);
    sample = JSON.parse(JSON.stringify(r[0]).slice(0, 1200));
  }
} catch (e) { sample = String(e); }
return { count: Array.isArray(r) ? r.length : (r ? 1 : 0), keys: keys, sample: sample };
""" % json.dumps(ids)

    res = cli.run("invoke", "--ext-uuid", "eda", "--session", sid, "--code", js)
    print("invoke ok=", res.ok, "| error=", str(res.error)[:200])
    if not res.ok:
        print("raw=", (res.raw or "")[:600])
        return 1
    print(json.dumps(res.value, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
