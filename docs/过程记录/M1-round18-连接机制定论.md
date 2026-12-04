# round 18：连接机制定论 —— NetLabel 有效，Wire 无效，符号必须有电气类型

## 决定性对照实验

在 C2040（U1，pinType = BI/IN/OUT，**唯一被证实能建立引脚连接**的器件）上做 v2 实验：

```js
// 选一个 net 为空且 rotation=0 的引脚（实测落到 pin 7 / GPIO5）
await eda.sch_PrimitiveWire.create([315, 290, 295, 290], "W_TEST");
// → wire: true
```

结果：

```
U1 的非空 net: {'8': 'SDA_TEST', '9': 'SDA_TEST', '10': 'SDA_TEST',
                '11': 'SDA_TEST', '22': 'SDA_TEST', '33': 'SDA_TEST'}
pin7: ''
```

**Wire 创建成功、`wire.net = "W_TEST"`，但 pin 7 的 `net` 仍是空。**

而那 6 个 `SDA_TEST` 引脚全部来自 round 2 用 **`createNetLabel`** 打上的标签。

## 三条定论

1. **Wire 的 `net` 参数不建立引脚连接。** `sch_PrimitiveWire.create(line, net)` 只是画一条带显示名的线，
   `pins[].net` 不会变。round 16 的"通过"是误判（命中 wire 自己的 net 字段）。
2. **`createNetLabel(x, y, net)` 是唯一被证实能写 `pins[].net` 的接口**，锚点在引脚外端
   （rotation=0 时 `x - pinLength`）。
3. **NetLabel 生效的前提是符号引脚有电气类型**：C2040（BI/IN/OUT）成功；
   C8734 / C9900100366 / C9900088487（pinType 全 Undefined）全部失败，返回 true 但网表不变。

## 对项目的直接影响

M1 主链路必须满足两条：

- 连接走 **NetLabel**（`schematic.attach_net()` 要改回 NetLabel 实现，Wire 版作废）
- **器件符号必须有电气类型**，选型阶段就要拦掉 `pinType` 全 `Undefined` 的符号

而目前立创库里能搜到的这批 STM32F103C8T6 变体全是 Undefined —— 这是真正的阻塞点。

## 三条出路（按可行性）

| 方案 | 说明 | 代价 |
|---|---|---|
| A. 换符号 | 找有电气类型定义的 STM32F103C8T6 符号（可能是"官方库"版本 vs "商城"版本的区别），或换 STM32F103C6/CBT6 等同族型号试 | 低，先试 |
| B. 自建符号 | 用 `lib_Symbol.create()` 建一个带 pinType 的 48 脚符号 | 中，一次性成本，之后可控 |
| C. 载板模式 | 不把 MCU 芯片化，直接放"STM32 最小系统模块"（有电气类型的现成器件），先打通全链路 | 低，且这本来就是规划里的 M1 形态 |

**建议顺序：A → C → B**。C 是规划里的保底方案，而且能立刻让全链路跑通（模块器件的符号质量通常更好）。

## 代码待办

- `schematic.attach_net()` 回退为 NetLabel 实现（保留 Wire 函数但改名 `draw_decorative_wire` 或删除）
- 新增 `assert_symbol_electrical_types(pins) -> None`，`part_select` 调用
- 选型时把 `pinType` 分布记进 `decisions.json`，便于事后追查
