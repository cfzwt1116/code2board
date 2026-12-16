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

    # 1) 本机 Python 侧依赖与知识库（与编辑器无关，先查，失败也要能说清）
    problems: list[str] = []
    for mod in ("yaml", "pydantic"):
        try:
            __import__(mod)
            print(f"依赖 {mod}: OK")
        except ImportError:
            problems.append(f"缺少 Python 包 {mod}")
            print(f"依赖 {mod}: 缺失")

    try:
        from code2board.kb.loader import list_modules, list_mcus

        mods, mcus = list_modules(), list_mcus()
        print(f"知识库: {len(mods)} 个模块 / {len(mcus)} 个 MCU 模板")
        if not mods or not mcus:
            problems.append("知识库为空，检查 code2board/kb/data/")
    except Exception as e:  # noqa: BLE001
        problems.append(f"知识库加载失败：{e}")
        print(f"知识库: 加载失败 {e}")

    # 2) 编辑器侧
    try:
        cli = LcedaCli()
    except CliError as e:
        print(f"编辑器: {e}")
        print(f"\n结论：{len(problems) + 1} 个问题")
        return 1

    r = cli.doctor()
    print(f"\n可执行文件：{cli.exe}")
    print(json.dumps({"ok": r.ok, "value": r.value, "error": r.error}, ensure_ascii=False, indent=2))
    if not r.ok or (isinstance(r.value, dict) and r.value.get("connected") is False):
        problems.append("编辑器连接异常")

    if problems:
        print("\n需要处理：")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("\n结论：环境自检通过")
    return 0


def _cmd_intent(args: argparse.Namespace) -> int:
    from pathlib import Path

    from code2board.agent.intent import IntentError, run_intent
    from code2board.agent.models import ModelRefused, ModelUnavailable, load_model

    try:
        model = load_model(args.model)
        d = run_intent(Path(args.ioc), Path(args.src), model)
    except (ModelUnavailable, ModelRefused, IntentError) as e:
        print(f"停止：{e}")
        return 3
    out = Path(args.out)
    d.save(out)
    print(f"模型：{d.made_by[0].vendor}/{d.made_by[0].model}    决策摘要：{d.content_digest()[:12]}")
    for m in d.intent:
        flag = "  ⚠ 待确认" if m.needs_confirmation else ""
        pins = " ".join(f"{k}={v}" for k, v in m.pins.items())
        addr = f" @{m.address}" if m.address else ""
        print(f"  {m.id:<8} {m.module_type:<20} {m.bus or '':<6}{addr:<7} {pins}  ({m.confidence:.2f}){flag}")
    print(f"已写入 {out}，推断 {len(d.attempts)} 次，用时 {sum(a.elapsed_ms for a in d.attempts) / 1000:.1f} 秒")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    from code2board.synth.pipeline import run_ioc

    res = run_ioc(
        args.ioc,
        mcu_lcsc=args.mcu,
        page_uuid=args.page,
        art_dir=args.art_dir,
        decisions=getattr(args, "decisions", None),
        allow_unverified_decisions=getattr(args, "allow_sample", False),
    )
    print(f"{res.pin_summary}  DRC totalCount={res.drc_total}")
    for row in res.mapping:
        mark = "OK " if row["inPcb"] else "MISS"
        print(f"  [{mark}] {row['irPin']}({row['net']}) -> pin{row['symbolPin']}")
    if res.artifacts:
        print("产物:", res.artifacts)
    if res.warnings:
        print("警告:", res.warnings)
    if res.run_dir:
        print("运行记录:", res.run_dir)
    return 0


def _cmd_board(args: argparse.Namespace) -> int:
    from code2board.synth.rev import run

    return run(args)


def _cmd_plan(args: argparse.Namespace) -> int:
    import json as _json
    from pathlib import Path as _Path

    from code2board.agent.decisions import Decisions
    from code2board.kb.loader import load_mcu
    from code2board.synth.plan import plan_from_decisions

    dec = Decisions.model_validate_json(_Path(args.decisions).read_text(encoding="utf-8"))
    mcu = load_mcu(args.mcu)
    rep = plan_from_decisions(dec, mcu, chip_level=args.chip_level)
    if dec.provenance() != "model":
        print(f"注意：决策来源是 {dec.provenance()}（手写样例或假模型），不是真实大模型输出")

    print(f"MCU: {mcu.part} ({mcu.lcsc})  模块 {len(rep.modules)} 个")
    print(f"BOM {len(rep.bom.lines)} 行  |  引脚分配 {len(rep.pin_assignments)} 条"
          f"  |  错误 {len(rep.errors)}  警告 {len(rep.warnings)}")
    for line in rep.bom.lines:
        print(f"  [{line.mode:7s}] {line.query:28s} x{line.qty}  ({line.module_id}/{line.role})")
    for e in rep.errors:
        print("  ERROR:", e)
    for w in rep.warnings:
        print("  WARN :", w)
    if args.out:
        _Path(args.out).write_text(
            _json.dumps(rep.as_dict(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print("报告:", args.out)
    return 0 if rep.ok else 4


def _cmd_vision(args: argparse.Namespace) -> int:
    import json as _json
    from pathlib import Path as _Path

    from code2board.kb.loader import list_modules, load_mcu, load_module
    from code2board.vision.breadboard import BreadboardObservation, review, summarize

    obs = BreadboardObservation.model_validate_json(_Path(args.observation).read_text(encoding="utf-8"))
    library = [load_module(m) for m in list_modules()]
    mcu = load_mcu(args.mcu)

    known = set(mcu.system_pins) | {"3V3", "5V", "GND", "VIN", "VCC", "VDD", "VSS"}
    if args.ioc:
        from code2board.ingest.ioc_parser import parse_ioc

        known |= {p.pin for p in parse_ioc(_Path(args.ioc)).pins}
    else:
        # 没有 .ioc 就不知道 MCU 实际用了哪些引脚，所有连线都会判"端点未知"，
        # 看起来像连线全错。这里必须先说清前提。
        print(
            "提示：未提供 --ioc，MCU 引脚无法识别，所有连线都会被判「端点未知」；"
            "连线校验结果不可用于判断接线对错。",
            file=sys.stderr,
        )

    plan = review(obs, library, known)
    print(summarize(plan))
    for m in plan.matches:
        tag = m.spec.id if m.spec else "待确认"
        print(f"  [{tag}] {m.obs.label}  ({m.reason})")
    for w in plan.wire_checks:
        print(f"  {'OK  ' if w.ok else 'BAD '} {w.wire.from_label} -> {w.wire.to_label}  {w.reason}")
    if args.out:
        _Path(args.out).write_text(
            _json.dumps(
                {
                    "summary": summarize(plan),
                    "matches": [
                        {
                            "label": m.obs.label,
                            "module": m.spec.id if m.spec else None,
                            "confidence": m.obs.confidence,
                            "needsConfirmation": m.needs_confirmation,
                            "reason": m.reason,
                        }
                        for m in plan.matches
                    ],
                    "wires": [
                        {"from": w.wire.from_label, "to": w.wire.to_label, "ok": w.ok, "reason": w.reason}
                        for w in plan.wire_checks
                    ],
                    "warnings": plan.warnings,
                },
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )
        print("报告:", args.out)
    return 0 if not plan.unresolved and not plan.bad_wires else 5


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

    i = sub.add_parser("intent", help="大模型读固件，推断每个引脚接了什么模块，写出 decisions.json")
    i.add_argument("--ioc", required=True)
    i.add_argument("--src", required=True, help="固件工程根目录")
    i.add_argument("--model", required=True, help="厂商名，见 code2board/agent/vendors.toml")
    i.add_argument("--out", default="decisions.json")
    i.set_defaults(func=_cmd_intent)

    r = sub.add_parser("run", help="端到端主链路：.ioc -> 器件 -> 引脚契约 -> PCB -> DRC -> 导出")
    r.add_argument("ioc")
    r.add_argument("--mcu", default="C8734", help="MCU 的立创编号")
    r.add_argument("--page", default=None, help="指定原理图页 uuid")
    r.add_argument("--art-dir", default=None, help="产物目录（默认 runs/<时间戳>）")
    r.add_argument("--decisions", default=None, help="decisions.json：给了就把外设模块也放到原理图上")
    r.add_argument("--allow-sample", action="store_true",
                   help="允许手写样例/假模型决策（仅调试；运行记录会标注来源）")
    r.set_defaults(func=_cmd_run)

    bd = sub.add_parser(
        "board", help="参考设计流水线：decisions -> 参考设计 -> 工程 -> 布线/铺铜 -> DRC -> 核验导出"
    )
    from code2board.synth.rev import add_args as _add_board_args

    _add_board_args(bd)
    bd.set_defaults(func=_cmd_board)

    pl = sub.add_parser("plan", help="从 decisions.json 生成 BOM 与冲突报告（纯本地，不碰编辑器）")
    pl.add_argument("decisions")
    pl.add_argument("--mcu", default="stm32f103c8", help="MCU 模板名或型号")
    pl.add_argument("--chip-level", action="store_true", help="按芯片级拆器件（默认载板模式）")
    pl.add_argument("--out", default=None, help="把报告写成 json")
    pl.set_defaults(func=_cmd_plan)

    v = sub.add_parser("vision", help="面包板观测 JSON -> 器件匹配 + 连线校验（不调模型）")
    v.add_argument("observation")
    v.add_argument("--mcu", default="stm32f103c8")
    v.add_argument("--ioc", default=None, help="提供 .ioc 可把用户引脚也纳入已知端点")
    v.add_argument("--out", default=None)
    v.set_defaults(func=_cmd_vision)

    args = parser.parse_args(argv)
    try:
        rc = args.func(args)
        # 部分命令历史上返回 None，统一成 0，避免 CI/脚本判断返回码时踩坑
        return 0 if rc is None else rc
    except FileNotFoundError as e:
        print(f"文件不存在：{e.filename}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("已中断", file=sys.stderr)
        return 130
    except Exception as e:  # noqa: BLE001
        # 输入格式问题（无效 .ioc / decisions 字段缺失）与编辑器侧失败都走这里，
        # 给出单行可读信息而不是 traceback
        name = type(e).__name__
        if name in {"ValueError", "ValidationError", "EditorError", "EditorSessionError"}:
            print(f"错误：{e}", file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    raise SystemExit(main())
