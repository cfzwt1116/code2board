import json
import shutil
from pathlib import Path

import pytest

from code2board.agent.decisions import Decisions, ModelInfo
from code2board.agent.endpoints import endpoints, materialize, request
from code2board.agent.intent import IntentError, run_intent, validate, verify_inputs
from code2board.agent.models import ModelUnavailable, OllamaModel, load_model
from code2board.ingest.firmware_scan import scan_firmware
from code2board.ingest.ioc_parser import parse_ioc
from code2board.kb.loader import load_mcu
from code2board.synth.plan import plan_from_decisions

CASES = Path(__file__).resolve().parents[1] / "cases"


def example(n):
    base = CASES / f"case{n}_ioc"
    return base / f"case{n}.ioc", base / "firmware", Decisions.load(base / "decisions.sample.json")


def fixture_reply(n):
    ioc, fw, sample = example(n)
    groups = endpoints(parse_ioc(ioc), scan_firmware(fw))
    reply = {}
    for key, group in groups.items():
        m = next(m for m in sample.intent if m.pins == group.pins and m.address == group.address)
        reply[key] = dict(module_type=m.module_type, confidence=0.9, rationale="依据源码和端口标签")
    return reply


@pytest.mark.parametrize("number", [1, 2, 3])
def test_endpoint_coverage_including_shared_devices_and_tx_only(number):
    ioc, fw, sample = example(number)
    ir, clues = parse_ioc(ioc), scan_firmware(fw)
    groups = endpoints(ir, clues)
    assert len(groups) == len(sample.intent)
    prompt, schema = request(groups)
    assert set(schema["required"]) == set(groups)
    assert all("unknown" in g.choices for g in groups.values())
    assert all(pin in prompt for g in groups.values() for pin in g.pins.values())
    assert not validate(ir, materialize(groups, fixture_reply(number)), clues)
    if number == 3:
        assert any(g.bus == "USART2" and g.pins == {"TX": "PA2"} for g in groups.values())
    with pytest.raises(ValueError):
        materialize(groups, {})


def test_ollama_local_only_schema_retry_and_inputs(monkeypatch, tmp_path):
    ioc, fw, _ = example(1)
    shutil.copytree(fw, tmp_path / "src")
    fw = tmp_path / "src"
    monkeypatch.setenv("C2B_MODEL_OLLAMA", "unit-test:1")
    model = load_model("ollama")
    calls = []

    def serve(endpoint, payload=None):
        if endpoint == "tags":
            return {"models": [{"name": model.model, "digest": "sha-test"}]}
        assert endpoint == "chat"
        calls.append(payload)
        result = fixture_reply(1)
        if len(calls) == 1:
            result["E2"]["module_type"] = "sht30_i2c"
        return {"done": True, "model": model.model, "message": {"content": json.dumps(result)},
                "prompt_eval_count": 150, "eval_count": 80}

    monkeypatch.setattr(model, "_request", serve)
    result = run_intent(ioc, fw, model)
    assert result.attempts[0].issues and not result.attempts[1].issues
    assert result.attempts[-1].input_tokens == 150
    assert result.made_by[0].digest == "sha-test"
    assert "不支持地址" in calls[1]["messages"][1]["content"]
    assert calls[0]["format"]["additionalProperties"] is False
    assert calls[0]["stream"] is False
    assert str(tmp_path) not in str(calls)
    result.save(tmp_path / "sub" / "decisions.json")
    assert verify_inputs(ioc, fw, result).mcu.part.startswith("STM32F103")
    changed = result.model_copy(deep=True)
    changed.intent[-1].confidence = 0.1
    with pytest.raises(IntentError, match="决策内容已变更"):
        verify_inputs(ioc, fw, changed)
    changed.made_by.append(ModelInfo(model="test", vendor="fake", step="intent"))
    assert changed.provenance() == "fake"
    (fw / "new.h").write_text("/* changed */")
    with pytest.raises(IntentError, match="输入摘要不符"):
        verify_inputs(ioc, fw, result)


@pytest.mark.parametrize("meta", [None, {"name": "m", "digest": "abc", "remote_model": "cloud"}])
def test_never_pulls_or_calls_remote_models(monkeypatch, meta):
    m = OllamaModel("m")
    monkeypatch.setattr(m, "_request", lambda k: {"models": [meta] if meta else []})
    with pytest.raises(ModelUnavailable, match="本地权重"):
        m.complete("s", "u")


def test_address_scan_skips_comments_and_commands(tmp_path):
    (tmp_path / "main.c").write_text("""
// #define I2C_ADDR 0x40
/* ignored
   #define I2C_ADDR 0x45 */
#define REG_ADDR 0x32
#define LCD_ADDR 0x78U
#define SHT_ADDR (0x44u << 1)
cmd(I2C_ADDR, 0xAB);
""")
    refs = scan_firmware(tmp_path).i2c_addresses
    assert [(r.value_7bit, r.source) for r in refs] == [("0x3C", "main.c:6"), ("0x44", "main.c:7")]


def test_unsupported_address_and_wrong_uart_bus():
    ioc, fw, dec = example(1)
    next(m for m in dec.intent if m.module_type == "led").address = "PC13"
    next(m for m in dec.intent if m.module_type == "usb_uart_debug").bus = "USART2"
    issues = validate(parse_ioc(ioc), dec.intent, scan_firmware(fw))
    assert any("非 I2C" in s for s in issues)
    assert any("外设与引脚" in s for s in issues)


def test_conflicts_check_signal_and_bus_instead_of_template_address():
    _, _, dec = example(1)
    mcu = load_mcu("stm32f103c8")
    oled = next(m for m in dec.intent if m.module_type == "ssd1306_oled_i2c")
    second = oled.model_copy(deep=True)
    second.id = "second"
    second.address = "0x3D"
    dec.intent.append(second)
    assert plan_from_decisions(dec, mcu).ok
    second.bus, second.address = "I2C2", "0x3C"
    second.pins = {"SCL": "PB10", "SDA": "PB11"}
    assert plan_from_decisions(dec, mcu).ok
    next(m for m in dec.intent if m.module_type == "led").pins["GPIO"] = "PB6"
    assert not plan_from_decisions(dec, mcu).ok
