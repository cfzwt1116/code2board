"""命令行入口：c2b。"""

from __future__ import annotations

import argparse
import json
import sys


def _cmd_parse_ioc(args: argparse.Namespace) -> int:
    from code2board.ingest.ioc_parser import parse_ioc

    ir = parse_ioc(args.ioc)
    if args.json:
        print(ir.model_dump_json(indent=2))
        return 0
    print(f"工程：{ir.project_name or '-'}    MCU：{ir.mcu.part}（{ir.mcu.package or '?'}）")
    print(f"时钟：HSE={ir.clock.hse_hz or '-'} Hz  SYSCLK={ir.clock.sysclk_hz or '-'} Hz")
    print(f"外设：{', '.join(ir.peripherals) or '-'}")
    print(f"占用引脚 {len(ir.pins)} 个：")
    for p in ir.pins:
        extra = f"  [{p.label}]" if p.label else ""
        print(f"  {p.pin:<5} {p.signal:<22} {p.kind.value}{extra}")
    return 0


def _cmd_doctor(_: argparse.Namespace) -> int:
    from code2board.eda.cli import CliError, LcedaCli

    try:
        cli = LcedaCli()
    except CliError as e:
        print(e)
        return 2
    r = cli.doctor()
    print(f"可执行文件：{cli.exe}")
    print(json.dumps({"ok": r.ok, "value": r.value, "error": r.error}, ensure_ascii=False, indent=2))
    return 0 if r.ok else 1


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="c2b", description="码到板成：固件原型 → 可量产电路板")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("parse-ioc", help="解析 CubeMX .ioc，输出引脚占用")
    p.add_argument("ioc")
    p.add_argument("--json", action="store_true", help="输出完整 BoardIR JSON")
    p.set_defaults(func=_cmd_parse_ioc)

    d = sub.add_parser("doctor", help="检查嘉立创EDA CLI 是否可用")
    d.set_defaults(func=_cmd_doctor)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
