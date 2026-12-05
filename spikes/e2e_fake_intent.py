"""端到端（假模型）：.ioc → intent → decisions.json → plan → BOM。

用途：证明除了"模型本身"以外，整条决策链都能跑通。
真模型接入后，只需把 FakeModel 换成 load_model("<vendor>")，其余代码不变。

用法: python spikes/e2e_fake_intent.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.agent.intent import infer_intent  # noqa: E402
from code2board.agent.models import FakeModel  # noqa: E402
from code2board.ingest.firmware_scan import scan_firmware  # noqa: E402
from code2board.ingest.ioc_parser import parse_ioc  # noqa: E402

ROOT = Path(r"D:\code2board")
IOC = ROOT / "cases" / "case1_ioc" / "case1.ioc"
# 输出放在 spikes/out/（已被 .gitignore 忽略）：假模型产物不能进 cases/，以免被当成真实运行结果
OUT = ROOT / "spikes" / "out" / "decisions.fake-e2e.json"


def _mod(id_, type_, bus, pins, address=None, conf=0.85):
    return {
        "id": id_,
        "module_type": type_,
        "bus": bus,
        "address": address,
        "pins": pins,
        "confidence": conf,
        "evidence": [{"source": "ioc:" + list(pins.values())[0], "quote": "pin role"}],
        "rationale": f"{type_} 占用 {pins}",
        "needs_confirmation": False,
    }


MODULES = [
    _mod("uart1", "usb_uart_debug", "USART1", {"TX": "PA9", "RX": "PA10"}),
    _mod("oled1", "ssd1306_oled_i2c", "I2C1", {"SCL": "PB6", "SDA": "PB7"}, "0x3C", 0.93),
    _mod("sht1", "sht30_i2c", "I2C1", {"SCL": "PB6", "SDA": "PB7"}, "0x44", 0.9),
    _mod("key1", "button", None, {"GPIO": "PB12"}, conf=0.55),   # 故意低置信度，验证待确认标记
    _mod("led1", "led", None, {"GPIO": "PC13"}, conf=0.8),
]


def main() -> int:
    ir = parse_ioc(IOC)
    # 必须真的扫描固件：用空线索会让「I2C 地址认领」检查失效（旧版就因此漏掉了 SHT30）
    clues = scan_firmware(IOC.parent / "firmware")
    model = FakeModel(replies=[json.dumps({"modules": MODULES}, ensure_ascii=False)])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    dec = infer_intent(ir, clues, model, "sha256:fake-e2e", max_attempts=1)
    OUT.write_text(dec.model_dump_json(indent=1), encoding="utf-8")

    print(f"intent: 模块 {len(dec.intent)} 个 -> {OUT.name}")
    for d in dec.intent:
        flag = " [待确认]" if d.needs_confirmation else ""
        print(f"  {d.id:8s} {d.module_type:20s} conf={d.confidence}{flag}")

    r = subprocess.run(
        [sys.executable, "-m", "code2board.cli_main", "plan", str(OUT)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    print("--- plan ---")
    print((r.stdout or r.stderr).strip()[:900])
    return 0 if r.returncode == 0 else r.returncode


if __name__ == "__main__":
    sys.exit(main())
