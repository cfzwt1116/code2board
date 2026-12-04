"""外设模块放置：按知识库的 carrier.query 检索器件，放到原理图。

前提（round 52 探测确认）：立创库里模块类器件普遍同时带 symbolUuid 与 footprintUuid，
所以既能画在原理图上，也能进 PCB。

判定原则沿用项目一贯做法：**不信返回值，用副作用校验** —— 放置后对比器件数增量。
"""

from __future__ import annotations

from dataclasses import dataclass

from code2board.eda.editor import Editor, EditorError
from code2board.kb.loader import ModuleSpec
from code2board.kb.voltage import check_device_voltage

_JS_PLACE_ONE = """
const [q, x, y] = __ARGS__;
const out = { query: q, x: x, y: y };

const before = ((await eda.sch_PrimitiveComponent.getAll()) || []).length;

let arr = [];
try {
  const r = await eda.lib_Device.search(q);
  arr = Array.isArray(r) ? r : ((r && (r.devices || r.items)) || []);
} catch (e) {
  out.reason = "搜索失败：" + String((e && e.message) || e).slice(0, 100);
  return out;
}
out.total = arr.length;

const raw = arr.filter(d => d.symbolUuid && d.footprintUuid);

// 名字必须含核心实体词 —— 实测「继电器 5V」的首位是「隔离电源模块B2405S-2W」，
// 搜索相关性不可靠，不过滤就会把完全无关的器件放上去。
const core = String(q).split(" ")[0].toLowerCase();
out.coreWord = core;
const named = raw.filter(d => String(d.name || "").toLowerCase().includes(core));
out.namedCount = named.length;
if (!named.length) {
  out.reason = "候选名字都不含核心词 " + core + "（共 " + raw.length
    + " 个候选）。建议把知识库 query 改成型号（如 SRD-05VDC / CH340），见 docs/知识库检索词规范.md";
  return out;
}

// 载板模式优先选"模块/开发板/排针"形态 —— 裸芯片装不进面包板。
const modScore = (d) => {
  const n = String(d.name || "").toLowerCase();
  return /模块|module|开发板|排针|4p|2[.]54/.test(n) ? 2 : 1;
};
const cands = named.slice().sort((a, b) => modScore(b) - modScore(a));
out.mode = cands.length && modScore(cands[0]) === 2 ? "module" : "chip-like";
if (!cands.length) {
  out.reason = arr.length ? "命中器件都没有符号+封装" : "没有命中任何器件";
  return out;
}

out.candidates = cands.slice(0, 5).map(d => ({ name: d.name || null, score: modScore(d) }));
const dev = cands[0];
out.deviceName = dev.name || null;

// 幂等：页上已有同一料号就跳过（重复跑 c2b run 不累积器件）
// 用 supplierId（C 号）或 manufacturerId 精确匹配 —— name 是模板串 "={Manufacturer Part}"，不可用
const allNow = (await eda.sch_PrimitiveComponent.getAll()) || [];
// 幂等匹配两个键（实测 round 79-80）：
//  1) supplierId（C 号）：两侧都有时最可靠
//  2) footprintName vs subPartName：页上 subPartName 形如 "<footprintName>.1"，
//     对没有 C 号的器件（如 OLED 模块）这是唯一可用标识
//     —— 注意 symbol.uuid 在页上是实例 uuid，与 search 的 symbolUuid 不同，不能用
const devCid = String(dev.supplierId || "").toLowerCase();
const devFp = String(dev.footprintName || "").toLowerCase();
const dup = allNow.find(c => {
  const cid = String(c.supplierId || "").toLowerCase();
  const sub = String(c.subPartName || "").toLowerCase();
  if (devCid !== "" && cid !== "" && cid === devCid) return true;
  if (devFp !== "" && sub !== "" && sub.startsWith(devFp)) return true;
  return false;
});
if (dup) {
  out.ok = true;
  out.skipped = true;
  out.deviceName = dup.manufacturerId || dev.name || null;
  out.designator = dup.designator || null;
  out.reason = "已存在同料号器件，跳过";
  return out;
}
out.deviceUuid = dev.uuid || null;

let comp = null;
try {
  comp = await eda.sch_PrimitiveComponent.create(dev, x, y);
} catch (e) {
  out.reason = "create 异常：" + String((e && e.message) || e).slice(0, 100);
  return out;
}
if (!comp) { out.reason = "create 返回空"; return out; }

const after = ((await eda.sch_PrimitiveComponent.getAll()) || []).length;
out.primitiveId = comp.primitiveId || null;
out.designator = comp.designator || null;
out.added = after - before;
out.ok = out.added > 0;
if (!out.ok) out.reason = "器件数没有增加（副作用校验失败）";
return out;
"""


@dataclass
class Placement:
    module_id: str
    module_type: str
    query: str
    device_name: str | None = None
    primitive_id: str | None = None
    designator: str | None = None
    ok: bool = False
    reason: str = ""
    candidates: list | None = None
    warnings: list | None = None

    def as_dict(self) -> dict:
        return {
            "module": self.module_id,
            "type": self.module_type,
            "query": self.query,
            "device": self.device_name,
            "primitiveId": self.primitive_id,
            "designator": self.designator,
            "ok": self.ok,
            "reason": self.reason,
            "candidates": self.candidates or [],
            "warnings": self.warnings or [],
        }


def grid_position(index: int, *, start_x: int = 300, start_y: int = 800,
                  per_row: int = 3, dx: int = 400, dy: int = 300) -> tuple[int, int]:
    """按模块序号算坐标，避免重叠。"""
    row, col = divmod(index, per_row)
    return start_x + col * dx, start_y + row * dy


def place_module(editor: Editor, spec: ModuleSpec, x: int, y: int) -> Placement:
    query = spec.search_query
    if not query:
        return Placement(spec.id, spec.id, "", ok=False, reason="模块没有 carrier.query 检索词")

    import json as _json

    v = editor.invoke(_JS_PLACE_ONE.replace("__ARGS__", _json.dumps([query, x, y])), timeout_ms=180_000)
    if not isinstance(v, dict):
        return Placement(spec.id, spec.id, query, ok=False, reason=f"响应异常: {v!r}")

    return Placement(
        module_id=spec.id,
        module_type=spec.id,
        query=query,
        device_name=v.get("deviceName"),
        primitive_id=v.get("primitiveId"),
        designator=v.get("designator"),
        ok=bool(v.get("ok")),
        reason=v.get("reason") or ("" if v.get("ok") else "未知原因"),
        candidates=v.get("candidates"),
        warnings=_voltage_warnings(v.get("deviceName"), spec),
    )


def _voltage_warnings(device_name: str | None, spec: ModuleSpec) -> list[str]:
    """器件名里的电压与知识库 limits.supply 比对（判不了就不报）。"""
    supply = (spec.limits or {}).get("supply")
    warn = check_device_voltage(device_name or "", supply)
    return [warn] if warn else []


def place_modules(
    editor: Editor, specs: list[ModuleSpec], *, avoid_overlap: bool = True, **grid_kw
) -> list[Placement]:
    """批量放置。

    `avoid_overlap`：从"已有器件数"开始编号，避免重复运行时新器件叠在旧器件上
    （实测：同一页面跑三次 place，器件全叠在 (900,900)）。
    """
    offset = 0
    if avoid_overlap:
        n = editor.invoke("return ((await eda.sch_PrimitiveComponent.getAll()) || []).length;")
        try:
            offset = int(n or 0)
        except (TypeError, ValueError):
            offset = 0

    results: list[Placement] = []
    for i, spec in enumerate(specs):
        x, y = grid_position(offset + i, **grid_kw)
        results.append(place_module(editor, spec, x, y))
    return results
