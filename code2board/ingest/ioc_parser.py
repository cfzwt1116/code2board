"""STM32CubeMX .ioc 解析器。

.ioc 是 Java properties 格式（key=value，反斜杠转义，行尾反斜杠续行）。
这里只做确定性解析，不依赖任何大模型：MCU 型号、启用的外设、
每个引脚的信号/模式/标签、时钟。
"""

from __future__ import annotations

import re
from pathlib import Path

from code2board.ir import BoardIR, ClockSpec, McuSpec, PinAssignment, PinKind

# 端口引脚名：PA0..PK15，后面可能跟 CubeMX 的别名后缀，如 PC13-TAMPER-RTC、PD0-OSC_IN
_PORT_PIN = re.compile(r"^(P[A-K]\d{1,2})(?:[-_ ].*)?$")
# 外部中断信号：GPXTI13 或 GPIO_EXTI13
_EXTI = re.compile(r"^(?:GPXTI|GPIO_EXTI)(\d+)$")

# 不算作“用户外设”的系统 IP
_SYSTEM_IPS = {"NVIC"}


def _unescape(value: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append({"n": "\n", "t": "\t", "r": "\r"}.get(nxt, nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def read_properties(text: str) -> dict[str, str]:
    """把 .ioc 文本解析成 dict。支持注释、续行和反斜杠转义。"""
    props: dict[str, str] = {}
    logical: list[str] = []
    buf = ""
    for raw in text.splitlines():
        line = raw.strip() if not buf else raw.lstrip()
        if not buf and (not line or line.startswith(("#", "!"))):
            continue
        # 行尾奇数个反斜杠表示续行
        trailing = len(line) - len(line.rstrip("\\"))
        if trailing % 2 == 1:
            buf += line[:-1]
            continue
        logical.append(buf + line)
        buf = ""
    if buf:
        logical.append(buf)

    for line in logical:
        # 找第一个未转义的 = 或 :
        idx = -1
        i = 0
        while i < len(line):
            if line[i] == "\\":
                i += 2
                continue
            if line[i] in "=:":
                idx = i
                break
            i += 1
        if idx < 0:
            continue
        key = _unescape(line[:idx].strip())
        props[key] = _unescape(line[idx + 1 :].strip())
    return props


def _int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def _classify(signal: str) -> tuple[PinKind, str | None, str | None]:
    """根据信号名判断引脚类型、外设实例和功能。"""
    if signal == "GPIO_Output":
        return PinKind.GPIO_OUTPUT, None, None
    if signal == "GPIO_Input":
        return PinKind.GPIO_INPUT, None, None
    if signal == "GPIO_Analog":
        return PinKind.ANALOG, None, None
    m = _EXTI.match(signal)
    if m:
        return PinKind.GPIO_EXTI, f"EXTI{m.group(1)}", None
    if signal.startswith("SYS_") and ("SW" in signal or "JT" in signal):
        return PinKind.DEBUG, "SYS", signal[len("SYS_") :]
    if signal.startswith("RCC_OSC"):
        return PinKind.OSCILLATOR, "RCC", signal[len("RCC_") :]

    sig = signal[2:] if signal.startswith("S_") else signal  # 定时器通道常写成 S_TIM3_CH1
    if "_" in sig:
        peripheral, function = sig.split("_", 1)
        if re.match(r"^ADC\d*$", peripheral):
            return PinKind.ANALOG, peripheral, function
        return PinKind.ALTERNATE, peripheral, function
    return PinKind.OTHER, None, None


def parse_ioc_text(text: str) -> BoardIR:
    props = read_properties(text)

    part = props.get("Mcu.UserName") or props.get("Mcu.CPN") or props.get("Mcu.Name")
    if not part:
        raise ValueError("不是有效的 .ioc：缺少 Mcu.UserName / Mcu.Name")
    mcu = McuSpec(
        part=part,
        name=props.get("Mcu.Name"),
        family=props.get("Mcu.Family"),
        package=props.get("Mcu.Package"),
    )

    ip_keys = sorted(
        (k for k in props if re.fullmatch(r"Mcu\.IP\d+", k)),
        key=lambda k: int(k[len("Mcu.IP") :]),
    )
    peripherals = [props[k] for k in ip_keys if props[k] not in _SYSTEM_IPS]

    # 按原始引脚名聚合属性：PB6.Signal / PB6.Mode / PB6.GPIO_Label ...
    per_pin: dict[str, dict[str, str]] = {}
    for key, value in props.items():
        if "." not in key:
            continue
        raw_name, attr = key.split(".", 1)
        if _PORT_PIN.match(raw_name):
            per_pin.setdefault(raw_name, {})[attr] = value

    pins: list[PinAssignment] = []
    for raw_name, attrs in per_pin.items():
        signal = attrs.get("Signal")
        if not signal:
            continue  # 只有锁定/参数而没有分配信号的引脚不算占用
        kind, peripheral, function = _classify(signal)
        pins.append(
            PinAssignment(
                pin=_PORT_PIN.match(raw_name).group(1),  # type: ignore[union-attr]
                raw_name=raw_name,
                signal=signal,
                kind=kind,
                peripheral=peripheral,
                function=function,
                mode=attrs.get("Mode"),
                label=attrs.get("GPIO_Label"),
            )
        )
    pins.sort(key=lambda p: (p.pin[1], int(p.pin[2:])))

    clock = ClockSpec(
        hse_hz=_int_or_none(props.get("RCC.HSE_VALUE")),
        lse_hz=_int_or_none(props.get("RCC.LSE_VALUE")),
        sysclk_hz=_int_or_none(props.get("RCC.SYSCLKFreq_VALUE")),
    )

    return BoardIR(
        source="ioc",
        project_name=props.get("ProjectManager.ProjectName"),
        mcu=mcu,
        clock=clock,
        peripherals=peripherals,
        pins=pins,
    )


def parse_ioc(path: str | Path) -> BoardIR:
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    return parse_ioc_text(text)
