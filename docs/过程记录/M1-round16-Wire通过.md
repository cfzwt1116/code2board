# round 16：Wire 路线通过 —— 主链路定案

## 实测结果

```js
// 在 C8734(U6, compId 848ec0740d488638) 的 PB6 上
await eda.sch_PrimitiveWire.create([675, 355, 655, 355], "I2C1_SCL");
// → 返回对象，keys: primitiveType / line / net / color / lineWidth / lineType / primitiveId
```

| 指标 | 结果 |
|---|---|
| wire 创建 | ✅ true |
| 网表里 `I2C1_SCL` 出现次数 | **2**（引脚 + 导线） |
| 网表总长度 | 164,808 |

对照：同一个引脚用 `createNetLabel(x-L, y, net)` → 网表里 **0 次**。

## 结论（M1 主链路定案）

**用 `sch_PrimitiveWire.create(line, net)` 建立电气连接，不用 NetLabel。**

原因：导线是几何连接，端点落在引脚上就成立，不依赖符号的引脚电气类型；而 NetLabel 要求锚点被识别为有效连接端点，`pinType=Undefined` 的简化符号上这个条件不成立。

实现规则：

```python
def attach_net(editor, comp_id, pin_number, net):
    pin = find_pin(comp_id, pin_number)          # getAllPinsByPrimitiveId
    L = pin.pinLength or 10
    x1, y1 = pin.x - L, pin.y                    # rotation=0 时引脚朝左
    x2, y2 = pin.x - 3 * L, pin.y                # 拉出一段 2L 的短线，方便后续对齐
    return eda.sch_PrimitiveWire.create([x1, y1, x2, y2], net)
```

- 端点必须精确落在引脚端点上（`x - pinLength`，按 rotation 换算方向）
- 网名由 `net` 参数直接写入，不需要额外 NetLabel
- NetLabel 仍可用作可读性标注，但**不作为连接依据**

## 同步修订

- `code2board/eda/schematic.py`：`attach_net()` 改为走 Wire，新增 `attach_net_by_pin_name()`
- 器件选型规则：`pinType` 全 `Undefined` 的符号不参与网表，选型阶段就要拦（`assert_symbol_electrical_types()`）
- 之前几轮的 NetLabel 实验结论保留在文档里，作为"为什么不用 NetLabel"的依据
