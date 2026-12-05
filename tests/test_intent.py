import json
from pathlib import Path

import pytest

from code2board.agent.decisions import Decisions, ModuleDecision
from code2board.agent.intent import IntentError, infer_intent, run_intent, validate
from code2board.agent.models import FakeModel, ModelUnavailable, extract_json
from code2board.ingest.firmware_scan import scan_firmware
from code2board.ingest.ioc_parser import parse_ioc

CASE1 = Path(__file__).resolve().parents[1] / "cases" / "case1_ioc"
IOC = CASE1 / "case1.ioc"
FW = CASE1 / "firmware"

GOOD = {
    "modules": [
        {"id": "oled1", "module_type": "ssd1306_oled_i2c", "bus": "I2C1", "address": "0x3C",
         "pins": {"SCL": "PB6", "SDA": "PB7"}, "confidence": 0.95,
         "evidence": [{"source": "App/ssd1306.c:4", "quote": "#define SSD1306_I2C_ADDR (0x3C << 1)"}],
         "rationale": "SSD1306 驱动，地址 0x3C"},
        {"id": "sht1", "module_type": "sht30_i2c", "bus": "I2C1", "address": "0x44",
         "pins": {"SCL": "PB6", "SDA": "PB7"}, "confidence": 0.9,
         "evidence": [{"source": "App/sht30.c:4", "quote": "#define SHT30_I2C_ADDR (0x44 << 1)"}]},
        {"id": "led1", "module_type": "led", "pins": {"GPIO": "PC13"}, "confidence": 0.9},
        {"id": "key1", "module_type": "button", "pins": {"GPIO": "PB12"}, "confidence": 0.9},
        {"id": "dbg1", "module_type": "usb_uart_debug", "pins": {"TX": "PA9", "RX": "PA10"}, "confidence": 0.5},
    ]
}


@pytest.fixture(scope="module")
def ir():
    return parse_ioc(IOC)


@pytest.fixture(scope="module")
def clues():
    return scan_firmware(FW)


# ---------- 固件线索提取 ----------

def test_scan_finds_i2c_addresses(clues):
    found = {(c.value_7bit, c.shifted) for c in clues.i2c_addresses}
    assert ("0x3C", True) in found and ("0x44", True) in found
    # 命令字节 cmd(hi2c, 0xAE) 不能被当成地址
    assert all(c.value_7bit in {"0x3C", "0x44"} for c in clues.i2c_addresses)


def test_scan_maps_gpio_labels_and_usage(clues):
    assert clues.gpio_labels == {"LED": "PC13", "KEY": "PB12"}
    assert "TogglePin" in clues.gpio_usage["LED"][0].text
    assert "ReadPin" in clues.gpio_usage["KEY"][0].text


def test_scan_maps_hal_handles_to_peripherals(clues):
    assert "I2C1" in clues.peripheral_calls and "USART1" in clues.peripheral_calls
    assert any("ssd1306.h" == c.text for c in clues.includes)


# ---------- 规则把关 ----------

def test_validate_accepts_good_answer(ir, clues):
    modules = [ModuleDecision.model_validate(m) for m in GOOD["modules"]]
    assert validate(ir, modules, clues) == []


def test_validate_catches_missing_i2c_device_on_shared_bus(ir, clues):
    """漏掉 SHT30：PB6/PB7 仍被 OLED 解释，只有地址认领规则能发现。"""
    modules = [ModuleDecision.model_validate(m) for m in GOOD["modules"] if m["id"] != "sht1"]
    assert validate(ir, modules) == []  # 不带固件线索时确实发现不了
    issues = validate(ir, modules, clues)
    assert any("0x44" in i and "没有模块认领" in i for i in issues), issues


def test_address_normalization_accepts_lowercase(ir, clues):
    good = json.loads(json.dumps(GOOD))
    good["modules"][0]["address"] = "0x3c"
    modules = [ModuleDecision.model_validate(m) for m in good["modules"]]
    assert validate(ir, modules, clues) == []


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda g: g["modules"][2]["pins"].update(GPIO="PA0"), "PA0 在 .ioc 中未分配"),
        (lambda g: g["modules"][1].update(address="0x3C"), "地址冲突"),
        (lambda g: g["modules"].pop(3), "PB12"),
        (lambda g: g["modules"][3].update(module_type="relay"), "应为 GPIO 输出"),
        (lambda g: g["modules"][0]["pins"].update(SCL="PB7", SDA="PB6"), "不是 I2C1_SCL"),
        (lambda g: g["modules"][2].update(module_type="flux_capacitor"), "未知模块类型"),
    ],
)
def test_validate_rejects_bad_answers(ir, mutate, expected):
    bad = json.loads(json.dumps(GOOD))
    mutate(bad)
    modules = [ModuleDecision.model_validate(m) for m in bad["modules"]]
    issues = validate(ir, modules)
    assert any(expected in i for i in issues), issues


# ---------- 推断流程 ----------

def test_infer_intent_success_and_low_confidence_flag(ir, clues):
    model = FakeModel(["好的：\n```json\n" + json.dumps(GOOD, ensure_ascii=False) + "\n```"])
    d = infer_intent(ir, clues, model, input_digest="x")
    assert [m.id for m in d.intent] == ["dbg1", "key1", "led1", "oled1", "sht1"]
    assert next(m for m in d.intent if m.id == "dbg1").needs_confirmation is True
    assert d.made_by[0].vendor == "fake" and d.made_by[0].step == "intent"
    # 提示词里确实带上了源码证据
    assert "App/ssd1306.c" in model.calls[0][1]


def test_infer_intent_retries_with_issues_then_succeeds(ir, clues):
    bad = json.loads(json.dumps(GOOD))
    bad["modules"].pop(3)  # 漏掉按键
    model = FakeModel([json.dumps(bad), json.dumps(GOOD)])
    d = infer_intent(ir, clues, model, input_digest="x")
    assert len(d.intent) == 5
    assert "PB12" in model.calls[1][1]  # 第二次提示里带上了问题清单


def test_infer_intent_rejects_answer_missing_sht30(ir, clues):
    """2026-12-04 的假模型端到端样例正是漏了 SHT30，现在必须被打回。"""
    missing = json.loads(json.dumps(GOOD))
    missing["modules"] = [m for m in missing["modules"] if m["id"] != "sht1"]
    model = FakeModel([json.dumps(missing), json.dumps(missing)])
    with pytest.raises(IntentError) as e:
        infer_intent(ir, clues, model, input_digest="x")
    assert any("0x44" in i for i in e.value.issues)
    assert "0x44" in model.calls[1][1]


def test_infer_intent_gives_up_after_max_attempts(ir, clues):
    model = FakeModel(["不是 JSON", "还是不是"])
    with pytest.raises(IntentError):
        infer_intent(ir, clues, model, input_digest="x")


def test_no_model_stops_instead_of_defaulting(ir, clues):
    with pytest.raises(ModelUnavailable):
        infer_intent(ir, clues, None, input_digest="x")


# ---------- 决策文件可复现 ----------

def test_decisions_roundtrip_and_digest_is_stable(tmp_path):
    d1 = run_intent(IOC, FW, FakeModel([json.dumps(GOOD)]))
    d2 = run_intent(IOC, FW, FakeModel([json.dumps(GOOD)]))
    assert d1.input_digest == d2.input_digest
    assert d1.content_digest() == d2.content_digest()  # 时间戳不同也不影响
    path = tmp_path / "decisions.json"
    d1.save(path)
    assert Decisions.load(path).content_digest() == d1.content_digest()


def test_extract_json_variants():
    assert extract_json('前言 {"a": 1} 后记') == {"a": 1}
    assert extract_json('```json\n{"a": [1, 2]}\n```') == {"a": [1, 2]}
    with pytest.raises(ValueError):
        extract_json("没有对象")
