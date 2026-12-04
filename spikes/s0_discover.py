"""S0：摸清本机 lceda-pro 的真实命令和扩展 API。

用法（装好嘉立创EDA专业版客户端、并打开编辑器之后）：
    python spikes/s0_discover.py

输出全部存到 spikes/out/，不改动任何工程：
- help_*.txt     各子命令的 --help 原文（确认会话参数写法等）
- doctor.json    运行环境检查
- api_tree.json  编辑器里 eda.* 的全部命名空间和方法名（invoke 内省）
- api_hits.txt   与 S1–S5 相关的方法名检索结果
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from code2board.eda.cli import LcedaCli  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"

SUBCOMMANDS = [(), ("session",), ("session", "open"), ("invoke",), ("doc",), ("mcp",), ("doctor",), ("open",)]

# 列出 eda 上所有 sch_/pcb_/lib_/dmt_/sys_ 命名空间及其方法名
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

# 每项验证要找的关键方法
KEYWORDS = {
    "S1 按C号放器件/读引脚": r"Lcsc|getByLcsc|create|getAllPins",
    "S2 网络标签/网表": r"NetFlag|NetLabel|NetPort|Netlist|Wire",
    "S3 导入PCB/自动布线": r"import|Import|AutoRoute|autoRoute|Route|route",
    "S4 DRC/导出": r"Drc|DRC|check|Gerber|Bom|BOM|PickAndPlace|Coordinate",
    "S5 保存/工程": r"save|Save|Project",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cli = LcedaCli()
    print(f"可执行文件：{cli.exe}")

    for sub in SUBCOMMANDS:
        name = "_".join(sub) or "root"
        (OUT / f"help_{name}.txt").write_text(cli.help(*sub), encoding="utf-8")
    print("已保存各子命令帮助 → spikes/out/help_*.txt")

    doctor = cli.doctor()
    (OUT / "doctor.json").write_text(
        json.dumps({"ok": doctor.ok, "value": doctor.value, "error": doctor.error, "raw": doctor.raw},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"doctor ok={doctor.ok}")
    if not doctor.ok:
        print("编辑器未连接：请先打开嘉立创EDA专业版，再重跑本脚本。")
        return

    tree = cli.invoke(INTROSPECT_JS)
    (OUT / "api_tree.json").write_text(
        json.dumps({"ok": tree.ok, "value": tree.value, "error": tree.error, "raw": tree.raw},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if not tree.ok or not isinstance(tree.value, dict):
        print("invoke 失败：查看 help_invoke.txt 确认会话参数写法，必要时设置 C2B_SESSION_FLAG。")
        return

    lines: list[str] = []
    for title, pattern in KEYWORDS.items():
        lines.append(f"## {title}")
        rx = re.compile(pattern)
        for ns, methods in sorted(tree.value.items()):
            hits = [m for m in methods if rx.search(m)]
            if hits:
                lines.append(f"{ns}: {', '.join(hits)}")
        lines.append("")
    (OUT / "api_hits.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"命名空间 {len(tree.value)} 个，检索结果 → spikes/out/api_hits.txt")


if __name__ == "__main__":
    main()
