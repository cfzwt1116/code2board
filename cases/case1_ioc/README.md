# 案例 1：CubeMX 工程 → 产品板

STM32F103C8T6 + SSD1306 OLED（I2C1，0x3C）+ SHT30（I2C1，0x44）+ USART1 调试口 + LED（PC13）+ 按键（PB12）。

> ⚠️ 当前的 `case1.ioc` 和 `firmware/` 是**手写样例**，只用于开发解析器和意图推断。
> M1 结束前会换成 CubeMX 实际生成并在开发板上跑通的工程。

## 运行

```powershell
pip install -e .[models]
$env:ANTHROPIC_API_KEY = "你的密钥"     # 或其它厂商，见 code2board/agent/vendors.toml
c2b parse-ioc cases/case1_ioc/case1.ioc
c2b intent --ioc cases/case1_ioc/case1.ioc --src cases/case1_ioc/firmware --model anthropic --out cases/case1_ioc/decisions.json
```

## 预期（意图推断）

| 模块 | 类型 | 引脚 | 依据 |
|---|---|---|---|
| OLED | ssd1306_oled_i2c @0x3C | PB6/PB7 | `App/ssd1306.c:4` |
| 温湿度 | sht30_i2c @0x44 | PB6/PB7 | `App/sht30.c:4` |
| 指示灯 | led | PC13 | `LED_Pin` + `HAL_GPIO_TogglePin` |
| 按键 | button | PB12 | `KEY_Pin` + `HAL_GPIO_ReadPin` |
| 调试串口 | usb_uart_debug | PA9/PA10 | `HAL_UART_Transmit(&huart1, ...)` |

规则把关：每个用户引脚都被解释、I2C 地址不冲突、引脚功能与 .ioc 一致；不通过就带着问题清单让模型重试，仍不通过则停止。
