# round 24：几何推导真机可用，并揭示 netlist 与几何不一致

## 实测结果

页 `eb0ced0be71dab96`，C2040（57 脚）+ 13 条 wire：

```
几何推导出网络的引脚数: 2
推导结果: {"9": "W_TEST", "7": "W_TEST"}
几何冲突: {}
```

- pin 9 推导为 `W_TEST` —— 正确：round 18 的 wire 测试确实在 pin 9 上拉过 `[315,270 → 295,270] W_TEST`
- pin 7 推导为 `W_TEST` —— 正确：round 18 在 pin 7 上拉过 `[315,290 → 295,290] W_TEST`

**几何推导跑通了**：13 条线里精准识别出 2 处真实连接。

## 一个重要不一致：netlist 会"扩散"，几何不会

`sch_Netlist` 曾显示 pin 8/9/10/11/22/33 共 6 个引脚都是 `SDA_TEST`，
但几何上，名为 `SDA_TEST` 的 wire 起点是 `(325, 270)` —— 这是**引脚根点**（pin 9 的 `x`），
而引脚端点是 `(315, 270)`（`x - pinLength`）。

按端点规则，那条线并不落在 pin 9 的端点上，而更可能落在相邻引脚（pin 8）的端点上。
也就是说：

- **netlist 把网络"扩散"到了它认为相关的引脚上**（可能是按引脚序号邻近关系，或按符号内部连接）
- **几何只承认端点重合**，这是更严格的判定

对项目而言，**几何判定更符合"固件引脚 ↔ 物理焊盘"的实际含义**，因为它对应真实电气连接点。

## 结论

`verify/net_from_geometry.py` 可以作为原理图侧的主判据：

| 判据源 | 稳定性 | 严格性 | 采用 |
|---|---|---|---|
| `sch_Netlist.pins[].net` | 不稳定 | 宽松（会扩散） | ❌ |
| `sch_PrimitiveWire` 几何 | 稳定（坐标精确） | 严格（端点重合） | ✅ |

## 下一轮

1. 把几何推导接进三向比对：`nets_from_geometry(引脚, 导线)` ↔ `pcb.pad_net_map()`；
2. 用 case1 的六个引脚（PA9/PA10/PB6/PB7/PB12/PC13）跑一次「放置 → 打标签 → 几何推导 → 导入 PCB → 两侧比对」；
3. 若 STM32 符号的标签确实不生成 wire（而不只是 netlist 不更新），那结论就变成"该符号不接受标签连线"，
   届时把这一条写成选型过滤规则并转"载板模式/自绘符号"。

## 代码

- `verify/net_from_geometry.py`：`nets_from_geometry` / `conflicts` / `pins_from_raw` / `wires_from_raw`
- `tests/test_net_from_geometry.py`：7 个用例
- `pytest`：47 passed
- 仓库 31 条提交
