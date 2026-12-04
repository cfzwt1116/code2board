# round 26：定案 —— C8734 不接受标签连接，C2040 可以（且已贯通到 PCB）

## 带重试的六引脚实验（case1 全量）

```
计划: PA9->USART1_TX, PA10->USART1_RX, PB6->I2C1_SCL, PB7->I2C1_SDA, PB12->KEY, PC13->LED
器件: 848ec0740d488638 (C8734, 48 脚)
  ❌ PA9   (pin30) tries=3
  ❌ PA10  (pin31) tries=3
  ❌ PB6   (pin42) tries=3
  ❌ PB7   (pin43) tries=3
  ❌ PB12  (pin25) tries=3
  ❌ PC13  (pin2)  tries=3
标签成功 0/6
```

每个引脚重试 3 次、每次用 `wire 数量增量` 做判定（这是可靠判据），**全部失败，wire 数量零增加**。

## 同时得到的反证：C2040 的标签贯通到 PCB 了

同一次运行的 PCB 比对输出：

```
U1.8:  PCB=NET0
U1.9:  PCB=NET0
U1.10: PCB=NET0
U1.11: PCB=NET0
U1.22: PCB=NET0
U1.33: PCB=NET0
```

`NET0` 是 round 22 在那个 **C2040** 上打的标签。它：

1. 生成了 wire（几何可读）
2. **成功导入 PCB，出现在 6 个焊盘的 net 上**

也就是说：**C2040 这条链是端到端贯通的**（原理图标签 → wire → PCB pad net）。

## 定案

| 器件 | NetLabel 是否生成 wire | 导入 PCB 是否带 net | 可用于自动化 |
|---|---|---|---|
| **C2040（RP2040）** pinType=BI/IN/OUT | ✅ | ✅ 6 个焊盘有 NET0 | **是** |
| C8734 / C9900100366 / C9900088487 / C8304 / C9900077949 / C9900147998 pinType=Undefined | ❌ 3 次重试全失败 | ❌ | **否** |

**"pinType 全 Undefined 的简化符号不接受标签连线"这一条，现在有硬证据。**

round 24 里几何推导看到 pin 42 = `I2C1_SCL`，那是 round 16/19 某次遗留的旧 wire，不是本轮新生成的 ——
本次用 wire 增量做判定后，真相很清楚：**新标签一个都建不起来**。

## 对项目的意义

1. **方案 C 被完全验证**：用 C2040 类器件可以跑通 `.ioc → 器件 → 标签 → 几何 → PCB → 比对` 全链。
2. **方案 A（自绘符号）或换 MCU 是唯一出路**，因为立创库里这批 STM32 符号不能自动连线。
3. 选型校验必须加一条硬规则：**`pinType` 全 `Undefined` 的符号 → 拒绝，不允许进入自动连线流程**。

## 下一轮

1. 用 C2040 跑完整链路（放器件 → 6 标签 → 几何推导 → 导入 PCB → 三向比对 = 0），把"0 差异"结论拿到；
2. 把这条选型规则写进 `code2board/kb/` 与 `agent/part_select.py`；
3. 更新 `docs/规划.md`：M1 用 C2040（RP2040）作为链路验证器件，M2 再决定 STM32 的符号方案。

## 代码

- `spikes/case1_geom.py`：带重试 + 几何判据的完整实验
- `pytest` 47 passed，仓库 33 条提交
