# round 19：方案 A 失败 + Wire+NetLabel 组合也失败

## 1. 方案 A（换符号）失败 —— 整批 STM32 符号都是 Undefined

| 关键词 | 立创编号 | 引脚数 | pinTypes | 结论 |
|---|---|---|---|---|
| STM32F103CBT6 | C8304 | 48 | Undefined 48 | 简化符号 |
| STM32F103C8T6-Card | C9900077949 | 40 | Undefined 40 | 简化符号 |
| STM32F103C6T6 | C9900147998 | 48 | Undefined 48 | 简化符号 |

连同 round 14/15 测过的 C8734、C9900100366、C9900088487，**立创库里这批 STM32 系列全部是 pinType=Undefined**。
换型号这条路走不通。

## 2. 官方语义验证：Wire + NetLabel 组合 —— 也失败

`api-types.d.ts` 里 NetLabel 的注释是「锚点落在导线上即把名字赋予该 WIRE 组」，所以试了官方语义：

```js
const w = await eda.sch_PrimitiveWire.create([675, 355, 635, 355], "");  // wire: true
const lbl = await eda.sch_PrimitiveAttribute.createNetLabel(655, 355, "I2C1_SCL");  // → false
```

导线创建成功，但**标签在导线中点创建失败（返回 false）**，引脚 net 仍为空。

## 3. 现在唯一被证实成立的组合

| 组合 | 器件 | 结果 |
|---|---|---|
| NetLabel 直接在引脚端点 | **C2040（RP2040, pinType=BI）** | ✅ 成功（6 个引脚有 SDA_TEST） |
| NetLabel 直接在引脚端点 | C8734 等（pinType=Undefined） | ❌ 返回 true 但不生效 |
| Wire（带 net 参数） | C2040 / C8734 | ❌ 只写 wire.net，引脚不变 |
| Wire + NetLabel | C8734 | ❌ 标签创建返回 false |

**唯一成功案例仍是 C2040 + NetLabel。** 而 C2040 是"非简化符号"（有电气类型、57 脚）。

## 4. 下一步必须优先做的事：人工对照实验

自动化已经穷尽了 API 侧的排列组合（4 种组合 × 6 个器件）。现在最需要的是一个**人工基准**：

请在编辑器里手动操作一次（约 1 分钟）：

1. 打开工程 `c2b-s1-1796405693300` 的任意页
2. 手动放一个 **C8734（STM32F103C8T6）**
3. 用工具栏的「导线」从它的 PB6 引脚画出一段线
4. 用「网络标签」给这根线命名 `MANUAL_TEST`
5. 保存

做完告诉我，我立刻读网表看该引脚的 net。

- **net 变成 MANUAL_TEST** → 说明是 API 的坐标/顺序问题，我按你操作产生的对象几何反推正确参数；
- **net 仍是空** → 说明是这个库的符号本身不参与电气网表，那 M1 必须改走"载板模式 + 手绘符号"，需要在计划里正式调整。

同时我也可以反向做一件事：**读你手动操作后页面上的对象**（wire 的坐标、label 的坐标、它们的相对关系），这比猜坐标精确得多。

## 5. 代码现状

- `schematic.attach_net()` 目前是 Wire 版（无效），下轮根据结论回退或改组合
- `pytest` 40 passed
- 仓库 26 条提交，均在各 round 文档里留了判断链
