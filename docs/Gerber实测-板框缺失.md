# Gerber 实测：没有板框 = GKO 是空文件（round 70）

## 事实

导出的 Gerber 包含 14 个文件，板框层文件确实存在：

```
Gerber_TopLayer.GTL                20663 B
Gerber_BottomLayer.GBL              1688 B
Gerber_TopSilkscreenLayer.GTO      19421 B
Gerber_BottomSilkscreenLayer.GBO     631 B
Gerber_TopSolderMaskLayer.GTS      20946 B
Gerber_BottomSolderMaskLayer.GBS    1701 B
Gerber_TopPasteMaskLayer.GTP       19516 B
Gerber_BoardOutlineLayer.GKO         627 B   ← 存在
Gerber_DocumentLayer.GDL            2422 B
Gerber_DrillDrawingLayer.GDD        1880 B
Drill_PTH_Through.DRL               1037 B
FlyingProbeTesting.json            80357 B
PCB下单必读.txt                       94 B
```

## 但 GKO 内容是空的

`Gerber_BoardOutlineLayer.GKO` 全文（去掉头部注释后）：

```
%FSLAX45Y45*%
%MOMM*%
%ADD10C,0.254*%
%ADD11C,0.9434*%
G75*
G54D10*
M02*
```

**没有任何 `D01`（画线）/ `D02`（移动）绘图指令。**

Gerber 的结构是：头部声明 → 光圈定义 → 绘图指令 → `M02` 结束。
这个文件有头部、有光圈、有结束符，**中间什么都没有** —— 它是一个合法的空图层。

## 意义

之前只是"推测"没有板框会影响下单，现在有了直接证据：

```
PCB 无板框（polyline=0, region=0）
  → 导出 GKO 为空（0 个绘图指令）
  → 板厂无法确定板子外形
  → 无法下单
```

对照：TopLayer.GTL 有 20 KB，Silkscreen 有 19 KB —— 说明**导出流程本身没问题**，
只是板框层确实没有内容。

## 附带确认

头部注释里 `G04 Object Configs:` 列出了 `BoardOutline, BoardCutout, ...` ——
说明导出器知道有板框这个对象类型，只是在当前 PCB 里没有实例。

## 对流程的结论

板框必须存在才能下单，且**API 无法创建**（见 `docs/板框API最终结论.md`）。
所以流程上必须有一个 GUI 步骤，或者用带板框的模板工程。

这是唯一一处"代码做不到、必须人工"的环节，其余全链自动化。

## 复现

```powershell
$z = "runs\<时间戳>\Gerber_PCB1_*.zip"
Add-Type -A System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::OpenRead($z).Entries | % { $_.Name, $_.Length }
# 读 GKO 看有没有 D01/D02
```
