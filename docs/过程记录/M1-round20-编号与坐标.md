# round 20：又排除两项，并发现「未编号器件不进网表」

## 1. 多 part 假设排除

| 器件 | pinCount | subPartName | componentType |
|---|---|---|---|
| U1 (C2040) | 57 | `RP2040.1` | part |
| U6 (C8734) | 48 | `STM32F103C8T6.1` | part |
| U7 (C8734) | 48 | `STM32F103C8T6.1` | part |

两者结构一致（都是单 part、`.1` 后缀），**不是多 part 问题**。`getComponentDetail` 在该版本不可用（返回"获取器件详情失败"）。

## 2. 坐标越界假设排除

把 C8734 放到图纸原点附近 `(150,150)`（PB6 落在 `235,205`），打 NetLabel 返回 true，但该引脚 net 仍为空。

**不是坐标越界。**

## 3. 新发现：未编号器件（`U?`）完全不在网表里

这次新放的器件 `designator = "U?"`（未编号），而 `pin_nets()` 返回的所有 ref 里**根本没有 `U?`**：

```
U1, U2, U3, U4, U5, U6, U7, U8, U9, U10, U11, U12, U14, U15
```

也就是说：

> **未编号的器件不会出现在 `sch_Netlist.getNetlist()` 的 components 里。**

这解释了本轮失败，但**不解释** U6/U7 为什么在网表里却是空 net（它们有编号）。

## 4. 累计排除表（round 9–20）

| 假设 | 结论 |
|---|---|
| 标签 API 本身 | 可用（返回 true、锚点算对） |
| 新建页 vs 既有页 | 都不是原因 |
| save | 不是原因 |
| 锚点四方向 | 不是原因（只有 left 能建标签） |
| `noConnected` | 不是原因（都 false） |
| `pinType` Undefined | **唯一剩下的显著差异**，但整批 STM32 符号都是这样 |
| 换符号型号 | 6 个型号全是 Undefined |
| Wire 带 net | 只写 wire.net，不改引脚 |
| Wire + NetLabel | 标签在导线中点创建失败 |
| 多 part / subPartName | 不是原因 |
| 坐标越界 | 不是原因 |
| **未编号器件** | **确认不进网表**（新知识，但只解释一部分现象） |

## 5. 下一轮的两条并行路线

**路线①：把「编号」补上再试**
放器件后立刻给它编号（找 annotate API，或 `sch_PrimitiveComponent.modify` 设 designator），
再打标签读网表。如果编号后新器件能进网表且 net 生效，那问题就解决了一半。

**路线②：接受人工基准**
仍需要你在 GUI 里手动画一根线 + 打一个标签。这仍然是成本最低、信息量最大的一步。

## 6. 代码

- `schematic.attach_net()` 仍是 Wire 版（无效），待结论明确后统一回退
- 仓库 27 条提交，`pytest` 40 passed
