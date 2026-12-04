"""BoardIR：固件原型的中间表示。

所有输入入口（.ioc / Arduino 代码 / 照片）都先归一到 BoardIR，
后续的网表合成、引脚契约校验都只认这一份数据。
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class PinKind(str, Enum):
    GPIO_OUTPUT = "gpio_output"
    GPIO_INPUT = "gpio_input"
    GPIO_EXTI = "gpio_exti"
    ANALOG = "analog"
    ALTERNATE = "alternate"  # 外设复用功能，如 I2C1_SCL、USART1_TX
    DEBUG = "debug"  # SWD/JTAG
    OSCILLATOR = "oscillator"  # HSE/LSE 晶振引脚
    OTHER = "other"


class PinAssignment(BaseModel):
    pin: str = Field(description="规范化的端口引脚名，例如 PB6")
    raw_name: str = Field(description="源文件里的原始名字，例如 PC13-TAMPER-RTC")
    signal: str = Field(description="信号名，例如 I2C1_SCL、GPIO_Output")
    kind: PinKind
    peripheral: str | None = Field(default=None, description="所属外设实例，例如 I2C1")
    function: str | None = Field(default=None, description="外设内的功能，例如 SCL")
    mode: str | None = None
    label: str | None = Field(default=None, description="用户在 CubeMX 里起的标签，例如 LED")


class McuSpec(BaseModel):
    part: str = Field(description="具体料号，例如 STM32F103C8Tx")
    name: str | None = Field(default=None, description="CubeMX 的系列名，例如 STM32F103C(8-B)Tx")
    family: str | None = None
    package: str | None = None


class ClockSpec(BaseModel):
    hse_hz: int | None = None
    lse_hz: int | None = None
    sysclk_hz: int | None = None


class BoardIR(BaseModel):
    source: str = Field(description="输入来源，例如 ioc / arduino / photo")
    project_name: str | None = None
    mcu: McuSpec
    clock: ClockSpec = Field(default_factory=ClockSpec)
    peripherals: list[str] = Field(default_factory=list, description="启用的外设 IP，例如 I2C1、USART1")
    pins: list[PinAssignment] = Field(default_factory=list)

    def pin_map(self) -> dict[str, PinAssignment]:
        return {p.pin: p for p in self.pins}

    def by_peripheral(self) -> dict[str, list[PinAssignment]]:
        groups: dict[str, list[PinAssignment]] = {}
        for p in self.pins:
            if p.peripheral:
                groups.setdefault(p.peripheral, []).append(p)
        return groups
