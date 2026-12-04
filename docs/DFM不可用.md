# DFM 可制造性检查：本版本不可用（round 69）

## 结论

`pcb_Dfm` 的三个方法在本机客户端**全部不可用**，原因是构建类型限制：

```json
"availability": {"available": false, "reason": "NOT_PRIVATE", "buildType": "unknown"}
"getDfmRules()": 抛 "DFM 仅在私有化构建可用"
"checkDfm()":    抛 "DFM 仅在私有化构建可用"
```

## 含义

- 本机是**社区版 / 非私有化构建**，DFM 是私有化部署才开放的能力；
- 所以"能不能下单"只能靠 **DRC + 人工检查**，没有官方的可制造性判定接口；
- 这也解释了为什么 `pcb_ManufactureData` 里只有生成文件与下单入口，没有 DFM 报告。

## 对项目的影响

原计划里"用 `checkDfm()` 做最终可制造性判定"这一步**不可行**，替代方案：

1. **DRC 作为主要判据**（`totalCount === 0` 或只剩明确的"未连接"项）；
2. 导出 Gerber 后**人工在立创下单页做 DFM 预检**（网页端有免费检查）；
3. 把"DRC 归零 + 下单页预检通过"作为出厂判据写进流程。

## 不要再试

- 换 layer / 换参数再调 `checkDfm`：错误来自构建类型，不是调用方式；
- 找 `pcb_Dfm` 的其它方法：`getDfmAvailability` 已明确返回 `available: false`。

## 代码

`spikes/dfm_try.py`
