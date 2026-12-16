"""可复现的「固件决策 → 参考设计 → 立创EDA 工程 → 制造文件核验」流程。

用法（CLI）：
    c2b board 1 --root runs/rev2-1          # 新建并全量构建
    c2b board 1 --root runs/rev2-1 --verify # 只重开已建好的工程做核验与导出

流程：decisions.json → verify_inputs（重扫输入）→ f103.synthesize（参考设计）
      → 新建本地工程 → 原理图 → 导入 PCB → 画板框/安装孔 → 布线 → 底层铺铜
      → DRC → 逐针核验 → 制造文件导出 → copper/manufacture 独立核验。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if not (ROOT_DIR / "cases").is_dir():  # 非可编辑安装时退回到当前目录
    ROOT_DIR = Path.cwd()


def load_design(case: int, decisions_path: Path | None = None):
    from code2board.agent.decisions import Decisions
    from code2board.agent.intent import verify_inputs
    from code2board.synth.f103 import synthesize

    base = ROOT_DIR / "cases" / f"case{case}_ioc"
    decisions_path = decisions_path or (ROOT_DIR / "runs" / "inference" / f"{case}.json")
    dec = Decisions.load(decisions_path)
    ir = verify_inputs(base / f"case{case}.ioc", base / "firmware", dec)
    return synthesize(ir, dec)


def build(design, root: Path) -> dict:
    """在 root/C2B 新建工程并走完 原理图 → PCB → 布线 → 铺铜 → DRC。"""
    from code2board.eda.cli import LcedaCli
    from code2board.eda.generate import (
        add_ground_plane, check_ground_plane, drc, layout, make_sheet, read_board, route,
    )
    from code2board.eda.project import isolated, new_index

    cli = LcedaCli()
    path = root / "C2B" / "C2B.eprj3"
    if not path.exists():
        path = new_index(root / "C2B")
    with isolated(cli, path) as editor:
        sheet = make_sheet(editor, design)
        print(f"原理图: {len(sheet)} 个位号", flush=True)
        board = layout(editor, design)
        print(f"PCB 布局: {len(board['parts'])} 个器件, 板框 {board['outline']}", flush=True)
        print("布线:", route(editor, design), flush=True)
        add_ground_plane(editor, design)
        print("铺铜:", check_ground_plane(editor), flush=True)
        report = drc(editor)
        print("DRC:", report, flush=True)
        board = read_board(editor, design)
    (root / "board.json").write_text(json.dumps(board, ensure_ascii=False), encoding="utf-8")
    return board


def verify(design, root: Path) -> dict:
    """重开已建工程：读回板子、独立核验铜层、导出并核验制造文件、写预览图。"""
    from code2board.eda.cli import LcedaCli
    from code2board.eda.export import save_all, save_preview
    from code2board.eda.generate import check_ground_plane, drc, read_board
    from code2board.eda.project import isolated, open_doc
    from code2board.verify.copper import verify_copper
    from code2board.verify.manufacture import verify_exports

    cli = LcedaCli()
    path = root / "C2B" / "C2B.eprj3"
    with isolated(cli, path) as editor:
        open_doc(editor, pcb=False)
        for kind in ("schematic.svg", "schematic.png"):
            try:
                save_preview(editor, kind, root)
            except Exception as exc:  # noqa: BLE001
                print(f"原理图预览失败 {kind}: {exc}", flush=True)
        open_doc(editor, pcb=True)
        report = drc(editor)
        print("DRC:", report, flush=True)
        print("铺铜:", check_ground_plane(editor), flush=True)
        board = read_board(editor, design)
        copper = verify_copper(design, board)
        print("铜层核验:", copper, flush=True)
        files = save_all(editor, root / "exports")
        made = verify_exports(files, design, board)
        print("制造文件核验:", made, flush=True)
        for kind in ("pcb.png", "nets.356a"):
            save_preview(editor, kind, root)
        try:
            save_preview(editor, "assembly.png", root)
        except Exception as exc:  # noqa: BLE001
            print("3D 预览失败:", exc, flush=True)
        result = {
            "case": root.name,
            "drc": report,
            "copper": copper,
            "manufacture": made,
            "parts": len(design.parts),
            "nets": len(design.nets),
            "netlist_sha256": design.digest(),
        }
    (root / "verify.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def add_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("case", type=int, choices=[1, 2, 3])
    parser.add_argument("--root", default=None, help="产物目录，默认 runs/revN-1")
    parser.add_argument("--decisions", default=None, help="decisions.json，默认 runs/inference/N.json")
    parser.add_argument("--verify", action="store_true", help="只重开已建工程做核验与导出")


def run(args) -> int:
    root = Path(args.root) if args.root else ROOT_DIR / "runs" / f"rev{args.case}-1"
    if not root.is_absolute():
        root = ROOT_DIR / root
    design = load_design(args.case, Path(args.decisions) if args.decisions else None)
    print(f"设计: {len(design.parts)} 器件 / {len(design.nets)} 网络 / {design.digest()[:12]}", flush=True)

    if args.verify:
        result = verify(design, root)
    else:
        board = build(design, root)
        print(f"板子读回: {len(board['lines'])} 线段 / {len(board['vias'])} 过孔", flush=True)
        result = verify(design, root)
    print(json.dumps(result, ensure_ascii=False)[:600])
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="参考设计流水线：decisions → 参考设计 → 工程 → DRC → 核验导出")
    add_args(ap)
    return run(ap.parse_args(argv))
