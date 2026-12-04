# round 15：符号变体验证与换路线决定

## 两个变体的实测结果

| 编号 | 引脚数 | pinTypes | PB6 | createNetLabel | 进网表 |
|---|---|---|---|---|---|
| C9900100366 | 48 | **Undefined 48** | 存在 | true | **0** |
| C9900088487 | 48 | **Undefined 48** | 存在 | true | **0** |

对照 round 14 的 C8734（同样 Undefined 48、同样 0），以及 C2040（RP2040，pinType = BI/IN/OUT，标签能进网表）：

**结论：立创库里这批 STM32F103C8T6 符号都是"简化符号"（无电气类型），网络标签进不了网表；有正常 pinType 的符号才能进。**

## 换路线：不用 NetLabel，改用 Wire 自带网名

`sch_PrimitiveWire.create(line, net?, color?, lineWidth?, lineType?)`

思路：把导线端点直接落在引脚上，并在 `create` 时带 `net` 参数。这样绕开"标签是否被识别为有效连接端点"这个问题——导线本身是几何连接，不依赖符号的引脚类型。

## 下一轮的三步

1. `create([pb6.x - L, pb6.y, pb6.x - 3L, pb6.y], "I2C1_SCL")`，读网表看计数；
2. 若 Wire 能进网表 → 主链路改用 Wire + net，NetLabel 只作可读性装饰；
3. 若 Wire 也不行 → 说明是符号/工程的连接语义层面问题，需要人工在 GUI 里对照一次（手动连线后读网表）。

## 顺带一条要进知识库的选型规则

**器件选型时必须检查符号的 pinType**：全 `Undefined` 的符号不参与网表，不能用于需要电气连接校验的场景。这条应该写进 `code2board/kb/` 的选型校验里，`part_select.py` 里加一个 `assert_symbol_electrical_types()`。
