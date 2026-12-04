# API 能力总表（一页看清所有验证过的接口）

> 全部为本机实测结论，不是文档推断。✅ 可用 / ⚠️ 有条件 / ❌ 不可用。
> 详细过程见各专题文档与 `docs/过程记录/`。

## 一、工程与文档

| API | 状态 | 实测要点 |
|---|---|---|
| `dmt_Project.createProject(name)` | ⚠️ | 云端操作，当前网络下阻塞 5 分钟以上；自动化应复用已有工程 |
| `dmt_Project.openProject(uuid)` | ✅ | 新建工程会切走上下文，需重新 open |
| `dmt_Schematic.createSchematic(boardName?)` | ✅ | 返回 schematic uuid |
| `dmt_Schematic.createSchematicPage(schUuid)` | ✅ | 返回 page uuid |
| `dmt_Schematic.getAllSchematicPagesInfo()` | ✅ | 取页列表，用于选活动页 |
| `dmt_EditorControl.openDocument(uuid)` | ✅ | **所有写操作前必须先调用**，否则挂死 300 秒 |
| `dmt_SelectControl.getCurrentDocumentInfo()` | ✅ | 用于确认当前文档（原理图 / PCB） |
| `dmt_Board` / `dmt_Pcb.getAllPcbsInfo()` | ✅ | 取 PCB uuid |

## 二、器件与符号

| API | 状态 | 实测要点 |
|---|---|---|
| `lib_Device.search(q)` | ⚠️ | **模糊匹配，命中饱和 10 条，首位常无关**；用型号作 query 才可靠 |
| `lib_Device.getByLcscIds(ids)` | ✅ | 按 C 号取器件 |
| `sch_PrimitiveComponent.create(dev, x, y)` | ✅ | 需活动文档；返回对象，但**必须用器件数增量验证** |
| `sch_PrimitiveComponent.getAll()` | ✅ | 副作用校验的依据 |
| `sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)` | ✅ | 返回 `pinName` / `pinNumber` / `pinType` |
| `sch_PrimitiveComponent.modify(id, patch)` | ✅ | — |
| `pcb_PrimitiveComponent.getAllPinsByPrimitiveId(id)` | ✅ | 返回 `padNumber` / `net` |

## 三、网络（最容易踩坑的部分）

| API | 状态 | 实测要点 |
|---|---|---|
| `sch_PrimitiveWire.create(line, net?)` | ⚠️ | 能画线，但**线不等于连上引脚** |
| `sch_PrimitiveAttribute.createNetLabel(x, y, net)` | ⚠️ | 返回 true，但引脚 net 未必更新；同页反复写几十次后会持续失败 |
| `sch_Netlist.getNetlist()` | ❌ | `pins[].net` 更新不稳定，且会把网络"扩散"到邻近引脚 |
| `pcb_PrimitivePad.modify(id, {net})` | ✅ | **直接写焊盘网络，绕过原理图标签**（round 65 验证） |
| `pcb_Net.getAllNetsName()` | ✅ | — |

**结论：可靠构造网络的路是「PCB 侧写焊盘 net」，不是原理图标签。**

## 四、PCB 与制造

| API | 状态 | 实测要点 |
|---|---|---|
| `pcb_Document.importChanges()` | ❌ | 无参返回 true 但**什么都不导入**，必须 `(schematicUuid, True)` |
| `pcb_Document.autoLayout()` | ✅ | 16 元件 9.3 秒成功；`totalComponentsCount` 字段语义不可靠 |
| `pcb_Document.autoRouting()` | ⚠️ | 同步版可用，返回 `{success, totalNetsCount, successNetsCount, failedNets}`；无板框时 `duration=0` 立即返回 |
| `pcb_Document.startAutoRouting()` | ❌ | headless 抛"引擎拒绝或画布未就绪"，用同步版 |
| `pcb_Document.getAutoJobStatus()` / `getAutoJobLog()` | ✅ | 无作业时返回 null / 空 logs |
| `pcb_PrimitiveLine.create(net, layer, x1,y1,x2,y2, w)` | ✅ | 铜层可用；**板框层（11）不行** |
| `pcb_Drc.check()` / `getDrcResult()` | ✅ | 返回 `totalCount` 与明细 |
| `pcb_ManufactureData.getGerberFile()` / `getBomFile()` / `getPickAndPlaceFile()` | ✅ | 返回 base64，可落盘 |
| `pcb_ManufactureData.getAutoRouteJsonFile()` | ⚠️ | 无板框时返回 null |
| `pcb_ManufactureData.placePcbOrder()` / `getPcbOrderUrl()` | 未试 | 下单入口 |
| `pcb_Dfm.checkDfm()` / `getDfmRules()` | ❌ | **社区版不可用**（`NOT_PRIVATE`），见 `docs/DFM不可用.md` |

## 五、板框（唯一彻底不通的一项）

| 尝试 | 结果 |
|---|---|
| `pcb_PrimitivePolyline.create(layer, polygon, w)` | `this.polygon.getSource is not a function` |
| `pcb_PrimitiveRegion.create(layer, polygon)` | `Cannot read properties of undefined (reading 'primitiveId')` |
| `pcb_PrimitiveLine.create("", 11, ...)` × 4 边 | 同上 primitiveId 错误 |
| `createPolygon` / `createComplexPolygon` 两种构造 | 都失败（complexPolygon 确实带 `getSource`，实测确认） |
| 参数顺序两种 | 都失败 |

**结论：板框只能 GUI 手工。** layer 11 是 `OTHER` 类型，`Region` 只支持铜层；
官方文档也只给了"铜层 + Fill"的示例，没有板框 API。

## 六、选料与校验（自研，非 API）

| 环节 | 实现 | 实测 |
|---|---|---|
| 引脚契约 | `.ioc 引脚名 → pinNumber → padNumber` | 三案例 6/6、6/6、5/5 |
| 核心词过滤 | 器件名必含 query 首词 | 「继电器 5V」首位是电源模块，被拒绝 |
| 形态优先 | 名字含 模块/开发板/排针/4P/2.54 | 优先选可插面包板的模块 |
| 电压校验 | 从器件名提取电压 vs `limits.supply` | 3V 蜂鸣器被标警告；判不了不报 |
| 候选留痕 | 前 5 候选 + 形态分写进 `run.json` | 可事后复核"为什么选它" |
