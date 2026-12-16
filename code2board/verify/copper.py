"""Independent two-layer copper check for the F103 generator's supported shapes.

Unions use physical overlap, never net labels. Through pads and vias join the
layers. NC pads remain in the graph to catch accidental contact. No pours.
"""

from collections import defaultdict
from math import hypot

from code2board.synth.f103 import Design


def _pad(p):
    from shapely import LineString, Point, box
    from shapely.affinity import rotate, scale

    x, y = p["x"], p["y"]
    kind, w, h, *_ = p["pad"]
    if kind == "RECT":
        shape = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    elif kind == "ELLIPSE":
        shape = scale(Point(x, y).buffer(1), w / 2, h / 2)
    elif kind == "OVAL":
        radius = min(w, h) / 2
        dx, dy = w / 2 - radius, h / 2 - radius
        shape = LineString([(x - dx, y - dy), (x + dx, y + dy)]).buffer(radius)
    else:
        raise ValueError(f"不支持的焊盘形状 {kind}")
    return rotate(shape, -p["angle"], origin=(x, y))


def verify_copper(design: Design, board: dict) -> dict:
    from shapely import LineString, Point, STRtree, box

    w, h = design.width, design.height
    if board.get("outline") != [[0, 0, "L", w, 0, w, -h, 0, -h, 0, 0]]:
        raise ValueError("板框未闭合或与尺寸不符")
    bounds = box(0, 0, w, h)
    shapes, layers, owners, nodes = [], [], [], []
    lengths = defaultdict(float)

    def add(shape, layer, net, name):
        if not bounds.contains(shape) or layer not in (1, 2, 12):
            raise ValueError(f"{name} 越出板框或层号无效")
        shapes.append(shape)
        layers.append(layer)
        owners.append(net or f"NC:{name}")
        nodes.append(name)

    for ref, obj in board["parts"].items():
        for number, p in obj["pins"].items():
            add(_pad(p), p["layer"], p["net"], f"{ref}.{number}")
    for i, (net, layer, x1, y1, x2, y2, width) in enumerate(board["lines"]):
        if net not in design.nets or width <= 0 or layer not in (1, 2):
            raise ValueError(f"铜线 {i} 网络或尺寸无效")
        lengths[net] += hypot(x2 - x1, y2 - y1)
        add(LineString([(x1, y1), (x2, y2)]).buffer(width / 2), layer, net, f"track{i}")
    for i, (net, x, y, diameter, drill) in enumerate(board["vias"]):
        if net not in design.nets or not 0 < drill < diameter:
            raise ValueError(f"过孔 {i} 网络或尺寸无效")
        add(Point(x, y).buffer(diameter / 2), 12, net, f"via{i}")

    parents = list(range(len(shapes)))

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    tree = STRtree(shapes)
    for i, shape in enumerate(shapes):
        for j in tree.query(shape, predicate="intersects"):
            if j >= i or (layers[i] != layers[j] and 12 not in (layers[i], layers[j])):
                continue
            if owners[i] != owners[j]:
                raise ValueError(f"铜层短接 {nodes[i]}({owners[i]}) / {nodes[j]}({owners[j]})")
            parents[root(i)] = root(j)
    groups = defaultdict(lambda: defaultdict(list))
    for i, name in enumerate(nodes):
        groups[owners[i]][root(i)].append(name)
    checked = {}
    for net, required in design.nets.items():
        islands = groups[net]
        have = [n for group in islands.values() for n in group if "." in n]
        if len(islands) != 1 or sorted(have) != required or not lengths[net]:
            raise ValueError(f"铜层断路或端点不符 {net}，连通分组 {list(islands.values())}")
        checked[net] = {"pads": len(have), "length_mm": round(lengths[net] * .0254, 2)}
    return checked
