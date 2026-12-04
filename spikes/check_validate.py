from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, r"D:\code2board")
from code2board.agent.decisions import ModuleDecision  # noqa: E402
from code2board.agent.intent import validate  # noqa: E402
from code2board.ingest.ioc_parser import parse_ioc  # noqa: E402

IOC = Path(r"D:\code2board\cases\case1_ioc\case1.ioc")
ir = parse_ioc(IOC)
print("用户引脚:", [(p.pin, p.signal) for p in ir.pins])

FULL = [
    {"id": "uart1", "module_type": "usb_uart_debug", "bus": "USART1", "address": None,
     "pins": {"TX": "PA9", "RX": "PA10"}, "confidence": 0.85,
     "evidence": [{"source": "ioc:PA9", "quote": "q"}], "rationale": "r", "needs_confirmation": False},
    {"id": "oled1", "module_type": "ssd1306_oled_i2c", "bus": "I2C1", "address": "0x3C",
     "pins": {"SCL": "PB6", "SDA": "PB7"}, "confidence": 0.85,
     "evidence": [{"source": "ioc:PB6", "quote": "q"}], "rationale": "r", "needs_confirmation": False},
    {"id": "key1", "module_type": "button", "bus": None, "address": None,
     "pins": {"GPIO": "PB12"}, "confidence": 0.85,
     "evidence": [{"source": "ioc:PB12", "quote": "q"}], "rationale": "r", "needs_confirmation": False},
    {"id": "led1", "module_type": "led", "bus": None, "address": None,
     "pins": {"GPIO": "PC13"}, "confidence": 0.85,
     "evidence": [{"source": "ioc:PC13", "quote": "q"}], "rationale": "r", "needs_confirmation": False},
]

decisions = [ModuleDecision.model_validate(m) for m in FULL]
issues = validate(ir, decisions)
print(f"issues: {len(issues)}")
for i in issues:
    print("  -", i)
