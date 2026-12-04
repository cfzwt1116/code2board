"""知识库加载：MCU 最小系统模板（YAML）+ 模块目录（catalog.py）。

设计约定见 data/mcus/*.yaml 顶部注释：引脚写**符号引脚名**，运行时再映射 pinNumber。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DATA_DIR = Path(__file__).parent / "data"
MCU_DIR = DATA_DIR / "mcus"


@dataclass(frozen=True)
class McuTemplate:
    part: str
    lcsc: str
    package: str
    power_nets: dict[str, list[str]] = field(default_factory=dict)  # {net: [pinName...]}
    debug_pins: tuple[str, ...] = ()
    oscillator_pins: tuple[str, ...] = ()
    boot_pin: str | None = None
    supply_voltage: tuple[float, float] | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def system_pins(self) -> set[str]:
        """由最小系统占用的引脚（用户模块不得再使用）。"""
        pins: set[str] = set(self.debug_pins) | set(self.oscillator_pins)
        if self.boot_pin:
            pins.add(self.boot_pin)
        for group in self.power_nets.values():
            pins.update(group)
        return pins

    def power_pins(self, net: str) -> list[str]:
        return list(self.power_nets.get(net, []))


def _to_template(doc: dict[str, Any]) -> McuTemplate:
    power_nets: dict[str, list[str]] = {}
    for entry in doc.get("power") or []:
        net = str(entry.get("net") or "")
        if net:
            power_nets[net] = [str(p) for p in (entry.get("pins") or [])]

    voltage = doc.get("supply_voltage")
    return McuTemplate(
        part=str(doc.get("part") or ""),
        lcsc=str(doc.get("lcsc") or ""),
        package=str(doc.get("package") or ""),
        power_nets=power_nets,
        debug_pins=tuple(str(p) for p in ((doc.get("debug") or {}).get("pins") or [])),
        oscillator_pins=tuple(str(p) for p in ((doc.get("oscillator") or {}).get("pins") or [])),
        boot_pin=((doc.get("boot") or {}).get("pin") or None),
        supply_voltage=tuple(float(v) for v in voltage) if voltage else None,  # type: ignore[arg-type]
        raw=doc,
    )


def list_mcus() -> list[str]:
    if not MCU_DIR.exists():
        return []
    return sorted(p.stem for p in MCU_DIR.glob("*.yaml"))


def load_mcu(name: str) -> McuTemplate:
    """name 为文件名（不含 .yaml）或 part 型号。"""
    path = MCU_DIR / f"{name}.yaml"
    if not path.exists():
        for candidate in MCU_DIR.glob("*.yaml"):
            doc = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            if str(doc.get("part") or "") == name:
                path = candidate
                break
    if not path.exists():
        raise FileNotFoundError(f"找不到 MCU 模板 {name}，可用：{list_mcus()}")
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return _to_template(doc)


# --- 模块知识库 --------------------------------------------------------

MODULE_DIR = DATA_DIR / "modules"


@dataclass(frozen=True)
class ModuleSpec:
    id: str
    name: str
    bus: str
    pins: tuple[str, ...] = ()
    default_address: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    carrier: dict[str, Any] = field(default_factory=dict)
    chip_level: dict[str, Any] = field(default_factory=dict)
    limits: dict[str, Any] = field(default_factory=dict)
    checks: tuple[str, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def search_query(self) -> str | None:
        """载板模式的检索关键词（料号运行时查，不在知识库硬编码）。"""
        return (self.carrier or {}).get("query")


def _to_module(doc: dict[str, Any]) -> ModuleSpec:
    return ModuleSpec(
        id=str(doc.get("id") or ""),
        name=str(doc.get("name") or ""),
        bus=str(doc.get("bus") or ""),
        pins=tuple(str(p) for p in (doc.get("pins") or [])),
        default_address=(doc.get("default_address") or None),
        evidence=dict(doc.get("evidence") or {}),
        carrier=dict(doc.get("carrier") or {}),
        chip_level=dict(doc.get("chip_level") or {}),
        limits=dict(doc.get("limits") or {}),
        checks=tuple(str(c) for c in (doc.get("checks") or [])),
        raw=doc,
    )


def list_modules() -> list[str]:
    if not MODULE_DIR.exists():
        return []
    return sorted(p.stem for p in MODULE_DIR.glob("*.yaml"))


def load_module(name: str) -> ModuleSpec:
    path = MODULE_DIR / f"{name}.yaml"
    if not path.exists():
        for candidate in MODULE_DIR.glob("*.yaml"):
            doc = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            if str(doc.get("id") or "") == name:
                path = candidate
                break
    if not path.exists():
        raise FileNotFoundError(f"找不到模块 {name}，可用：{list_modules()}")
    return _to_module(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
