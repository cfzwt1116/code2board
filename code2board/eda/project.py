"""Create a local folder project. Every write targets the dedicated headless session."""

import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from code2board.eda.cli import LcedaCli
from code2board.eda.editor import Editor, EditorError


def new_index(folder: Path) -> Path:
    """The client initializes its own Board1, P1, layer stack and default rules on first open."""
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    for sub in ("sch", "pcb"):
        (folder / sub).mkdir()
    owner = uuid4().hex
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    profile = {k: {} for k in ("boards", "schematics", "sheets", "pcbs", "panels", "blockSymbols",
                              "simSchematics", "simulations")}
    profile["owner"] = {"uuid": owner}
    index = {
        "format": "folder", "name": folder.name, "profile": profile,
        "config": {"defaultSheet": "", "settings": {}}, "owner_uuid": owner,
        "creator_uuid": owner, "modifier_uuid": owner, "created_at": now, "updated_at": now,
        "content": "", "archive": False, "cbb_project": 0, "thumb": "", "ticket": 1, "g_ticket": 1,
        "boards": [], "block_symbol_attrs_groups": {}, "default_sheet": "", "branch_uuid": "", "pcb_count": 0,
    }
    path = folder / (folder.name + ".eprj3")
    path.write_text(json.dumps(index, indent=2), encoding="utf-8")
    return path


@contextmanager
def isolated(cli: LcedaCli, path: Path):
    path = path.resolve(strict=True)
    before = cli.run("session", "list", check=True).value
    if not isinstance(before, list):
        raise EditorError("无法确定编辑器已有会话")
    if any(s.get("status") != "closed" and s.get("path") and Path(s["path"]).resolve() == path for s in before):
        raise EditorError("项目已在编辑器中打开，拒绝复用该窗口")
    info = cli.session_open("--path", path.as_posix(), "--headless")
    session = (info.value or {}).get("sessionId") if isinstance(info.value, dict) else None
    if (not info.ok or not session or session in {s.get("sessionId") for s in before}
            or not info.value.get("headless") or Path(info.value.get("path") or "").resolve() != path):
        raise EditorError(f"无法确认独立的本地工程会话：{info.error or path.name}")
    editor = Editor(cli=cli, session=session)
    try:
        until = monotonic() + 45
        while not editor.invoke("""
const project = await eda.dmt_Project.getCurrentProjectInfo();
if (!project?.uuid) return false;
const ready = await eda.dmt_Project.waitForReady(project.uuid, 3000);
const boards = await eda.dmt_Board.getAllBoardsInfo();
return ready && boards.length===1 && !!boards[0].pcb && !!boards[0].schematic?.page?.length;
"""):
            if monotonic() > until:
                raise EditorError("本地工程未就绪")
            sleep(.5)
        yield editor
    finally:
        cli.run("session", "close", "--session", session, "--destroy", check=True)


def open_doc(editor: Editor, *, pcb: bool):
    target = "b.pcb.uuid" if pcb else "b.schematic.page[0].uuid"
    return editor.invoke_check("""
const bs = await eda.dmt_Board.getAllBoardsInfo();
if (bs.length !== 1 || bs[0].schematic?.page?.length !== 1 || !bs[0].pcb) {
  throw new Error("单板工程结构不完整");
}
const b=bs[0], id=""" + target + """;
await eda.dmt_EditorControl.openDocument(id);
const ok = await eda.dmt_EditorControl.waitForDocumentReady(id, 30000);
const current = await eda.dmt_SelectControl.getCurrentDocumentInfo();
return {ok:ok && current?.uuid===id, schematic:b.schematic.uuid, id, actual:current?.uuid};
""", expect="ok")
