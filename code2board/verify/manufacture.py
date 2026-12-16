"""Cross-check EDA exports against the independently specified design and the reopened PCB."""

import json
import re
import zipfile
from pathlib import Path

from code2board.synth.f103 import Design


def _rows(path):
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book.active.values
        fields = next(rows)
        for values in rows:
            if any(x not in (None, "") for x in values):
                yield dict(zip(fields, values))
    finally:
        book.close()


def check_bom(path: Path, design: Design) -> int:
    expected = {p.ref: p.lcsc for p in design.parts}
    actual = {}
    for row in _rows(path):
        refs = [x.strip() for x in str(row["Designator"]).split(",")]
        if len(refs) != row["Quantity"]:
            raise ValueError(f"BOM 数量不符 {refs}")
        for ref in refs:
            if ref in actual:
                raise ValueError(f"BOM 位号重复 {ref}")
            actual[ref] = row["Supplier Part"]
    if actual != expected:
        raise ValueError(f"BOM 与预期物料不一致 {actual.items() ^ expected.items()}")
    return len(actual)


def check_pnp(path: Path, design: Design) -> int:
    expected = {p.ref: p for p in design.parts}
    for row in _rows(path):
        ref = row["Designator"]
        p = expected.pop(ref, None)
        if not p:
            raise ValueError(f"坐标表多余或重复位号 {ref}")
        x, y = (float(str(row[key]).removesuffix("mm")) for key in ("Mid X", "Mid Y"))
        if (abs(x - p.x * .0254) > .01 or abs(y + p.y * .0254) > .01 or row["Layer"] != "T"
                or int(row["Pins"]) != (48 if ref == "U1" else len(p.pins))
                or float(row["Rotation"]) % 360 != p.angle % 360):
            raise ValueError(f"坐标表位置或方向不符 {ref}")
    if expected:
        raise ValueError(f"坐标表缺少 {list(expected)}")
    return len(design.parts)


def _check_probe(probe: dict, board: dict) -> int:
    if probe["lengthUnit"] != "mil":
        raise ValueError("飞针文件单位不符")
    expected = {f"{ref}_{pad}": pin for ref, obj in board["parts"].items() for pad, pin in obj["pins"].items()}
    found = set()
    for row in probe["pins"]["rows"]:
        record = dict(zip(probe["pins"]["fields"], row))
        key = record["PIN_NAME"]
        # Through-hole pins may appear more than once. NC terminals get NET_n in this export.
        if key not in expected:
            if not record["PIN_TYPE"] in ("SMD", "DIP"):
                continue
            raise ValueError(f"飞针文件包含未定义的焊盘 {key}")
        pin = expected[key]
        if (abs(record["PIN_X"] - pin["x"]) > .12 or abs(record["PIN_Y"] + pin["y"]) > .12
                or (pin["net"] and record["NET_NAME"] != pin["net"])):
            raise ValueError(f"飞针端点不符 {key}")
        found.add(key)
    if found != set(expected):
        raise ValueError(f"飞针文件缺少 {sorted(set(expected) - found)}")
    return len(found)


def _drill(data: bytes, expected: list):
    if b"METRIC" not in data or b"M30" not in data:
        raise ValueError("钻孔单位或结束标志无效")
    points = re.findall(rb"^X([-\d.]+)Y([-\d.]+)", data, re.M)
    missing = list(expected)
    for x, y in points:
        match = next((pt for pt in missing if abs(float(x) - pt[0] * .0254) < .01
                      and abs(float(y) + pt[1] * .0254) < .01), None)
        if match is None:
            raise ValueError("钻孔文件存在未知孔位")
        missing.remove(match)
    if missing:
        raise ValueError(f"钻孔文件缺少 {missing}")
    return len(points)


def check_gerber(path: Path, design: Design, board: dict) -> dict:
    with zipfile.ZipFile(path) as archive:
        if archive.testzip():
            raise ValueError("Gerber ZIP 校验失败")
        layers = {}
        for suffix in ("GTL", "GBL", "GTO", "GTS", "GBS", "GKO"):
            hits = [name for name in archive.namelist() if name.endswith("." + suffix)]
            if len(hits) != 1:
                raise ValueError(f"Gerber 层缺失或重复 {suffix}")
            data = archive.read(hits[0])
            if not data.rstrip().endswith(b"M02*") or b"%MOMM*" not in data or not re.search(rb"D0[13]\*", data):
                raise ValueError(f"Gerber 层无有效绘图数据 {suffix}")
            layers[suffix] = data
        if b"G36*" not in layers["GBL"] or b"G37*" not in layers["GBL"]:
            raise ValueError("Gerber 底层未发现铺铜区域")
        outline = re.findall(rb"X(-?\d+)Y(-?\d+)D0[12]\*", layers["GKO"])
        w, h = design.width * 2540, -design.height * 2540
        if [(int(x), int(y)) for x, y in outline] != [(0, 0), (w, 0), (w, h), (0, h), (0, 0)]:
            raise ValueError("Gerber 板框尺寸或闭合情况不符")
        through = [(pad["x"], pad["y"]) for part in board["parts"].values()
                   for pad in part["pins"].values() if pad["hole"]]
        npth = archive.read("Drill_NPTH_Through.DRL")
        if not re.search(rb"T\d+C2\.54(?:0*)\s", npth):
            raise ValueError("安装孔直径不符")
        vias = [(v[1], v[2]) for v in board["vias"]]
        return {
            "layers": list(layers),
            "pins": _check_probe(json.loads(archive.read("FlyingProbeTesting.json")), board),
            "mounts": _drill(npth, design.holes),
            # The combined plated file contains both connector drills and vias.
            "plated": _drill(archive.read("Drill_PTH_Through.DRL"), through + vias),
            "vias": _drill(archive.read("Drill_PTH_Through_Via.DRL"), vias) if vias else 0,
        }


def verify_exports(files: dict, design: Design, board: dict) -> dict:
    try:
        return {
            "bom": check_bom(Path(files["bom"]), design),
            "pnp": check_pnp(Path(files["pnp"]), design),
            "gerber": check_gerber(Path(files["gerber"]), design, board),
        }
    except (KeyError, StopIteration, zipfile.BadZipFile, TypeError) as e:
        raise ValueError(f"无法核验制造文件 {e}") from e
