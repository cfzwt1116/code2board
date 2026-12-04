"""面包板照片的观测结构与匹配逻辑（M3）。

设计：视觉模型只负责产出**结构化观测**（看到哪些器件、哪些连线），
匹配与校验在这里用知识库完成 —— 这样模型能力可替换，判断依据可审查。
所有视觉结果都按"待确认"处理，匹配不上的必须显式标注，不许硬猜。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from pydantic import BaseModel, Field

from code2board.kb.loader import ModuleSpec


class ComponentObs(BaseModel):
    """照片里看到的一个器件。"""

    label: str = Field(description="照片上能读到的丝印/标签，例如 OLED、SHT30、K1")
    kind_hint: str = Field(default="", description="视觉模型猜测的类型，例如 显示屏/传感器/继电器")
    pins_text: list[str] = Field(default_factory=list, description="能读到的引脚名，例如 SCL/SDA/VCC/GND")
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    note: str = ""


class WireObs(BaseModel):
    """照片里看到的一根连线。"""

    from_label: str = Field(description="起点标签，例如 OLED.SDA 或 PB7")
    to_label: str = Field(description="终点标签")
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)


class BreadboardObservation(BaseModel):
    image_digest: str = ""
    components: list[ComponentObs] = Field(default_factory=list)
    wires: list[WireObs] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


@dataclass
class ComponentMatch:
    obs: ComponentObs
    spec: ModuleSpec | None = None
    reason: str = ""
    needs_confirmation: bool = False

    @property
    def matched(self) -> bool:
        return self.spec is not None


@dataclass
class WireCheck:
    wire: WireObs
    ok: bool
    reason: str = ""


@dataclass
class BreadboardPlan:
    matches: list[ComponentMatch] = field(default_factory=list)
    wire_checks: list[WireCheck] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def unresolved(self) -> list[ComponentMatch]:
        return [m for m in self.matches if not m.matched]

    @property
    def bad_wires(self) -> list[WireCheck]:
        return [w for w in self.wire_checks if not w.ok]


def _score_component(obs: ComponentObs, spec: ModuleSpec) -> int:
    """按 evidence 关键词给匹配打分（0 表示不匹配）。

    关键词按**长度加权**：长词更 specific。否则 "led"(3) 会命中 "OLED" 里的子串，
    把 OLED 误判成 LED —— 这是实测踩到的坑。
    """
    haystack = f"{obs.label} {obs.kind_hint} {' '.join(obs.pins_text)}".lower()
    score = 0
    for kw in (spec.evidence or {}).get("includes") or []:
        text = str(kw).lower()
        if text and text in haystack:
            score += len(text)
    for gpio_label in (spec.evidence or {}).get("gpio_labels") or []:
        text = str(gpio_label).lower()
        if text and text in haystack:
            score += len(text)
    spec_pins = {p.upper() for p in spec.pins}
    obs_pins = {p.upper() for p in obs.pins_text}
    score += 2 * len(spec_pins & obs_pins)
    return score


def match_components(obs: BreadboardObservation, library: Iterable[ModuleSpec]) -> BreadboardPlan:
    plan = BreadboardPlan(warnings=list(obs.warnings))
    for comp in obs.components:
        best: tuple[int, ModuleSpec | None] = (0, None)
        for spec in library:
            score = _score_component(comp, spec)
            if score > best[0]:
                best = (score, spec)
        if best[0] >= 2 and best[1] is not None:
            plan.matches.append(
                ComponentMatch(obs=comp, spec=best[1], reason=f"关键词得分 {best[0]}")
            )
        else:
            plan.matches.append(
                ComponentMatch(
                    obs=comp,
                    spec=None,
                    reason=f"得分不足（最高 {best[0]}）",
                    needs_confirmation=True,
                )
            )
            plan.warnings.append(f"{comp.label} 无法匹配到知识库模块，需要人工确认")
    return plan


def _known_labels(plan: BreadboardPlan, mcu_pin_names: Iterable[str]) -> set[str]:
    labels = {m.obs.label for m in plan.matches}
    labels |= {str(p) for p in mcu_pin_names}
    return labels


def review(obs: BreadboardObservation, library: Iterable[ModuleSpec], mcu_pins: Iterable[str]) -> BreadboardPlan:
    """匹配器件 + 校验连线端点是否都指向已知器件或 MCU 引脚。"""
    plan = match_components(obs, library)
    known = _known_labels(plan, mcu_pins)
    for wire in obs.wires:
        from_ok = wire.from_label.split(".")[0] in known or wire.from_label in known
        to_ok = wire.to_label.split(".")[0] in known or wire.to_label in known
        if from_ok and to_ok:
            plan.wire_checks.append(WireCheck(wire=wire, ok=True, reason="两端已知"))
        else:
            missing = wire.from_label if not from_ok else wire.to_label
            plan.wire_checks.append(
                WireCheck(wire=wire, ok=False, reason=f"端点 {missing} 不在已知器件/引脚中")
            )
            plan.warnings.append(f"连线 {wire.from_label} → {wire.to_label} 有未知端点")
    return plan


def summarize(plan: BreadboardPlan) -> str:
    matched = sum(1 for m in plan.matches if m.matched)
    total = len(plan.matches)
    wires_ok = sum(1 for w in plan.wire_checks if w.ok)
    return (
        f"器件匹配 {matched}/{total}，连线校验 {wires_ok}/{len(plan.wire_checks)}，"
        f"待确认 {len(plan.unresolved)} 项"
    )
