"""模块目录：意图推断时告诉大模型「能选哪些模块类型」，规则层据此校验。

pins 一律写 MCU 侧需要的功能名：
- i2c：SCL、SDA（必须落在同一个 I2Cx 外设上）
- uart：TX、RX（MCU 的 TX/RX）
- gpio_out / gpio_in / gpio_io（双向，如单总线）：GPIO
- analog：ADC

M2 会在这里补上芯片级参考电路和立创料号（料号由选型步骤通过 EDA 器件库实查，不手填）。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModuleType:
    key: str
    title: str
    interface: str  # i2c | uart | gpio_out | gpio_in | analog | any
    pins: tuple[str, ...]
    i2c_addresses: tuple[str, ...] = ()
    hints: str = ""


CATALOG: dict[str, ModuleType] = {
    m.key: m
    for m in (
        ModuleType("ssd1306_oled_i2c", "SSD1306 OLED 显示屏（0.96/1.3 寸，I2C）", "i2c", ("SCL", "SDA"),
                   ("0x3C", "0x3D"), "驱动名含 ssd1306/oled；地址 0x3C 或 8 位写法 0x78"),
        ModuleType("sht30_i2c", "SHT30/SHT31 温湿度传感器（I2C）", "i2c", ("SCL", "SDA"),
                   ("0x44", "0x45"), "驱动名含 sht3x/sht30；测量命令 0x2C06"),
        ModuleType("dht11", "DHT11/DHT22 单总线温湿度传感器", "gpio_io", ("GPIO",), (),
                   "驱动名含 dht；单根数据线，需要上拉"),
        ModuleType("led", "指示灯 LED（含限流电阻）", "gpio_out", ("GPIO",), (), "引脚标签含 LED；Toggle/Write"),
        ModuleType("button", "按键（含上拉/消抖）", "gpio_in", ("GPIO",), (), "引脚标签含 KEY/BTN；ReadPin 或 EXTI"),
        ModuleType("relay", "继电器（三极管驱动 + 续流二极管）", "gpio_out", ("GPIO",), (), "标签含 RELAY"),
        ModuleType("buzzer_active", "有源蜂鸣器（三极管驱动）", "gpio_out", ("GPIO",), (), "标签含 BEEP/BUZZER"),
        ModuleType("potentiometer", "电位器（ADC 输入）", "analog", ("ADC",), (), "ADC 通道"),
        ModuleType("usb_uart_debug", "USB 转串口调试口（CH340 + Type-C）", "uart", ("TX", "RX"), (),
                   "printf/HAL_UART_Transmit 输出日志"),
        ModuleType("uart_tx_debug", "单向串口日志输出", "uart", ("TX",), (), "只有 TX，标签 TX_DEBUG 或日志输出"),
        ModuleType("unknown", "无法确定的模块（必须由用户确认）", "any", (), (), "证据不足时使用，不要硬猜"),
    )
}


def catalog_for_prompt() -> str:
    lines = []
    for m in CATALOG.values():
        addr = f"；I2C 地址 {'/'.join(m.i2c_addresses)}" if m.i2c_addresses else ""
        pins = "、".join(m.pins) if m.pins else "按实际引脚填写"
        lines.append(f"- {m.key}：{m.title}；接口 {m.interface}；pins 键 {pins}{addr}；线索：{m.hints}")
    return "\n".join(lines)
