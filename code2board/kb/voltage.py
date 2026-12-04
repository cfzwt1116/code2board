"""从器件名/规格文本里提取工作电压，并与知识库的 limits.supply 比对。

实测动机（round 58）：`有源蜂鸣器` 检索首位是 `有源蜂鸣器直径9*5.5mm3V`，
能放上去但电压是 3V，而知识库要求 4.5–5.5V。放置成功不等于器件合适。

原则：**判不了就说判不了**（返回 None），不猜。
"""

from __future__ import annotations

import re
from typing import Iterable

_PATTERNS: list[tuple[re.Pattern[str], float, float]] = [
    # 3.3V / 5.0V
    (re.compile(r"(\d+)\.(\d+)\s*[Vv]\b"), 1.0, 1.0),
    # 05VDC / 12VDC / 24VDC（两位数字 + VDC，前缀 0 表示 5V）
    (re.compile(r"(?<!\d)(\d{2})\s*VDC\b", re.IGNORECASE), 1.0, 1.0),
    # 3V / 5V / 12V（整数伏）
    (re.compile(r"(?<![\d.])(\d{1,2})\s*[Vv]\b"), 1.0, 1.0),
    # 3.3V3 / 3V3 写法
    (re.compile(r"(?<!\d)(\d)[Vv](\d)\b"), 1.0, 1.0),
]


def extract_voltage(text: str) -> float | None:
    """从文本里提取第一个看起来像工作电压的值；判不了返回 None。"""
    if not text:
        return None

    m = _PATTERNS[0][0].search(text)
    if m:
        return float(f"{m.group(1)}.{m.group(2)}")

    m = _PATTERNS[1][0].search(text)
    if m:
        return float(int(m.group(1)))  # "05VDC" -> 5

    m = _PATTERNS[3][0].search(text)
    if m:
        return float(f"{m.group(1)}.{m.group(2)}")

    m = _PATTERNS[2][0].search(text)
    if m:
        return float(int(m.group(1)))

    return None


def voltage_ok(voltage: float, supply: Iterable[float] | None, tol: float = 0.15) -> bool:
    """电压是否落在 supply 区间（含 15% 容差，覆盖 5V 器件 4.5–5.5 这类标法）。"""
    if supply is None:
        return True
    bounds = list(supply)
    if len(bounds) != 2:
        return True
    lo, hi = float(bounds[0]), float(bounds[1])
    span = max(hi - lo, 0.0)
    slack = span * tol if span else tol
    return (lo - slack) <= voltage <= (hi + slack)


def check_device_voltage(name: str, supply: Iterable[float] | None) -> str | None:
    """返回警告文本（None 表示没问题或无法判定）。"""
    v = extract_voltage(name or "")
    if v is None:
        return None
    if voltage_ok(v, supply):
        return None
    bounds = list(supply) if supply else []
    return f"器件名显示 {v}V，与知识库要求 {bounds} 不符（可放置但需人工确认供电）"
