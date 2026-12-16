"""固件源码线索提取（确定性，不调用模型）。

从 C/C++/Arduino 源码里抽出对「判断外设接了什么」有用的线索，交给大模型做意图推断：
- #include 的头文件（驱动名往往直接说明了器件）
- 疑似 I2C 地址的十六进制常量（只取所在行提到 I2C/ADDR 的）
- HAL 外设调用里用到的句柄（&hi2c1 → I2C1）
- CubeMX 生成的引脚宏（LED_Pin / LED_GPIO_Port → PC13）及其读写用法

每条线索都带「文件:行号」，作为决策文件里的证据。
"""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, Field

SOURCE_SUFFIXES = {".c", ".h", ".cpp", ".hpp", ".cc", ".ino"}
# CubeMX 自动生成、对判断器件没有帮助的目录
SKIP_DIRS = {"Drivers", "Middlewares", ".git", "build", "Debug", "Release", ".pio"}

_INCLUDE = re.compile(r'^\s*#\s*include\s*[<"]([^">]+)[">]')
_HEX = re.compile(r"\b0[xX]([0-9A-Fa-f]{2})[uUlL]*\b")
_COMMENTS = re.compile(r'''("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|//[^\n]*|/\*.*?\*/''', re.S)
# 只认明确写了地址的行；不能用 "i2c"，否则 cmd(hi2c, 0xAE) 这类命令字节会被误当成地址
_ADDR_HINT = re.compile(r"\b(\w*(?:addr(?:ess)?|slave)\w*)\b\s*(?:=\s*)?\(*\s*$", re.I)
_HAL_HANDLE = re.compile(r"\bHAL_(I2C|UART|USART|SPI|ADC|TIM)_(\w+)\s*\(\s*&h(i2c|uart|usart|spi|adc|tim)(\d+)")
_PIN_DEFINE = re.compile(r"^\s*#\s*define\s+(\w+)_Pin\s+GPIO_PIN_(\d+)\b")
_PORT_DEFINE = re.compile(r"^\s*#\s*define\s+(\w+)_GPIO_Port\s+GPIO([A-K])\b")
_GPIO_OP = re.compile(r"\bHAL_GPIO_(WritePin|ReadPin|TogglePin)\s*\(\s*(\w+)_GPIO_Port\s*,\s*(\w+)_Pin")


class Clue(BaseModel):
    source: str = Field(description="文件:行号")
    text: str


class I2CAddressClue(Clue):
    value_7bit: str = Field(description="按 7 位地址理解的值，例如 0x3C")
    shifted: bool = Field(description="源码里是否写成左移后的 8 位地址（如 0x3C << 1 或 0x78）")


class FirmwareClues(BaseModel):
    root: str
    files: list[str] = Field(default_factory=list)
    includes: list[Clue] = Field(default_factory=list)
    i2c_addresses: list[I2CAddressClue] = Field(default_factory=list)
    peripheral_calls: dict[str, list[Clue]] = Field(default_factory=dict, description="I2C1 → 调用线索")
    gpio_labels: dict[str, str] = Field(default_factory=dict, description="LED → PC13")
    gpio_usage: dict[str, list[Clue]] = Field(default_factory=dict, description="LED → 读写调用")


def _iter_sources(root: Path):
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in SOURCE_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        yield p


def _address_clue(line: str, where: str) -> list[I2CAddressClue]:
    out = []
    for m in _HEX.finditer(line):
        hint = _ADDR_HINT.search(line[:m.start()])
        if not hint or re.search(r"(?:^|_)(?:reg|register|flash|base|mem|ram|ip)(?:_|$)", hint[1], re.I):
            continue
        value = int(m.group(1), 16)
        tail = line[m.end() :]
        explicit_shift = re.match(r"\s*\)?\s*<<\s*1", tail) is not None
        # 0x78..0x7F 是保留的 7 位地址区。0x78 常用作 0x3C 的写地址。
        shifted = not explicit_shift and value >= 0x78
        addr = value >> 1 if shifted else value
        if 0x08 <= addr <= 0x77:
            out.append(I2CAddressClue(source=where, text=line.strip(), value_7bit=f"0x{addr:02X}",
                                      shifted=explicit_shift or shifted))
    return out


def scan_firmware(root: str | Path) -> FirmwareClues:
    root = Path(root)
    clues = FirmwareClues(root=root.as_posix())
    pin_numbers: dict[str, str] = {}
    ports: dict[str, str] = {}

    for path in _iter_sources(root):
        rel = path.relative_to(root).as_posix()
        clues.files.append(rel)
        text = path.read_text(encoding="utf-8", errors="replace")
        text = _COMMENTS.sub(lambda m: m[1] or (" " + "\n" * m[0].count("\n")), text)
        for no, line in enumerate(text.splitlines(), start=1):
            where = f"{rel}:{no}"
            if m := _INCLUDE.match(line):
                clues.includes.append(Clue(source=where, text=m.group(1)))
            clues.i2c_addresses.extend(_address_clue(line, where))
            for m in _HAL_HANDLE.finditer(line):
                kind = m.group(3).upper()
                kind = "USART" if kind == "UART" else kind  # CubeMX 的 huart1 对应 USART1
                peripheral = f"{kind}{m.group(4)}"
                clues.peripheral_calls.setdefault(peripheral, []).append(Clue(source=where, text=line.strip()))
            if m := _PIN_DEFINE.match(line):
                pin_numbers[m.group(1)] = m.group(2)
            if m := _PORT_DEFINE.match(line):
                ports[m.group(1)] = m.group(2)
            for m in _GPIO_OP.finditer(line):
                if m.group(2) == m.group(3):
                    clues.gpio_usage.setdefault(m.group(2), []).append(
                        Clue(source=where, text=line.strip())
                    )

    for label, number in pin_numbers.items():
        if label in ports:
            clues.gpio_labels[label] = f"P{ports[label]}{number}"
    return clues
