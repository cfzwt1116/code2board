# 新建工程与 PCB 归属问题（round 74）

## 一、`createProject` 其实很快

之前 round 28 记录的"阻塞 5 分钟以上"**不再成立**：

```
createProject(c2b-clean-r74-1796414860) ... 
用时 1s -> {"uuid": "7b9d67f998e0ffebb24a337a25979cc07d8ef918da6e6a31256470029b790150"}
```

**1 秒返回**。之前那次可能是网络或云端瞬时状态，不该当成固定结论写进文档。

新建后的资源：

```
工程 uuid:      7b9d67f998e0ffebb24a337a25979cc07d8ef918da6e6a31256470029b790150
原理图 uuid:    cecf329fd69c9874
页 uuid:        9a7da55b9e073b63
```

## 二、新工程没有 PCB

`dmt_Board.getAllBoardsInfo()` 仍然返回**旧工程**的板：

```json
{"pcb": {"uuid": "593b6be0768de50d", "parentProjectUuid": "c28736fd...（旧工程）"}}
```

也就是说：`createSchematic` + `createSchematicPage` 只建了原理图侧，**没有配套的 PCB**。

## 三、由此暴露 pipeline 的一个缺陷

在新页（`9a7da55b9e073b63`）上跑 `c2b run`：

```
引脚映射一致 6/6              ← 原理图侧是对的（新页）
DRC totalCount=9             ← 但这是旧板的 DRC
产物: Gerber/BOM/PickPlace   ← BOM 仍是旧板内容（9 个 STM32 + 2 个 RP2040）
```

**问题：`pcb.list_boards()` 拿到的是全局第一块板，没有校验它是否属于当前页/工程。**

所以"在干净工程上跑出干净产物"这个目标没有达成——原理图是新的，PCB 是旧的。

## 四、需要补的两件事

1. **pipeline 加 PCB 归属校验**：`board.parentProjectUuid` 必须等于当前页所属工程，
   不匹配就明确报错，而不是静默用旧板导出；
2. **新工程需要建 PCB**：查 `dmt_Pcb.createPcb(boardName)` 的用法，建完再 `importChanges`。

## 五、当前状态

| 项 | 值 |
|---|---|
| 干净工程 | `7b9d67f9...`（有原理图与页，无 PCB） |
| 旧工程 | `c28736fd...`（被污染，34→其实 49 个器件） |
| 新页 uuid | `9a7da55b9e073b63` |

## 六、教训

"createProject 会阻塞 5 分钟"这条结论，是基于 round 28 的一次观测写进文档的，
结果后面十几轮都用它当"不要新建工程"的理由，绕了很多路（清理、删除、模板）。

**单次观测不该写成永久结论** —— 至少要在文档里标成"当时观测"，而不是"事实"。
