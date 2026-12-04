# code2board · 码到板成

把 STM32 固件工程和面包板原型，自动转成可直接打样的立创 EDA 工程，
并用机器校验保证「板上引脚与固件逐一对应（0 差异）」。

> 参赛项目 · 立创杯（报名立项中）
> 目标不是"让 AI 画一块板"，而是**把设计意图变成可审查、可复现、可校验收的工程文件**。

## 当前状态

| 阶段 | 内容 | 状态 |
|---|---|---|
| **M0 技术验证** | 编辑器 API 能力边界（S0–S5 六项） | ✅ 完成，结论见 `docs/S*-实测结论.md` |
| **M1 主链路** | `.ioc` → 器件 → 引脚契约 → PCB → DRC → 三件导出 | ✅ **端到端跑通**（引脚 6/6） |
| **M2 知识库** | 9 个模块 + STM32 最小系统模板 + BOM + 冲突机检 | ✅ 完成 |
| **M3 照片识别** | 面包板观测 → 器件匹配 → 连线校验 | ✅ 本地链路通，待接视觉模型 |
| **M4/M5** | 大模型意图推断、打磨与提交 | ⚠️ 代码就绪，**待模型 key** |

## 五条命令

```bash
# 1) 解析 CubeMX 工程
python -m code2board.cli_main parse-ioc cases\case1_ioc\case1.ioc

# 2) 编辑器侧主链路（需嘉立创EDA 客户端打开着）
python -m code2board.cli_main run cases\case1_ioc\case1.ioc          # 不传 --page 会自动选页
python -m code2board.cli_main run cases\case1_ioc\case1.ioc --page <页uuid>   # 指定页
#    带 --decisions 会把外设模块也自动放到原理图上：
python -m code2board.cli_main run cases\case2_ioc\case2.ioc --page <页uuid> \
  --decisions cases\case2_ioc\decisions.sample.json
#    → 引脚契约、外设放置(含候选清单与电压校验)、PCB 导入、DRC、Gerber/BOM/坐标、runs/<时间戳>/run.json

# 3) 决策转 BOM（纯本地，不需要编辑器）
python -m code2board.cli_main plan cases\case1_ioc\decisions.sample.json [--chip-level]

# 4) 面包板观测校验（不调模型）
python -m code2board.cli_main vision cases\case1_ioc\breadboard.sample.json --ioc cases\case1_ioc\case1.ioc
#    建议必带 --ioc：不带就不知道 MCU 引脚，所有连线都会被判"端点未知"（实测 0/7 而非 6/7）
#    退出码：0=全部解析成功；5=存在待确认器件或 BAD 连线（不是崩溃，可用于 CI 判定）

# 5) 环境自检
python -m code2board.cli_main doctor

# 测试
python -m pytest -q    # 83 passed
```

## 三个案例

| 案例 | 类型 | 关键器件 |
|---|---|---|
| `cases/case1_ioc` | I2C 组合 | OLED(SSD1306) + SHT30 + 按键 + LED + USB 串口 |
| `cases/case2_ioc` | 单总线 + 开关类 | DHT11 + 继电器 + 有源蜂鸣器 + LED + USB 串口 |
| `cases/case3_ioc` | 模拟量 | 电位器(ADC1_IN1) + 串口调试 + LED |

三个案例的 `.ioc` 都能解析出正确引脚；case1/case2 附带 `decisions.sample.json` 可直接跑 `plan`。

## 核心设计

### 1. 引脚契约是唯一真相

```
.ioc 引脚名  →  符号 pinNumber  →  PCB padNumber
     PA9           30                pad 30
```

三层都用稳定接口读取，**不依赖网络名（net）**。这条链在 case1 上实测 **6/6 一致**。

之所以这么设计：编辑器 API 的 `sch_Netlist.pins[].net` 更新不稳定（同一条件两次结果可能不同），
而引脚编号是静态属性，永远可读。

### 2. 知识库存意图，不存货号

模块 YAML 里只写检索关键词（`query: "0.96 OLED I2C 模块"`），
运行时用 `lib_Device.search()` 查真实料号，再过符号质量校验。
理由：手写料号极易出错（曾经把 RP2040 的编号当成 STM32 用），而运行时查还能自然处理缺货。

### 3. 视觉只产出观测

照片识别拆成两段：视觉模型只负责"看到什么"（`ComponentObs` / `WireObs`），
匹配与校验由知识库完成。匹配不上的器件必须标"待确认"，**不许硬猜**。

## 能力边界（哪些必须人工）

| 环节 | 自动化 | 说明 |
|---|---|---|
| `.ioc` 解析 | ✅ | 引脚、外设、时钟 |
| 器件放置（MCU + 外设） | ✅ | 按知识库检索词，带候选审查与电压校验 |
| 引脚契约校验 | ✅ | `.ioc → pinNumber → padNumber` |
| 导入 PCB / 自动布局 / DRC | ✅ | `autoLayout` 实测 16 元件 9.3 秒 |
| 三件导出 | ✅ | Gerber / BOM / 坐标 |
| **可制造性检查（DFM）** | ❌ **本版本不可用** | 社区版限制（`NOT_PRIVATE`），见 `docs/DFM不可用.md` |
| **画板框** | ❌ **必须人工** | API 六种形态全失败，见 `docs/板框API最终结论.md` |
| **自动布线** | ⚠️ 待板框 | `autoRouting` 可调，但无板框时 `duration=0` 立即返回 |
| **意图推断** | ⚠️ 待 key | 代码零依赖就绪，缺 `DEEPSEEK_API_KEY` |
| **下单** | ❌ 人工 | 需在立创下单页确认工艺参数 |

板框之所以不做自动化：**板框尺寸是设计输入，不是可推导的产物**。每块板的尺寸由外壳、装配方式决定，
程序无法从固件推断。把它当人工步骤比强行自动化更合理。

## 关键实测结论（别推翻重试）

| 现象 | 真相 |
|---|---|
| `importChanges()` 返回 true | 无参时什么都不导入，必须 `(schematicUuid, True)` |
| `createNetLabel()` 返回 true | 不代表连上引脚 |
| 创建器件挂死 300 秒 | 没有活动文档，先 `openDocument(page)` |
| `pinType` 全 `Undefined` 的符号 | 不参与电气网表，选型阶段就该拦 |
| `createProject` | 云端操作，当前网络下会阻塞数分钟 |

完整清单见 `.dsh-handoff.md`。

## 目录

```
code2board/
  ingest/    .ioc 解析
  eda/       编辑器 API 封装（editor / schematic / pcb / export）
  verify/    引脚契约、几何推网络
  synth/     主链流水线、BOM 生成、决策转 BOM
  kb/        模块与 MCU 知识库（YAML + 加载器 + 选型校验）
  vision/    面包板观测与匹配
  agent/     大模型意图推断（待 key）
cases/       三个案例的 .ioc 与决策样例
docs/        实测结论、规划、验证清单
runs/        每次运行的产物（gitignore）
```

## 许可

内部项目，暂未公开授权。
