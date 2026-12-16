# 码到板成 Code2Board

#嘉立创EDA AI生态热身赛

> 把已经跑通的 STM32 固件原型，变成可以在嘉立创下单的电路板，并用机器校验保证**板上引脚与固件逐一对应（0 差异）**，原固件不改一行。

- **输入**：STM32CubeMX `.ioc` + 固件源码（后续：Arduino/STM32duino 代码、面包板照片）
- **输出**：嘉立创EDA专业版工程、DRC 报告、Gerber / BOM / 坐标文件，以及记录每个决策来源的 `decisions.json`
- **原则**：大模型做决策（从固件推断接了什么模块、选型、布局），规则做把关（引脚契约、I2C 地址认领、DRC、决策来源）

## 当前状态（2026-12-16，如实标注）

| 阶段 | 内容 | 状态 |
|---|---|---|
| M0 技术验证 | 编辑器 API 能力边界（S0–S5） | ✅ 完成，见 `docs/S*-实测结论.md` |
| M1 主链路（编辑器侧） | `.ioc` → 放置器件 → 引脚契约 → 导入 PCB → 板框 → DRC → 导出 | ✅ 实机跑通，引脚契约 6/6、6/6、5/5 |
| M1 意图推断（大模型） | 固件源码 → 模块清单 → 规则校验 → `decisions.json` | ✅ 本地 Ollama `qwen2.5:7b` 跑通三案例（`runs/inference/1..3.json`） |
| **参考设计流水线 rev2** | 参考设计 → 新工程 → 原理图 → PCB → 布线 → 铺铜 → DRC → 导出 → 独立核验 | ✅ 三案例均已验证：DRC 0 / 铜层与制造文件核验通过 |
| 自动布线 | 板框（API 自动画）+ `autoRouting` | ✅ rev2 全部网络布通，DRC 0 |
| M2 知识库 | 10 个模块 + STM32F103 最小系统模板 + BOM + 冲突检查 | ✅ 可用 |
| M3 照片识别 | 观测 JSON → 器件匹配 → 连线校验 | ⚠️ 只有规则部分；输入是手写观测样例，**尚未接视觉模型** |
| 案例 | 三案例均为 `.ioc` + 固件源码 | ✅ 固件经 arm-none-eabi-gcc 交叉编译通过（`cases/build.py`） |

> 逐条验收结果（对照立项说明 12 条目标）见 [`docs/验收结果.md`](docs/验收结果.md)。

> 关于样例：`cases/*/decisions.sample.json` 和 `breadboard.sample.json` 都是**手写样例**，用于开发和测试，不是模型输出。
> `c2b run` 默认拒绝非真实模型产出的决策文件；调试时需显式加 `--allow-sample`，运行记录会标注来源。

## 命令

```powershell
pip install -e .[dev,models]

# 1) 解析 CubeMX 工程
python -m code2board.cli_main parse-ioc cases\case1_ioc\case1.ioc

# 2) 大模型意图推断（需要密钥，厂商见 code2board/agent/vendors.toml）
$env:DEEPSEEK_API_KEY = "<你的密钥>"; $env:C2B_MODEL_DEEPSEEK = "<模型名>"
python -m code2board.cli_main intent --ioc cases\case1_ioc\case1.ioc --src cases\case1_ioc\firmware --model deepseek --out runs\case1.decisions.json

# 3) 编辑器侧主链路（需嘉立创EDA专业版客户端打开着）
python -m code2board.cli_main run cases\case1_ioc\case1.ioc --decisions runs\case1.decisions.json
#    → 引脚契约、外设放置、PCB 导入、板框（没有就自动画）、DRC、Gerber/BOM/坐标、runs/<时间戳>/run.json

# 3.5) 参考设计流水线 rev2（F103 参考设计 → 新工程 → 布线 / 铺铜 → DRC → 独立核验 → 导出）
python -m code2board.cli_main board 1 --root runs\rev2-1          # CLI 入口
python -m code2board.cli_main board 1 --root runs\rev2-1 --verify # 只重开已建工程做核验与导出
python -X utf8 scripts\rev_build.py 1 --root runs\rev2-1          # 等价的脚本入口
#    → runs/rev2-N/{C2B 工程, board.json, exports/, verify.json, pcb.png, schematic.png, assembly.png}

# 4) 决策转 BOM 与冲突报告（纯本地）
python -m code2board.cli_main plan cases\case1_ioc\decisions.sample.json [--chip-level]

# 5) 面包板观测校验（纯本地，不调模型）
python -m code2board.cli_main vision cases\case1_ioc\breadboard.sample.json --ioc cases\case1_ioc\case1.ioc
#    退出码：0=全部解析成功；5=存在待确认器件或错误连线

# 6) 环境自检
python -m code2board.cli_main doctor

# 测试（不需要编辑器和密钥）
python -m pytest -q
```

## 三个案例

| 案例 | 类型 | 关键器件 | 现状 |
|---|---|---|---|
| `cases/case1_ioc` | I2C 组合 | OLED(SSD1306 0x3C) + SHT30(0x44) + 按键 + LED + USB 串口 | `.ioc` + HAL 固件源码（手写样例；rev2-1：25 器件 / 15 网络） |
| `cases/case2_ioc` | 单总线 + 开关类 | DHT11 + 继电器 + 有源蜂鸣器 + LED + USB 串口 | `.ioc` + 固件源码（手写样例；rev2-2：25 器件 / 15 网络） |
| `cases/case3_ioc` | 模拟量 | 电位器(ADC1_IN1) + 串口调试 + LED | `.ioc` + 固件源码（手写样例；rev2-3：21 器件 / 14 网络） |

三案例固件均可经 `python cases/build.py` 用 arm-none-eabi-gcc 交叉编译（`runs/firmware/caseN/firmware.elf`）。

## 成果预览（rev2-1 · case1）

![rev2-1 原理图](docs/images/rev2-1-schematic.png)

![rev2-1 PCB 布线](docs/images/rev2-1-pcb.png)

![rev2-1 3D 预览](docs/images/rev2-1-assembly.png)

> 25 器件 / 15 网络 / DRC 0；铜层 15 网络全连通；BOM 25 / 坐标 25 / 飞针 106 / 安装孔 4 / 过孔 8。
> 三案例（rev2-1 / rev2-2 / rev2-3）的完整产物与核验记录在 `runs/rev2-N/verify.json`。

## 核心设计

### 1. 引脚契约

```
.ioc 引脚名  →  符号 pinNumber  →  PCB padNumber
     PA9           30                pad 30
```

三层都是静态属性，不依赖编辑器里更新不稳定的网络名。

### 2. 大模型决策必须过规则

意图推断的每个结论都带「文件:行号」证据，规则层检查：模块类型在知识库内、引脚在 `.ioc` 里且功能匹配、每个用户引脚都被解释、**固件里出现的每个 I2C 地址都有模块认领**、同一总线地址不冲突。不通过就带着问题清单让模型重试，仍不通过则停止；没配模型时直接停止，不走默认值。

### 3. 知识库存意图，不存料号

模块 YAML 只写检索关键词，运行时用 `lib_Device.search()` 查真实料号，再过名称与电压校验。

## 能力边界

| 环节 | 自动化 | 说明 |
|---|---|---|
| `.ioc` 解析、器件放置、引脚契约 | ✅ | |
| 导入 PCB / 自动布局 / DRC / 三件导出 | ✅ | `autoLayout` 实测 16 元件 9.3 秒 |
| 画板框 | ✅ | `pcb_PrimitivePolyline.create("", 11, polygon, 10, false)`，见 `docs/板框API最终结论.md` |
| 自动布线 | ✅ | rev2 按网表设焊盘网络并布通；DRC 0，独立铜层核验通过 |
| 独立核验 | ✅ | `verify/copper.py`（shapely 连通性）、`verify/manufacture.py`（BOM/坐标/Gerber/飞针/钻孔） |
| 可制造性检查（DFM） | ❌ | 当前客户端版本限制（`NOT_PRIVATE`），见 `docs/DFM不可用.md` |
| 下单 | 人工 | 需在嘉立创下单页确认工艺参数 |

## 关键实测结论

| 现象 | 真相 |
|---|---|
| `importChanges()` 返回 true | 无参时什么都不导入，必须 `(schematicUuid, true)`，且要循环到器件数稳定 |
| `createNetLabel()` 返回 true | 不代表连上引脚 |
| 创建器件挂死 | 没有活动文档，先 `openDocument(page)` |
| `createProject` 后操作落到旧工程 | 必须紧跟 `openProject` |
| `Polyline.create` 报 `getSource is not a function` | 少传了第一个参数 net，参数整体错位 |

完整记录见 `docs/证据清单.md` 与 `docs/过程记录/`。

## 目录

```
code2board/
  ingest/    .ioc 解析、固件线索提取
  agent/     模型适配（Claude + OpenAI 兼容 9 家）、决策文件、意图推断
  eda/       编辑器 API 封装（editor / schematic / pcb / export）
  verify/    引脚契约、几何推网络
  synth/     主链流水线、BOM 生成、决策转 BOM
  kb/        模块与 MCU 知识库
  vision/    面包板观测与匹配
cases/       三个案例
docs/        立项说明、规划、实测结论
spikes/      技术验证脚本
```

## 许可

MIT，见 [LICENSE](LICENSE)。
