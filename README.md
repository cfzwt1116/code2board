# 码到板成 Code2Board

#嘉立创EDA AI生态热身赛

> 把已经跑通的固件原型，变成一块可以直接在嘉立创下单的电路板，**原固件 0 行修改就能跑**。

嵌入式开发几乎都是先在开发板上把固件跑通，再画自己的板。码到板成从这个「已经验证过的原型」出发：

- **输入**：STM32CubeMX `.ioc` 工程、Arduino/STM32duino 代码，或者面包板照片加代码
- **输出**：嘉立创EDA专业版工程（DRC 0）、Gerber、BOM、坐标文件
- **保证**：板上的引脚和固件逐一对应（机器校验 0 差异），固件可以编译通过

## 设计原则

1. 大模型做决策，规则做把关。大模型负责意图推断（从固件判断外设接了什么模块）、器件选型、布局规划、故障修复和认图；每个决策连同依据写进 `decisions.json`。规则层按决策文件确定性地合成网表并验收，同一输入加同一决策文件，每次得到同一份网表。
2. 照片只用来提高识别准确度，不是唯一依据。照片不能用时，降级为「代码加手选模块」，照样能出板。
3. 每一步都有机器可判定的验收：引脚 0 差异、能编译、DRC 0、BOM 有货。
4. 主链路只用嘉立创EDA官方 CLI（`lceda-pro`，客户端版本 ≥ V4.1.70）。

## 文档

- [立项说明与目标验收表](docs/立项说明.md)
- [开发规划](docs/规划.md)
- [M0 技术验证清单](spikes/README.md)

## 当前进度（M0 技术验证，2026-12-04 起）

| 模块 | 状态 |
|---|---|
| CubeMX `.ioc` 解析器 → BoardIR | ✅ 完成，有单元测试 |
| 嘉立创EDA CLI 封装（JSON 外壳解析、session、invoke） | ✅ 完成，doctor 已实测通过（V4.1.126，connected/versionMatch/resultChannel 全 true） |
| S0 摸底（命令帮助、session、API 全貌内省） | ✅ 完成：117 命名空间 920 方法，见 [S0 技术验证结论](docs/S0-技术验证结论.md) |
| S1 按 C 号放器件 / 回读引脚 | 🔄 实跑中（`spikes/s1_run.py`） |
| S2 网络标签 / 网表回读 | ⏳ 待 S1 通过 |
| S3 原理图 → PCB → 自动布线 | ⏳ 官方通道已确认：`pcb_Document.importAutoRouteSesFile` / `getAutoRouteBoardSources` |
| S4 DRC / 导出、S5 网表一致性 | ⏳ API 已确认齐全（`pcb_Drc.check`、`getGerberFile/getBomFile/getPickAndPlaceFile`） |
| 网表合成、模块知识库、PCB、验收、照片识别 | 📅 按计划 M1–M3 |

## 快速开始

```powershell
pip install -e .[dev]
pytest
c2b parse-ioc cases/case1_ioc/case1.ioc     # 查看 .ioc 解析出的引脚占用
c2b doctor                                  # 检查本机嘉立创EDA CLI 是否可用
```

## 测试案例

| 案例 | 输入 | 状态 |
|---|---|---|
| case1_ioc | CubeMX `.ioc`：STM32F103 + I2C OLED + SHT30 + USART1 + LED + 按键 | 输入样例已就绪（手写样例，后面换成 CubeMX 实际生成的工程） |
| case2_arduino | STM32duino 代码：继电器、蜂鸣器、电位器、按键 | 计划中 |
| case3_photo_exception | 面包板照片加代码，包含模糊照片、未知模块、引脚冲突三种异常 | 计划中 |

## 许可证

MIT
