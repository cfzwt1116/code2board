"""器件选型校验：符号电气类型检查（实测规则，见 docs/M1-round26/27）。"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Mapping


class SymbolQualityError(RuntimeError):
    """符号质量不满足自动连线/网表要求。"""


def electrical_type_histogram(pins: Iterable[Mapping[str, object]]) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for p in pins:
        counter[str(p.get("pinType") or "Undefined")] += 1
    return dict(counter)


def has_electrical_types(pins: Iterable[Mapping[str, object]]) -> bool:
    """只要存在非 Undefined 的引脚类型，就认为符号带电气定义。"""
    hist = electrical_type_histogram(pins)
    return any(k != "Undefined" for k in hist)


def assert_symbol_electrical_types(pins: Iterable[Mapping[str, object]], *, part: str = "") -> None:
    """pinType 全 Undefined 的符号一律拒绝（实测：这类符号不参与电气网表）。"""
    hist = electrical_type_histogram(pins)
    if not hist:
        raise SymbolQualityError(f"{part or '器件'} 没有引脚，无法校验")
    if set(hist) == {"Undefined"}:
        raise SymbolQualityError(
            f"{part or '器件'} 的引脚类型全部是 Undefined（{hist}）——"
            "这类简化符号不参与电气网表，不能用于自动连线/网络校验。"
            "请换用带电气类型的符号，或自绘符号。"
        )
