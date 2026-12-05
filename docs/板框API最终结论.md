# 板框 API 结论（2026-12-05 更正）

## 结论：可以用 API 创建板框，有板框后自动布线能跑通

round 67 的旧结论（「只能 GUI 手工」）是**调用参数错位**造成的误判，已推翻。

### 正确调用

```javascript
// 真实签名：pcb_PrimitivePolyline.create(net, layer, polygon, lineWidth, primitiveLock)  —— length = 5
const poly = eda.pcb_MathPolygon.createPolygon([x0, y0, 'L', x1, y0, x1, y1, x0, y1, x0, y0]);
const outline = await eda.pcb_PrimitivePolyline.create("", 11, poly, 10, false);  // 11 = 板框层
```

- 签名来自运行时内省（`spikes/outline_signature.py`，只读）：Polyline.create 有 5 个参数，第一个是 net。
- 旧脚本写的是 `create(11, polygon, 10)`：参数整体错位，polygon 位置收到数字 10，
  于是报 `this.polygon.getSource is not a function`。
- `createPolygon(['R', x, y, w, h, r])` 会返回 `null`，必须用点列表写法。

### 实测（`spikes/outline_then_route.py`，测试工程 c2b-r82-1796417452）

| 步骤 | 结果 |
|---|---|
| 按器件包围盒外扩 400 画板框 | 成功，图元在第 11 层 |
| `autoRouting()` | `success: true`，1/1 网络布通，耗时 2149 ms |
| 铜层走线 | 0 → 4 段 |

`spikes/outline_polyline_fixed.py` 可在任意 PCB 上验证创建 → 回读 → 删除（默认不留痕）。

## 已接入主流程

- `code2board/eda/pcb.py`：`create_board_outline(editor, margin=400)`、`auto_route(editor)`；
  `outline_count` 只统计第 11 层折线（以前把所有折线和区域都算成板框）。
- `c2b run` 第 5 步：没有板框就自动画一个，运行记录写 `outline: created/existing`。

## 还没做

- 主流程还没有给全部焊盘设置网络（目前只有 spike 用 `pad.modify` 设过 1 个网络），
  所以 `c2b run` 里暂不调用 `auto_route`；下一步是按网表批量设置焊盘网络后再布线。
- 板框尺寸目前按器件包围盒推算；用户指定尺寸/外壳约束后续再加。
