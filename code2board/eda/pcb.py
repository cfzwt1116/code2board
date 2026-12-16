"""PCB 操作：打开、导入原理图变更、读焊盘网表、画线、DRC、导出。

实测要点（docs/S3-实测结论.md、S4-实测结论.md）：
- importChanges() 无参返回 true 但**什么都不导入**，必须传 (schematicUuid, force=true)；
- 焊盘字段带 net，可与原理图 net 做三向比对；
- DRC 判定看 getDrcResult().totalCount === 0；
- 布线退路是逐条 pcb_PrimitiveLine.create(net, layer, x1,y1,x2,y2, width)。
"""

from __future__ import annotations

import json

from code2board.eda.editor import Editor, EditorError

_JS_LIST = """
const out = [];
try {
  const boards = await eda.dmt_Board.getAllBoardsInfo();
  for (const b of (boards || [])) {
    const pcb = b.pcb || {};
    const sch = b.schematic || {};
    out.push({ boardUuid: b.uuid, boardName: b.name, pcbUuid: pcb.uuid, pcbName: pcb.name,
               schematicUuid: sch.uuid, schematicName: sch.name });
  }
} catch (e) { return { error: String((e && e.message) || e) }; }
return out;
"""

_JS_OPEN = """
const uuid = __UUID__;
await eda.dmt_EditorControl.openDocument(uuid);
const c = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return c === undefined ? null : c;
"""

_JS_IMPORT = """
const [schUuid, force] = __ARGS__;
const before = (await eda.pcb_PrimitiveComponent.getAll() || []).length;
const ok = await eda.pcb_Document.importChanges(schUuid, force);
await new Promise(r => setTimeout(r, 1500));
const after = (await eda.pcb_PrimitiveComponent.getAll() || []).length;
return { ok: !!ok, before, after };
"""

_JS_PAD_NETS = """
const comps = await eda.pcb_PrimitiveComponent.getAll() || [];
const out = [];
for (const c of comps) {
  const pads = await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.primitiveId) || [];
  out.push({ primitiveId: c.primitiveId, designator: c.designator || null, layer: c.layer,
             pads: pads.map(p => ({ padNumber: p.padNumber, net: p.net || "", x: p.x, y: p.y, layer: p.layer })) });
}
return out;
"""

_JS_LINE = """
const [net, layer, x1, y1, x2, y2, width] = __ARGS__;
const before = (await eda.pcb_PrimitiveLine.getAll() || []).length;
const l = await eda.pcb_PrimitiveLine.create(net, layer, x1, y1, x2, y2, width);
const after = (await eda.pcb_PrimitiveLine.getAll() || []).length;
return { ok: !!l, before, after, primitiveId: l ? (l.primitiveId || null) : null };
"""

_JS_DRC = """
const ok = await eda.pcb_Drc.check(true,false,false);
const r = await eda.pcb_Drc.getDrcResult();
return { ok: !!ok, result: r === undefined ? null : r };
"""


def list_boards(editor: Editor) -> list[dict]:
    v = editor.invoke(_JS_LIST)
    if isinstance(v, dict) and v.get("error"):
        raise EditorError(v["error"])
    return v or []


def open_pcb(editor: Editor, pcb_uuid: str) -> dict:
    # 打开前先记下当前文档所属工程，用于校验 PCB 归属（防止给 A 工程出 B 工程的板）
    before = editor.current_document() or {}
    page_project = before.get("parentProjectUuid")

    doc = editor.invoke(_JS_OPEN.replace("__UUID__", json.dumps(pcb_uuid)))
    if not doc or doc.get("uuid") != pcb_uuid:
        raise EditorError(f"打开 PCB 失败：{doc}")
    if doc.get("documentType") != 3:
        raise EditorError(f"打开的文档不是 PCB（documentType={doc.get('documentType')}）")

    pcb_project = doc.get("parentProjectUuid")
    if page_project and pcb_project and page_project != pcb_project:
        raise EditorError(
            f"PCB 归属不匹配：PCB {pcb_uuid} 属于工程 {pcb_project}，"
            f"但当前页属于工程 {page_project}。"
            f"新工程需要先建 PCB（dmt_Pcb.createPcb），不能复用别的工程的板。"
        )
    return doc


def import_changes(editor: Editor, schematic_uuid: str, force: bool = True, max_rounds: int = 3) -> dict:
    """把原理图变更导入 PCB。

    实测（round 76）：**一次 importChanges 可能只导入部分器件** ——
    原理图有 5 个器件时，第一次只导入 MCU（1 个），再调一次才到 4 个。
    所以这里循环调用直到器件数稳定。
    """
    v: dict = {}
    last = -1
    for _ in range(max_rounds):
        v = editor.invoke(
            _JS_IMPORT.replace("__ARGS__", json.dumps([schematic_uuid, force])), timeout_ms=180_000
        )
        if not isinstance(v, dict):
            raise EditorError(f"导入 PCB 变更返回异常：{v}")
        after = int(v.get("after") or 0)
        if after == last:
            break
        last = after

    if not last or last < 1:
        raise EditorError(f"导入 PCB 变更未生效（PCB 上仍没有器件）：{v}")
    return v


def pad_nets(editor: Editor) -> list[dict]:
    v = editor.invoke(_JS_PAD_NETS, timeout_ms=180_000)
    if isinstance(v, dict) and v.get("error"):
        raise EditorError(v["error"])
    return v or []


def pad_net_map(editor: Editor) -> dict[str, dict[str, str]]:
    """返回 {designator: {padNumber: net}}，与 schematic.pin_nets 对齐比对。"""
    out: dict[str, dict[str, str]] = {}
    for comp in pad_nets(editor):
        ref = comp.get("designator") or comp.get("primitiveId")
        out[ref] = {str(p["padNumber"]): (p.get("net") or "") for p in comp.get("pads", [])}
    return out


def draw_line(
    editor: Editor,
    net: str,
    layer: int,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    width: float = 10,
) -> dict:
    js = _JS_LINE.replace("__ARGS__", json.dumps([net, layer, x1, y1, x2, y2, width]))
    v = editor.invoke(js, timeout_ms=120_000)
    if not isinstance(v, dict) or not v.get("ok"):
        raise EditorError(f"画线失败：{v}")
    return v


def run_drc(editor: Editor) -> dict:
    v = editor.invoke(_JS_DRC, timeout_ms=240_000)
    if not isinstance(v, dict) or "result" not in v:
        raise EditorError(f"DRC 调用异常：{v}")
    return v


def drc_clean(editor: Editor) -> tuple[bool, dict]:
    """DRC 门禁：totalCount === 0 才算通过。"""
    v = run_drc(editor)
    result = v.get("result") or {}
    if type(result.get("totalCount")) is not int:
        raise EditorError("DRC 缺少有效的 totalCount")
    ok = v.get("ok") is True and result["totalCount"] == 0 and not result.get("violations")
    return ok, result


def save(editor: Editor) -> bool:
    return bool(editor.invoke("return await eda.pcb_Document.save();"))


OUTLINE_LAYER = 11  # Board Outline Layer


def outline_count(editor: Editor) -> int:
    """板框图元数量：第 11 层（板框层）上的折线。"""
    v = editor.invoke(
        "const p = ((await eda.pcb_PrimitivePolyline.getAll()) || []).filter(x => x.layer === 11);"
        "return { p: p.length };"
    )
    if not isinstance(v, dict):
        return 0
    return int(v.get("p") or 0)


def create_board_outline(editor: Editor, margin: float = 400) -> dict:
    """按器件包围盒外扩 margin，在板框层画矩形板框。

    API 真实签名是 pcb_PrimitivePolyline.create(net, layer, polygon, lineWidth, lock)；
    多边形必须用点列表 [x0,y0,'L',x1,y1,...] 构造（'R' 矩形写法会返回 null）。
    实测（2026-12-05，spikes/outline_then_route.py）：画框后 autoRouting 由 duration=0 变为布通。
    """
    js = """
const cs = (await eda.pcb_PrimitiveComponent.getAll()) || [];
if (!cs.length) return { created: false, reason: "PCB 上没有器件" };
const M = __MARGIN__;
const xs = cs.map(c => c.x), ys = cs.map(c => c.y);
const x0 = Math.min(...xs) - M, x1 = Math.max(...xs) + M;
const y0 = Math.min(...ys) - M, y1 = Math.max(...ys) + M;
const poly = eda.pcb_MathPolygon.createPolygon([x0, y0, 'L', x1, y0, x1, y1, x0, y1, x0, y0]);
if (!poly) return { created: false, reason: "createPolygon 返回空" };
const p = await eda.pcb_PrimitivePolyline.create("", 11, poly, 10, false);
return { created: !!p, id: p && p.primitiveId, bbox: { x0, y0, x1, y1 } };
""".replace("__MARGIN__", str(float(margin)))
    v = editor.invoke(js)
    return v if isinstance(v, dict) else {"created": False, "reason": f"返回值异常：{v!r}"[:200]}


def auto_route(editor: Editor) -> dict:
    """调用编辑器自动布线。前提：已有板框，且焊盘已设置网络。"""
    v = editor.invoke("return await eda.pcb_Document.autoRouting();", timeout_ms=600_000)
    return v if isinstance(v, dict) else {"success": False, "raw": v}


def has_outline(editor: Editor) -> bool:
    return outline_count(editor) > 0
