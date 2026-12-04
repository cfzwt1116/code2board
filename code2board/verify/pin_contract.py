"""三向引脚契约比对：固件引脚表 ↔ 原理图 net ↔ PCB pad net。

设计原则（与项目一致）：判定纯函数化，不依赖编辑器；数据从外面喂进来，
这样可以在没有客户端的环境里跑单元测试，也能在真机上把实测结果直接送进来。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

PinMap = Mapping[str, Mapping[str, str]]


@dataclass(frozen=True)
class PinDiff:
    ref: str
    pin: str
    firmware: str
    schematic: str
    pcb: str
    reason: str

    def as_line(self) -> str:
        return (
            f"{self.ref}.{self.pin}: 固件={self.firmware or '-'} "
            f"原理图={self.schematic or '-'} PCB={self.pcb or '-'} ({self.reason})"
        )


def _get(m: PinMap, ref: str, pin: str) -> str:
    return ((m.get(ref) or {}).get(pin) or "").strip()


def compare(
    firmware: PinMap,
    schematic: PinMap,
    pcb: PinMap,
    *,
    ignore_nets: set[str] | None = None,
) -> list[PinDiff]:
    """返回全部不一致项；空列表表示三向完全一致（0 差异）。"""
    skip = {n.upper() for n in (ignore_nets or set())}
    diffs: list[PinDiff] = []

    refs = set(firmware) | set(schematic) | set(pcb)
    for ref in sorted(refs):
        pins = set(firmware.get(ref) or {}) | set(schematic.get(ref) or {}) | set(pcb.get(ref) or {})
        for pin in sorted(pins, key=lambda s: (len(s), s)):
            fw, sch, pd = _get(firmware, ref, pin), _get(schematic, ref, pin), _get(pcb, ref, pin)
            if fw.upper() in skip or sch.upper() in skip or pd.upper() in skip:
                continue
            if fw == sch == pd:
                continue
            if not fw and not sch and not pd:
                continue
            reason = _reason(fw, sch, pd)
            diffs.append(PinDiff(ref, pin, fw, sch, pd, reason))
    return diffs


def _reason(fw: str, sch: str, pd: str) -> str:
    if fw and sch and fw != sch:
        return "固件与原理图不一致"
    if sch and pd and sch != pd:
        return "原理图与 PCB 不一致"
    if fw and not sch:
        return "原理图缺少该引脚的网络"
    if sch and not pd:
        return "PCB 缺少该引脚的焊盘网络"
    if not fw and (sch or pd):
        return "固件未使用但图上有网络"
    return "三向不一致"


def assert_clean(*args, **kwargs) -> None:
    diffs = compare(*args, **kwargs)
    if diffs:
        raise AssertionError("引脚契约存在差异：\n" + "\n".join(d.as_line() for d in diffs))
