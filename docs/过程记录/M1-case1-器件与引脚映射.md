# case1 器件与引脚映射（2026-12-04）

## 两个关键事实

### 1. STM32F103C8T6 的正确立创编号是 **C8734**

之前测试用的 `C2040` **不是** STM32 —— 它是 RP2040（网表 props 里 `LCSC Part Name: SC0914(13)`，
57 个引脚、pinName 是 `GPIO0..GPIO29`）。这是靠 `lib_Device.search("STM32F103C8T6")` 查出来的，不要凭记忆写编号：

```
lib_Device.search("STM32F103C8T6")  → 9 条结果，第一条即：
  name: STM32F103C8T6   supplierPart: C8734   uuid: accfc2f6010745268febab2459577079
```

### 2. 符号引脚名可以直接对上 `.ioc` 的引脚名

C8734 放到原理图后（57 → 实际 48 脚封装，实测取到的 pinName）：

| pinNumber | pinName |
|---|---|
| 1 | VBAT |
| 2 | PC13-TAMPER-RTC |
| 3 | PC14-OSC32_IN |
| 4 | PC15-OSC32_OUT |
| 5 | PD0-OSC_IN |
| 6 | PD1-OSC_OUT |
| 7 | NRST |
| 10 | PA0-WKUP |
| 11 | PA1 |

`.ioc` 里的引脚名（case1）：`PA9 / PA10 / PA13 / PA14 / PB6 / PB7 / PB12 / PC13 / PD0 / PD1`

匹配结果实测：

| .ioc 引脚 | 符号中是否存在 | 说明 |
|---|---|---|
| PA9 | ✅ 精确命中 | |
| PB6 | ✅ 精确命中 | |
| PC13 | ⚠️ 需前缀匹配 | 符号里是 `PC13-TAMPER-RTC` |

**结论：不需要外部引脚映射表**。规则是：

```python
def match_pin(ir_pin: str, symbol_pins: list[dict]) -> dict | None:
    exact = [p for p in symbol_pins if p["pinName"] == ir_pin]
    if exact:
        return exact[0]
    # 处理 PC13-TAMPER-RTC / PA0-WKUP 这类带功能后缀的
    pref = [p for p in symbol_pins if str(p["pinName"]).split("-")[0] == ir_pin]
    return pref[0] if pref else None
```

这条打通之后，「`.ioc` 引脚 → 符号引脚号 → 打网络标签」的链路就不依赖任何手工数据了。

## 实测环境快照

```
工程      c2b-s1-1796405693300  (c28736fdaacb83bdf5ac2b1fd9841c36161914f4406786cd1dbfc227f4dcdebc)
schematic 1929d4a4750556fb
新页      （case1_mcu.py 每次调用新建一页，用于隔离测试）
器件      C8734 → compId 见运行输出
```

## 下一步

1. 用 `match_pin` 把 `.ioc` 的 6 个用户引脚（PA9/PA10/PB6/PB7/PB12/PC13）逐个打标签
   （SWD 的 PA13/PA14 与晶振 PD0/PD1 归最小系统，不打）；
2. 导入 PCB，读回两侧 net，`pin_contract.compare()` 判 0 差异；
3. 这段逻辑进 `code2board/synth/`（网表合成）与 `eda/schematic.py`（`attach_net_by_pin_name`）。

## 全链路实测（round 9）：90% 打通

实测结果：
- 六个引脚全部命中并打标签成功：PA9->30 USART1_TX、PA10->31 USART1_RX、PB6->42 I2C1_SCL、PB7->43 I2C1_SDA、PB12->25 KEY、PC13-TAMPER-RTC->2 LED
- 48 脚符号完整
- 导入 PCB：器件数 1 -> 3

唯一遗留：放置后 designator 为 'U?'（未编号），而 netlist 里是 U1/U2/U3，导致 expected 的 ref 对不上，比对报 11 条差异（其中 5 条是上一轮遗留的 SDA_TEST，6 条是 U? 未配对）。

下一轮修法（任选）：
1. 放置后调用编号 API（查 sch_Document / sch_PrimitiveComponent 的 annotate/modify designator）
2. 比对时按「含期望网络的那个 ref」配对，不依赖 designator
3. 直接用 primitiveId <-> netlist props['Unique ID'] 对齐


## round 10：配对修好，但发现更深的问题

把 expected 的 ref 改成「按含期望网络配对」后，输出 '配对到 ref: U? | 命中网络数: 0'，差异 6 条。

结论：**标签确实打成功了（createNetLabel 返回 true），但原理图网表 sch_Netlist.getNetlist() 里根本没有 USART1_TX 这些网络**——不是配对问题，是网表没算进新页。

最可能原因：新建的原理图页未保存 / 未被纳入网表计算。上一轮 SDA_TEST 是在已存在的旧页上成功的，说明机制本身没问题。

下一轮第一步：打标签后调 sch_Document.save()，再读网表；若仍为空，改为在已保存的页上操作（避免每次新建页）。


## round 11：save 假设被证伪

决定性实验（spikes/save_test.py）在新建页 b2028da08f549843 上：
- createNetLabel 返回 true（tagOk），save 返回 true
- 读网表找 I2C1_SCL：save 前 0 次，save 后仍 0 次

结论：**不是未保存的问题**。新建页上的标签不会进入 sch_Netlist。

对比事实：上一轮 SDA_TEST 成功进网表，是在工程初始页 eb0ced0be71dab96（C2040/RP2040）上做的。

推断：网表只统计既有/主原理图页，createSchematicPage 新建的页可能未注册进 board 的页集合。

下一轮验证：直接在**旧页 eb0ced0be71dab96** 上放 C8734 + 打 PB6->I2C1_SCL，看是否进网表。若进，则固定用既有页，放弃每次新建页的做法。


## round 12：旧页也不进网表——排除页的问题

在既有页 eb0ced0be71dab96 上放 C8734 + 打 PB6->I2C1_SCL：
- tagOk=true, afterTag=0, saved=true, afterSave=0

结论：**与页无关**。新建页和既有页都不进网表。

新的怀疑点：锚点方向。spikes/oldpage_test.py 里这次硬编码了 'x - L'（默认 rotation=0 时引脚朝左）。而 C2040 那次成功，pin 9 的 rotation 确实是 0、x=325、锚点 315 命中。C8734 的 PB6 rotation 未知，若朝向不是左，标签就落在空白处——createNetLabel 仍会返回 true（对象建了），但没连到引脚，自然不进网表。

下一轮第一步：打印 C8734 的 PB6 引脚详情（rotation / x / y / pinLength），四方向都试一遍哪个能进网表，把方向规则坐实。


## round 13：四方向实验——方向也不是原因

C8734 的 PB6: x=785 y=455 rotation=0 pinLength=10（与 C2040 的 rotation 完全一致）。
四个方向各打一个新网络名并读网表：
- N_left  (775,455) created=true  inNetlist=0
- N_right (795,455) created=false inNetlist=0
- N_up    (785,445) created=false inNetlist=0
- N_down  (785,465) created=false inNetlist=0

结论：锚点方向不是原因。left 能创建（与 C2040 当年成功的位置同型），但同样不进网表。

新的最强怀疑点：**引脚自身的连接属性**。引脚对象里带 noConnected 与 pinType 字段，若 PB6 的 noConnected=true（或被标成电源/非连接类型），标签连上也进不了网表。

下一轮第一步：打印 C8734 PB6 与 C2040 对应引脚的 noConnected / pinType / pinShape 做对照。


## round 14：找到唯一显著差异——C8734 的 pinType 全是 Undefined

同页对照（spikes/pin_props.py）：
- C2040（U1, 57 脚）: pinType = BI 51 / OUT 2 / IN 2 / Undefined 2，noConnected 全 false
- C8734（U6, 48 脚）: pinType = **Undefined 48**（全部未定义），noConnected 全 false

两个器件 noConnected 都是 false，所以不是「引脚被标为不连接」。**唯一显著差异是引脚电气类型全部未定义**。

推断：符号引脚类型 Undefined 时，网络标签可能不被识别为有效连接端点——这能解释「createNetLabel 返回 true、锚点位置与成功案例同型，但网表为空」。

下一轮第一步：换 C8734 的其它变体符号验证（search 结果里还有 C9900100366 / C9900088487 / C9900101806），或直接用 lib_Symbol 放符号而不是 device。若换符号后网表能进，则坐实是符号质量问题，需在器件选型环节过滤 pinType 全 Undefined 的符号。

