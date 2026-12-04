"""从几何对象推导引脚网络 —— 不依赖 sch_Netlist。

背景（docs/M1-round22/23）：`createNetLabel` 会在页面上创建带 `net` 的 wire，
但 `sch_Netlist.getNetlist()` 里的 `pins[].net` 并不稳定跟随更新。
而 wire 对象的 `line` 坐标 + `net` 名是**确定可读**的（实测 13 条线、坐标精确），
所以可以直接用「导线端点是否落在引脚端点上」来推导连接关系。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

ROTATION_DIR = {
    0: (-1, 0),
    90: (0, -1),
    180: (1, 0),
    270: (0, 1),
}


@dataclass(frozen=True)
class PinGeom:
    key: str
    x: float
    y: float
    rotation: int
    pin_length: float = 10.0

    @property
    def endpoint(self) -> tuple[float, float]:
        dx, dy = ROTATION_DIR.get(int(self.rotation), (-1, 0))
        return (self.x + dx * self.pin_length, self.y + dy * self.pin_length)


@dataclass(frozen=True)
class WireGeom:
    net: str
    points: tuple[tuple[float, float], ...]

    @property
    def endpoints(self) -> tuple[tuple[float, float], ...]:
        if not self.points:
            return ()
        if len(self.points) == 1:
            return (self.points[0],)
        return (self.points[0], self.points[-1])


def _close(a: tuple[float, float], b: tuple[float, float], tol: float) -> bool:
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def pins_from_raw(raw: Sequence[Mapping]) -> list[PinGeom]:
    out = []
    for p in raw:
        out.append(
            PinGeom(
                key=str(p.get("pinNumber")),
                x=float(p.get("x", 0)),
                y=float(p.get("y", 0)),
                rotation=int(p.get("rotation", 0) or 0),
                pin_length=float(p.get("pinLength", 10) or 10),
            )
        )
    return out


def wires_from_raw(raw: Sequence[Mapping]) -> list[WireGeom]:
    out = []
    for w in raw:
        line = w.get("line") or []
        pts = tuple((float(line[i]), float(line[i + 1])) for i in range(0, len(line) - 1, 2))
        out.append(WireGeom(net=(w.get("net") or "").strip(), points=pts))
    return out


def _touching_nets(
    pin: PinGeom, wire_list: Sequence[WireGeom], tol: float
) -> list[str]:
    ep = pin.endpoint
    names = {
        w.net.strip()
        for w in wire_list
        if w.net.strip() and any(_close(ep, p, tol) for p in w.endpoints)
    }
    return sorted(names)


def nets_from_geometry(
    pins: Iterable[PinGeom], wires: Iterable[WireGeom], tol: float = 1.0
) -> dict[str, str]:
    """返回 {pinKey: net}；同一引脚被多条导线命中时取字典序第一个网络名。"""
    wire_list = list(wires)
    result: dict[str, str] = {}
    for pin in pins:
        names = _touching_nets(pin, wire_list, tol)
        if names:
            result[pin.key] = names[0]
    return result


def conflicts(pins: Iterable[PinGeom], wires: Iterable[WireGeom], tol: float = 1.0) -> dict[str, list[str]]:
    """返回被多个不同网络名同时命中的引脚（几何冲突）。"""
    wire_list = list(wires)
    out: dict[str, list[str]] = {}
    for pin in pins:
        names = _touching_nets(pin, wire_list, tol)
        if len(names) > 1:
            out[pin.key] = names
    return out
