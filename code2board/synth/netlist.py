"""从模块知识库生成 BOM 草稿与冲突检查（纯函数，不依赖编辑器）。

输入是「intent 阶段推断出的模块清单」（ModuleSpec 列表），输出是：
- BOM 草稿（载板模式：一个模块一行；芯片级模式：拆成具体器件）
- I2C 地址冲突、引脚重复占用等机检结果
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

from code2board.kb.loader import ModuleSpec


@dataclass(frozen=True)
class BomLine:
    module_id: str
    mode: str  # carrier | chip
    role: str
    description: str
    query: str
    qty: int = 1

    def as_dict(self) -> dict:
        return {
            "module": self.module_id,
            "mode": self.mode,
            "role": self.role,
            "desc": self.description,
            "query": self.query,
            "qty": self.qty,
        }


@dataclass
class BomPlan:
    lines: list[BomLine] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "lines": [l.as_dict() for l in self.lines],
            "warnings": self.warnings,
            "errors": self.errors,
        }

    @property
    def ok(self) -> bool:
        return not self.errors


def check_i2c_addresses(modules: Iterable[ModuleSpec]) -> list[str]:
    """同一 I2C 总线上地址不得重复。"""
    seen: dict[str, list[str]] = {}
    for m in modules:
        if m.bus != "i2c":
            continue
        addr = (m.default_address or "").upper()
        if not addr:
            continue
        seen.setdefault(addr, []).append(m.id)
    return [f"I2C 地址冲突 {addr}: {', '.join(ids)}" for addr, ids in seen.items() if len(ids) > 1]


# 总线信号：多个设备可以挂在同一根线上，不算引脚冲突
SHARED_SIGNALS = {"SCL", "SDA", "SCK", "MOSI", "MISO", "CLK", "SWCLK", "SWDIO"}


def is_shared_signal(func: str) -> bool:
    """模块引脚功能名是否为可共享的总线信号。"""
    return str(func or "").upper() in SHARED_SIGNALS


def check_pin_reuse(assignments: Iterable[tuple[str, str]]) -> list[str]:
    """assignments: [(引脚名, 模块id)] —— 允许同一引脚出现多次，用于检测重复占用。

    用 list 而非 dict，因为 dict 会把重复引脚合并掉，看不到冲突。
    """
    used: dict[str, list[str]] = {}
    for pin, owner in assignments:
        used.setdefault(pin, []).append(owner)
    return [f"引脚 {pin} 被重复占用: {', '.join(owners)}" for pin, owners in used.items() if len(owners) > 1]


def check_system_pin_conflict(assignments: Mapping[str, str], system_pins: Iterable[str]) -> list[str]:
    """用户模块不得占用最小系统引脚（SWD / 晶振 / BOOT0 / 电源）。"""
    sysp = {str(p) for p in system_pins}
    return [f"引脚 {pin} 属于最小系统，不能分配给小模块 {owner}"
            for pin, owner in assignments.items() if pin in sysp]


def plan_bom(modules: Sequence[ModuleSpec], *, chip_level: bool = False, check_defaults: bool = True) -> BomPlan:
    plan = BomPlan()
    for m in modules:
        if not chip_level:
            query = m.search_query
            if not query:
                plan.warnings.append(f"{m.id} 没有载板检索关键词，跳过")
                continue
            plan.lines.append(
                BomLine(
                    module_id=m.id,
                    mode="carrier",
                    role="module",
                    description=m.name,
                    query=query,
                    qty=1,
                )
            )
        else:
            parts = (m.chip_level or {}).get("parts") or []
            if not parts:
                plan.warnings.append(f"{m.id} 没有芯片级器件清单，退回载板模式")
                if m.search_query:
                    plan.lines.append(
                        BomLine(m.id, "carrier", "module", m.name, m.search_query, 1)
                    )
                continue
            for part in parts:
                role = str(part.get("role") or "part")
                query = str(part.get("query") or part.get("value") or m.id)
                qty = int(part.get("qty") or 1)
                desc = str(part.get("note") or f"{m.name} / {role}")
                plan.lines.append(BomLine(m.id, "chip", role, desc, query, qty))

    if check_defaults:
        plan.errors.extend(check_i2c_addresses(modules))
    return plan


def summarize(plan: BomPlan) -> str:
    carrier = sum(1 for l in plan.lines if l.mode == "carrier")
    chip = sum(1 for l in plan.lines if l.mode == "chip")
    parts = f"载板 {carrier} 项 / 芯片级 {chip} 项"
    tail = f"，{len(plan.errors)} 个错误" if plan.errors else "，无冲突"
    return f"BOM {len(plan.lines)} 行（{parts}）{tail}"
