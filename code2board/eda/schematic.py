"""原理图操作：打开页、按 C 号放器件、读引脚、打网络标签、读网表。

实测要点（docs/S1-S2-实测结论.md）：
- 必须先 openDocument(page)，否则写操作无限挂起；
- 网络标签锚点在引脚外端 `x - pinLength`（rotation=0），落在根点返回 false；
- getNetlist() 返回 JSON 字符串，路径 components.<ref>.pins.<num>.net。
"""

from __future__ import annotations

import json

from code2board.eda.editor import Editor, EditorError

_JS_LIST_PAGES = """
const out = [];
try {
  const schs = await eda.dmt_Schematic.getAllSchematicsInfo();
  for (const s of (schs || [])) {
    for (const p of (s.page || [])) {
      out.push({ schematicUuid: s.uuid, schematicName: s.name, pageUuid: p.uuid, pageName: p.name,
                 projectUuid: s.parentProjectUuid, boardName: s.parentBoardName });
    }
  }
} catch (e) { return { error: String((e && e.message) || e) }; }
return out;
"""

_JS_PLACE = """
const [lcsc, x, y] = __ARGS__;
const devs = await eda.lib_Device.getByLcscIds([lcsc]);
if (!devs || !devs.length) return { error: "查不到器件 " + lcsc };
const c = await eda.sch_PrimitiveComponent.create(devs[0], x, y);
if (!c) return { error: "create 返回空" };
return { ok: true, primitiveId: c.primitiveId, componentType: c.componentType,
         x: c.x, y: c.y, designator: c.designator || null };
"""

_JS_PINS = """
const cid = __CID__;
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid);
if (!pins) return { error: "器件不存在 " + cid };
return pins.map(p => ({ primitiveId: p.primitiveId, pinNumber: p.pinNumber, pinName: p.pinName,
                        x: p.x, y: p.y, rotation: p.rotation, pinLength: p.pinLength,
                        pinType: p.pinType, noConnected: p.noConnected }));
"""

_JS_WIRE = """
const [cid, pinNumber, net, span] = __ARGS__;
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(cid);
if (!pins) return { error: "器件不存在" };
const norm = (s) => String(s).split("-")[0];
const p = pins.find(x => String(x.pinName) === String(pinNumber))
       || pins.find(x => norm(x.pinName) === String(pinNumber))
       || pins.find(x => String(x.pinNumber) === String(pinNumber));
if (!p) return { error: "引脚不存在 " + pinNumber };
const dx = { 0: -1, 1: 0, 2: 1, 3: 0 }[p.rotation] ?? -1;
const dy = { 0: 0, 1: -1, 2: 0, 3: 1 }[p.rotation] ?? 0;
const L = p.pinLength || 10;
const x1 = p.x + dx * L, y1 = p.y + dy * L;
const x2 = p.x + dx * L * (1 + (span || 2)), y2 = p.y + dy * L * (1 + (span || 2));
const w = await eda.sch_PrimitiveWire.create([x1, y1, x2, y2], net);
return { ok: !!w, line: [x1, y1, x2, y2], net: net, pinName: p.pinName,
         pinNumber: String(p.pinNumber), rotation: p.rotation };
"""


def attach_net(editor: Editor, comp_id: str, pin: str, net: str, span: int = 2) -> dict:
    """用 Wire 建立电气连接并写入网名（NetLabel 在 Undefined 引脚类型上不生效）。"""
    v = editor.invoke(_JS_WIRE.replace("__ARGS__", json.dumps([comp_id, pin, net, span])))
    if not isinstance(v, dict) or not v.get("ok"):
        raise EditorError(f"连线失败 pin={pin} net={net}：{v}")
    return v


def attach_net_by_pin_name(editor: Editor, comp_id: str, ir_pin: str, net: str) -> dict:
    """按 .ioc 的引脚名（PA9 / PC13）匹配符号引脚后连线。"""
    return attach_net(editor, comp_id, ir_pin, net)


def list_pages(editor: Editor) -> list[dict]:
    v = editor.invoke(_JS_LIST_PAGES)
    if isinstance(v, dict) and v.get("error"):
        raise EditorError(v["error"])
    return v or []


def open_page(editor: Editor, page_uuid: str) -> dict | None:
    """打开原理图页并确认它成为当前文档。"""
    js = f"""
await eda.dmt_EditorControl.openDocument({json.dumps(page_uuid)});
const c = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return c === undefined ? null : c;
"""
    doc = editor.invoke(js)
    if not doc or doc.get("uuid") != page_uuid:
        raise EditorError(f"打开原理图页失败：{doc}")
    return doc


def place_component(editor: Editor, lcsc: str, x: float, y: float) -> dict:
    v = editor.invoke(_JS_PLACE.replace("__ARGS__", json.dumps([lcsc, x, y])))
    if not isinstance(v, dict) or not v.get("ok"):
        raise EditorError(f"放置器件失败：{v}")
    return v


def read_pins(editor: Editor, comp_id: str) -> list[dict]:
    v = editor.invoke(_JS_PINS.replace("__CID__", json.dumps(comp_id)))
    if isinstance(v, dict) and v.get("error"):
        raise EditorError(v["error"])
    return v or []




def get_netlist(editor: Editor) -> str:
    v = editor.invoke("const s = await eda.sch_Netlist.getNetlist();\nreturn typeof s === 'string' ? s : JSON.stringify(s);")
    if not isinstance(v, str) or not v.strip():
        raise EditorError(f"网表为空：{v}")
    return v


def _pins_of(comp: dict) -> dict:
    """netlist 里引脚的容器键名不固定，按结构特征找出来。"""
    for key in ("pins", "pinsInfo", "pinInfo", "pinsMap"):
        v = comp.get(key)
        if isinstance(v, dict) and v and isinstance(next(iter(v.values())), dict):
            return v
    for v in comp.values():
        if isinstance(v, dict) and v:
            first = next(iter(v.values()))
            if isinstance(first, dict) and ("net" in first or "number" in first):
                return v
    return {}


def pin_nets(editor: Editor) -> dict[str, dict[str, str]]:
    """返回 {designator: {pinNumber: net}}，用于与固件/PCB 三向比对。"""
    raw = json.loads(get_netlist(editor))
    out: dict[str, dict[str, str]] = {}
    for ref, comp in (raw.get("components") or {}).items():
        if not isinstance(comp, dict):
            continue
        props = comp.get("props") or {}
        name = props.get("Designator") or ref
        pins = _pins_of(comp)
        out[name] = {str(num): (p.get("net") or "") for num, p in pins.items() if isinstance(p, dict)}
    return out
