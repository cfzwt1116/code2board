"""`c2b plan`：从 decisions.json 生成 BOM 草稿与冲突报告（纯本地，不碰编辑器）。

这条链路的意义：即使编辑器不可用（CLI 掉线、云端创建工程卡住），项目仍能交付
「要买哪些器件、引脚怎么分配、哪里有冲突」这一层结果。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from code2board.agent.decisions import Decisions, ModuleDecision
from code2board.kb.loader import McuTemplate, ModuleSpec, load_module
from code2board.synth.netlist import (
    BomPlan,
    check_system_pin_conflict,
    is_shared_signal,
    plan_bom,
)


@dataclass
class PlanReport:
    modules: list[ModuleSpec] = field(default_factory=list)
    bom: BomPlan = field(default_factory=BomPlan)
    pin_assignments: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unknown_modules: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict:
        return {
            "modules": [m.id for m in self.modules],
            "bom": self.bom.as_dict(),
            "pinAssignments": self.pin_assignments,
            "errors": self.errors,
            "warnings": self.warnings,
            "unknownModules": self.unknown_modules,
        }


def _resolve(decision: ModuleDecision, report: PlanReport) -> ModuleSpec | None:
    if decision.module_type == "unknown":
        report.unknown_modules.append(decision.id)
        report.warnings.append(f"{decision.id} 类型未知，需要人工确认")
        return None
    try:
        return load_module(decision.module_type)
    except FileNotFoundError:
        report.unknown_modules.append(decision.module_type)
        report.warnings.append(f"{decision.id} 的知识库类型 {decision.module_type} 不存在")
        return None


def plan_from_decisions(
    decisions: Decisions, mcu: McuTemplate, *, chip_level: bool = False
) -> PlanReport:
    report = PlanReport()
    owners: dict[str, list[tuple[str, str | None, str]]] = {}
    addresses: dict[tuple[str, str], list[str]] = {}

    for d in decisions.intent:
        spec = _resolve(d, report)
        if spec is not None:
            report.modules.append(spec)
        addr = d.address or (spec.default_address if spec else None)
        if addr is not None:
            try:
                value = int(str(addr), 16)
                if not 8 <= value <= 0x77:
                    raise ValueError
                addresses.setdefault((d.bus or "I2C", f"0x{value:02X}"), []).append(d.id)
            except ValueError:
                report.errors.append(f"{d.id} 的 I2C 地址无效 {addr}")
        for func_pin, mcu_pin in (d.pins or {}).items():
            owners.setdefault(mcu_pin, []).append((d.id, d.bus, func_pin))
            report.pin_assignments.append(
                {"module": d.id, "func": func_pin, "mcuPin": mcu_pin}
            )

    report.bom = plan_bom(report.modules, chip_level=chip_level, check_defaults=False)

    # 引脚级检查：I2C/SPI 的时钟与数据线可多设备共享，其余（GPIO/ADC/UART）独占
    all_pairs = [(a["mcuPin"], a["module"]) for a in report.pin_assignments if a["mcuPin"]]
    for pin, claims in owners.items():
        if len(claims) > 1 and (not is_shared_signal(claims[0][2]) or len({c[1:] for c in claims}) != 1):
            report.errors.append(f"引脚 {pin} 重复占用：{', '.join(c[0] for c in claims)}")
    report.errors.extend(check_system_pin_conflict(dict(all_pairs), mcu.system_pins))

    # I2C 地址：优先用 decisions 里声明的地址（比模板默认值更贴近实际）
    for (bus, addr), ids in sorted(addresses.items()):
        if len(ids) > 1:
            report.errors.append(f"{bus} 地址 {addr} 被多个模块使用: {', '.join(ids)}")

    report.errors.extend(report.bom.errors)
    report.warnings.extend(report.bom.warnings)
    return report
