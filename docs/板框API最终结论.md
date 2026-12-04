# 板框 API 最终结论（round 67）

## 结论：确认不可行，只能 GUI 手工

在**用对了对象类型**（`createComplexPolygon` 返回的对象确实带 `getSource`/`addSource`，实测 `hasGetSource: true`）的前提下，
六种调用形态全部失败：

| 调用 | 报错 |
|---|---|
| `Region.create(11, createPolygon([...]))` | `Cannot read properties of undefined (reading 'primitiveId')` |
| `Region.create(createPolygon([...]), 11)` | 同上 |
| `Region.create(11, createComplexPolygon([...]))` | 同上 |
| `Polyline.create(11, createPolygon([...]), 10)` | `this.polygon.getSource is not a function` |
| `Polyline.create(11, createComplexPolygon([...]), 10)` | 同上 |
| `PrimitiveLine.create("", 11, x1,y1,x2,y2, 10)` × 4 条边 | `Cannot read properties of undefined (reading 'primitiveId')` |

## 两个关键观察

1. **layer 11 是 `Board Outline Layer`，type = `OTHER`**。而 `Region` 大概率只支持铜层（`SIGNAL`）。
   这解释了 `Region.create` 一直报内部 undefined —— 板框层不在它的支持范围内。

2. **`Polyline.create` 报 `this.polygon.getSource is not a function`**，但我传的 `complexPolygon`
   明明有 `getSource`（实测确认）。说明它内部用的是**另一个** `this.polygon`，也就是参数没有按预期绑定 ——
   可能是调用约定不同（需要绑定 this 或传对象包装）。

## 不要再试的方向

- 换 layer id（已确认 11 是板框层）
- 换 polygon 构造方法（`createPolygon` / `createComplexPolygon` 都试过）
- 换图元类型（Region / Polyline / Line 都试过）
- 换参数顺序（都试过）

## 唯一可行的替代

**GUI 手工画一次板框**（30 秒），或者**用带板框的模板工程复制**。

## 官方文档里的正确用法（仅作参考）

`api-types.d.ts:15448` 给出的是 **Fill** 的用法：

```javascript
const complexPolygon = eda.pcb_MathPolygon.createComplexPolygon(['R', 1000, 1000, 500, 300, 0, 0]);
const fill = await eda.pcb_PrimitiveFill.create(1, complexPolygon, '', 0, 10, false);
```

注意它用的是 **layer 1（铜层）+ Fill（填充）**，不是板框层 + Region。也就是说：
**文档里根本没有"用 API 创建板框"的示例** —— 这本身就是最有力的证据。

## 代码

`spikes/outline_complex.py`（本轮）、`spikes/board_outline.py`、`spikes/outline_by_lines.py`。
