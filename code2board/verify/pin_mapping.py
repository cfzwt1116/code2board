"""引脚映射契约：.ioc 引脚名 ↔ 符号 pinNumber ↔ PCB padNumber。

项目要求「板上的引脚和固件逐一对应（机器校验 0 差异）」——本质是**引脚映射**，
不需要知道网络名。实测（round 29）确认：符号 pinNumber 与 PCB padNumber 完全一致，
.ioc 的 PA9/PA10/PB6/PB7/PB12/PC13 分别映射到 30/31/42/43/25/2，全部在 PCB 焊盘上命中。

这条链完全绕开了不可靠的 sch_Netlist / NetLabel / Wire 通道。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence


@dataclass(frozen=True)
class PinMapEntry:
    ir_pin: str
    net: str
    symbol_pin: str | None
    in_pcb: bool

    @property
    def ok(self) -> bool:
        return bool(self.symbol_pin) and self.in_pcb


def match_symbol_pin(ir_pin: str, symbol_pins: Iterable[str]) -> str | None:
    """精确匹配优先，其次按 '-' 前缀匹配（处理 PC13-TAMPER-RTC / PA0-WKUP 这类）。"""
    names = list(symbol_pins)
    if ir_pin in names:
        return ir_pin
    for name in names:
        if str(name).split("-")[0] == ir_pin:
            return name
    return None


def build_mapping(
    firmware_pins: Sequence[tuple[str, str]],
    symbol_pins: Mapping[str, str],
    pcb_pads: Iterable[str],
) -> list[PinMapEntry]:
    """firmware_pins: [(引脚名, 用途名)]；symbol_pins: {pinName: pinNumber}；pcb_pads: padNumber 集合。"""
    pads = {str(p) for p in pcb_pads}
    out: list[PinMapEntry] = []
    for ir_pin, net in firmware_pins:
        symbol_name = match_symbol_pin(ir_pin, symbol_pins.keys())
        number = str(symbol_pins[symbol_name]) if symbol_name else None
        out.append(
            PinMapEntry(
                ir_pin=ir_pin,
                net=net,
                symbol_pin=number,
                in_pcb=bool(number) and number in pads,
            )
        )
    return out


def assert_complete(entries: Sequence[PinMapEntry]) -> None:
    bad = [e for e in entries if not e.ok]
    if bad:
        lines = [
            f"{e.ir_pin}({e.net}): 符号={e.symbol_pin or '-'} PCB={'有' if e.in_pcb else '无'}"
            for e in bad
        ]
        raise AssertionError("引脚映射不完整：\n" + "\n".join(lines))


def summary(entries: Sequence[PinMapEntry]) -> str:
    ok = sum(1 for e in entries if e.ok)
    return f"引脚映射一致 {ok}/{len(entries)}"
