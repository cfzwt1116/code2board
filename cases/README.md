# 三组可交叉编译的 STM32 示例

这些手写 .ioc 文件用于验证配置解析。应用使用 ST 的 HAL 和启动文件，运行目标为 [STM32F103C8](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf)，8 MHz 外部晶振，72 MHz 系统时钟，串口 115200 8N1。尚未做实物测试。

| 案例 | 功能 | 观察点 |
| --- | --- | --- |
| 1 | 温湿度显示 | PB6/PB7 上有 [SSD1306](https://www.sunrom.com/download/SSD1306.pdf) 和 [SHT30](https://sensirion.com/media/documents/213E6A3B/63A5A569/Datasheet_SHT3x_DIS.pdf) 两个地址。PB12 按下时清屏。CRC 失败上报 ERR。 |
| 2 | 温湿度告警 | PA0 开漏读 [DHT11](https://components101.com/sites/default/files/component_datasheet/DFR0067%20DHT11%20Datasheet.pdf)。有效读数达到 30 ℃ 时 PB0、PB1 输出高电平。仅接有驱动的 3.3 V 兼容逻辑模块。 |
| 3 | 旋钮采样 | PA1 采样，USART1 输出按 3300 mV 参考换算的结果，PA2 单独输出 ADC 原始值。 |

在仓库根目录执行 `python cases/build.py`，追加 `--case 2` 可只编译一个案例。需要 Arm GNU Toolchain 和 STM32CubeF1，已验证 GCC 14.3.1、STM32CubeF1 V1.8.7。脚本查找 PATH、Windows 上默认的 STM32CubeIDE 和本机 Cube 仓库，也可设置 `ARM_GCC` 为编译器可执行文件路径、`STM32CUBE_F1` 为包含 Drivers 的包目录。脚本不安装软件，不写开发板。

构建会将 HAL 配置放在 `runs/firmware/caseN`，链接 64 KiB Flash 和 20 KiB SRAM，检查初始栈指针、复位向量与映像大小，输出 ELF、BIN、MAP、build.json。共享的时钟、串口初始化和链接脚本在 `cases/common`。构建记录包含这些文件的哈希。模型只读取所选案例目录下的应用线索和 .ioc 引脚。

本地模型推断需要 Ollama 正在运行，且 `ollama list` 有 `qwen2.5:7b`。可用 `C2B_MODEL_OLLAMA` 选择其他已安装的文本模型。推断不自动拉取模型。仓库里的 `decisions.sample.json` 仅用于阅读和测试。
