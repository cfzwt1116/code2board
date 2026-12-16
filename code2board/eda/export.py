"""三件导出：Gerber / BOM / 坐标文件。

实测（docs/S4-实测结论.md）：
- getGerberFile() → Gerber_PCB1_<date>.zip (application/zip)
- getBomFile()   → Export_BOM.xlsx
- getPickAndPlaceFile() → Pick_Place
三者都是浏览器 File，渲染进程里用 FileReader 转 base64 后落盘。
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

from code2board.eda.editor import Editor, EditorError

KINDS = {
    "gerber": "eda.pcb_ManufactureData.getGerberFile()",
    "bom": "eda.pcb_ManufactureData.getBomFile()",
    "pnp": "eda.pcb_ManufactureData.getPickAndPlaceFile()",
}

_JS = """
const call = () => __CALL__;
const f = await call();
if (!f) return { ok: false, reason: "接口返回空（板子可能还没有板框/规则）" };
const b64 = await new Promise((res, rej) => {
  const fr = new FileReader();
  fr.onload = () => res(String(fr.result).split(",")[1] || "");
  fr.onerror = () => rej(new Error("FileReader 读取失败"));
  fr.readAsDataURL(f);
});
return { ok: true, name: f.name || "__KIND__", size: f.size || 0, type: f.type || "", b64: b64 };
"""


def fetch(editor: Editor, kind: str, timeout_ms: int = 180_000) -> dict:
    if kind not in KINDS:
        raise ValueError(f"未知导出类型 {kind}，可选：{sorted(KINDS)}")
    js = _JS.replace("__CALL__", KINDS[kind]).replace("__KIND__", kind)
    v = editor.invoke(js, timeout_ms=timeout_ms)
    if not isinstance(v, dict) or not v.get("ok"):
        raise EditorError(f"导出 {kind} 失败：{json.dumps(v, ensure_ascii=False)[:300]}")
    return v


def save_to(editor: Editor, kind: str, out_dir: Path) -> Path:
    v = fetch(editor, kind)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = v.get("name") or kind
    if Path(name).name != name or "/" in name or "\\" in name or ":" in name:
        raise EditorError(f"导出文件名无效 {kind}")
    if "." not in name:
        name = name + ".xlsx" if "sheet" in (v.get("type") or "") else name
    path = out_dir / name
    content = base64.b64decode(v.get("b64") or "", validate=True)
    if v.get("size") and len(content) != v["size"]:
        raise EditorError(f"导出文件不完整 {kind}")
    path.write_bytes(content)
    if path.stat().st_size == 0:
        raise EditorError(f"导出文件为空：{path}")
    return path


def save_all(editor: Editor, out_dir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for kind in KINDS:
        out[kind] = str(save_to(editor, kind, out_dir))
    return out


def save_preview(editor: Editor, kind: str, out_dir: Path) -> Path:
    calls = {
        "schematic.png": "eda.sch_ManufactureData.getPngFile()",
        "schematic.svg": "eda.sch_ManufactureData.getSvgFile()",
        "pcb.png": "eda.dmt_EditorControl.getCurrentRenderedAreaImage()",
        "assembly.png": "eda.dmt_EditorControl.getCurrentRenderedAreaImage()",
        "nets.356a": "eda.pcb_ManufactureData.getIpcD356AFile()",
    }
    if kind == "pcb.png":
        editor.invoke("return await eda.dmt_EditorControl.zoomToAllPrimitives();")
    if kind == "assembly.png":
        editor.invoke_check("""
const tab=await eda.dmt_EditorControl.openPcb3DPreview();
return {ok:!!tab && await eda.dmt_EditorControl.waitForDocumentReady(tab, 30000)};
""", expect="ok")
    record = editor.invoke_check(_JS.replace("__CALL__", calls[kind]).replace("__KIND__", kind), expect="ok")
    data = base64.b64decode(record["b64"], validate=True)
    if len(data) < 128 or (kind.endswith(".png") and not data.startswith(b"\x89PNG\r\n\x1a\n")):
        raise EditorError(f"预览内容无效 {kind}")
    out_dir.mkdir(exist_ok=True, parents=True)
    file = out_dir / kind
    file.write_bytes(data)
    return file
