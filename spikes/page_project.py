"""验证：打开新页后 current_document 是否带 parentProjectUuid。"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, r"D:\code2board")
from code2board.eda.editor import Editor  # noqa: E402

NEW_PAGE = "9a7da55b9e073b63"
OLD_PAGE = "eb0ced0be71dab96"


def probe(ed: Editor, page: str, label: str) -> None:
    ed.invoke(f'await eda.dmt_EditorControl.openDocument({json.dumps(page)});')
    doc = ed.current_document()
    print(f"{label} ({page[:8]}): {json.dumps(doc, ensure_ascii=False)}")


def main() -> int:
    ed = Editor()
    probe(ed, NEW_PAGE, "新页")
    probe(ed, OLD_PAGE, "旧页")
    return 0


if __name__ == "__main__":
    sys.exit(main())
