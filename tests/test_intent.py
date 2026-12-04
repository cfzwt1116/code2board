"""意图推断流程测试：用 FakeModel 验证解析、校验与重试，不依赖真实 key。

两个关键约定（round 48/49 踩出来的）：
1. 模型输出必须用 `{"modules": [...]}` 包裹 —— 见 intent.OUTPUT_SPEC，
   不是 Decisions 里的 `intent` 字段名；
2. `validate()` 要求**每个用户引脚都被某个模块解释**，测试数据必须全覆盖，
   否则会一直重试。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from code2board.agent.intent import infer_intent
from code2board.agent.models import FakeModel, ModelUnavailable
from code2board.ingest.firmware_scan import FirmwareClues
from code2board.ingest.ioc_parser import parse_ioc

IOC = Path(r"D:\code2board\cases\case1_ioc\case1.ioc")


def _reply(modules: list[dict]) -> str:
    """模型输出格式：{"modules": [...]}。"""
    return json.dumps({"modules": modules}, ensure_ascii=False)


def _mod(id_, type_, bus, pins, address=None) -> dict:
    return {
        "id": id_,
        "module_type": type_,
        "bus": bus,
        "address": address,
        "pins": pins,
        "confidence": 0.85,
        "evidence": [{"source": "ioc:" + list(pins.values())[0], "quote": "pin role"}],
        "rationale": f"{type_} 占用 {pins}",
        "needs_confirmation": False,
    }


# 覆盖 case1 全部 6 个用户引脚：PA9/PA10 + PB6/PB7 + PB12 + PC13
FULL = [
    _mod("uart1", "usb_uart_debug", "USART1", {"TX": "PA9", "RX": "PA10"}),
    _mod("oled1", "ssd1306_oled_i2c", "I2C1", {"SCL": "PB6", "SDA": "PB7"}, "0x3C"),
    _mod("key1", "button", None, {"GPIO": "PB12"}),
    _mod("led1", "led", None, {"GPIO": "PC13"}),
]


def _ir():
    return parse_ioc(IOC)


def _clues():
    return FirmwareClues(root=str(IOC.parent))


def test_no_model_raises():
    with pytest.raises(ModelUnavailable):
        infer_intent(_ir(), _clues(), None, "sha256:x")


def test_valid_reply_produces_decisions():
    model = FakeModel(replies=[_reply(FULL)])
    dec = infer_intent(_ir(), _clues(), model, "sha256:abc")
    assert {d.id for d in dec.intent} == {"uart1", "oled1", "key1", "led1"}
    assert dec.input_digest == "sha256:abc"
    assert dec.made_by and dec.made_by[0].vendor == "fake"
    assert len(model.calls) == 1, "合法回复不应重试"


def test_invalid_then_valid_triggers_retry():
    model = FakeModel(replies=["这不是 JSON", _reply(FULL)])
    dec = infer_intent(_ir(), _clues(), model, "sha256:r", max_attempts=2)
    assert len(dec.intent) == 4
    assert len(model.calls) == 2, "第一次不合法应重试一次"


def test_low_confidence_marked_for_confirmation():
    weak = [dict(m) for m in FULL]
    weak[3]["confidence"] = 0.3
    model = FakeModel(replies=[_reply(weak)])
    dec = infer_intent(_ir(), _clues(), model, "sha256:c")
    led = next(d for d in dec.intent if d.id == "led1")
    assert led.needs_confirmation is True


def test_prompt_contains_ioc_pins():
    model = FakeModel(replies=[_reply(FULL)])
    infer_intent(_ir(), _clues(), model, "sha256:p")
    _, user = model.calls[0]
    assert "PB6" in user or "PA9" in user
