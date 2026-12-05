from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

p = ROOT / "code2board" / "kb" / "data" / "modules" / "button.yaml"
text = p.read_text(encoding="utf-8")
old = 'query: "按键模块 轻触"'
new = 'query: "按键"'
if old not in text:
    print("未找到原 query，当前内容：")
    print(text)
else:
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("已改为:", new)
