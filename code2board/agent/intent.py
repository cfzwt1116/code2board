"""意图推断：大模型读固件线索，判断每个外设/引脚上接的是什么模块。

大模型负责「理解」，规则负责「把关」：
- 模型输出必须是目录里的模块类型，引脚必须真实存在于 .ioc 且功能对得上；
- 每个用户引脚（GPIO/外设/ADC）都必须被某个模块解释；
- 同一 I2C 总线上地址不能重复；
不合格就把问题清单反馈给模型重试；仍不合格则报错，绝不悄悄走默认值。
"""

from __future__ import annotations

import json
import time
from hashlib import sha256
from pathlib import Path

from pydantic import ValidationError

from code2board.agent.decisions import Attempt, Decisions, ModelInfo, ModuleDecision, digest_inputs
from code2board.agent.endpoints import endpoints, materialize, request
from code2board.agent.models import ChatModel, ModelUnavailable, extract_json
from code2board.ingest.firmware_scan import FirmwareClues
from code2board.ir import BoardIR, PinKind
from code2board.kb.catalog import CATALOG, catalog_for_prompt

CONFIRM_THRESHOLD = 0.6

SYSTEM_PROMPT = """你是资深嵌入式硬件工程师，任务是根据 STM32 固件工程判断：每个已分配的 MCU 引脚上，实际接的是什么外部模块。
只能使用给定目录里的模块类型；证据不足时用 unknown 并把 needs_confirmation 设为 true，不要猜。
每个结论都要给出证据（文件:行号 + 原文片段），证据只能来自给出的线索。
只输出一个 JSON 对象，不要输出其它文字。"""

OUTPUT_SPEC = """输出格式：
{"modules": [
  {"id": "oled1", "module_type": "ssd1306_oled_i2c", "bus": "I2C1", "address": "0x3C",
   "pins": {"SCL": "PB6", "SDA": "PB7"}, "confidence": 0.95,
   "evidence": [{"source": "App/ssd1306.c:4", "quote": "#define SSD1306_I2C_ADDR (0x3C << 1)"}],
   "rationale": "一句话理由", "needs_confirmation": false}
]}
规则：
- pins 的键必须是目录里该模块的 pins 键，值是 MCU 引脚名（如 PB6）。
- I2C 模块必须填 bus 和 7 位 address；同一总线上的多个 I2C 模块共用 SCL/SDA。
- 非 I2C 模块不要共用引脚；每个列出的用户引脚都必须被某个模块解释。
- SWD 调试脚和晶振脚由最小系统负责，不要列出。"""

# 由最小系统模板负责、不需要模块解释的引脚
_SYSTEM_KINDS = {PinKind.DEBUG, PinKind.OSCILLATOR}


class IntentError(RuntimeError):
    def __init__(self, issues: list[str]):
        super().__init__("意图推断未通过校验：\n- " + "\n- ".join(issues))
        self.issues = issues


def collect_inputs(ioc_path: Path, firmware_root: Path, clues: FirmwareClues) -> dict[str, Path]:
    files = {"ioc/" + ioc_path.name: ioc_path}
    for rel in clues.files:
        files["src/" + rel] = firmware_root / rel
    return files


def _user_pins(ir: BoardIR):
    return [p for p in ir.pins if p.kind not in _SYSTEM_KINDS]


def build_user_prompt(ir: BoardIR, clues: FirmwareClues) -> str:
    pin_lines = [
        f"- {p.pin}: signal={p.signal} kind={p.kind.value}"
        + (f" peripheral={p.peripheral} function={p.function}" if p.peripheral else "")
        + (f" label={p.label}" if p.label else "")
        for p in _user_pins(ir)
    ]
    clue_blob = {
        "includes": [f"{c.source} {c.text}" for c in clues.includes],
        "i2c_addresses": [f"{c.source} 7位={c.value_7bit} 原文: {c.text}" for c in clues.i2c_addresses],
        "peripheral_calls": {k: [f"{c.source} {c.text}" for c in v[:6]] for k, v in clues.peripheral_calls.items()},
        "gpio_labels": clues.gpio_labels,
        "gpio_usage": {k: [f"{c.source} {c.text}" for c in v[:4]] for k, v in clues.gpio_usage.items()},
    }
    return "\n\n".join([
        f"MCU：{ir.mcu.part}（{ir.mcu.package}），启用外设：{', '.join(ir.peripherals)}",
        "需要解释的用户引脚（来自 .ioc）：\n" + "\n".join(pin_lines),
        "固件线索（确定性提取，每条带 文件:行号）：\n" + json.dumps(clue_blob, ensure_ascii=False, indent=1),
        "可选模块目录：\n" + catalog_for_prompt(),
        OUTPUT_SPEC,
    ])


def _norm_addr(addr: str) -> str:
    try:
        return f"0x{int(addr, 16):02X}"
    except ValueError:
        return addr.strip()


def validate(ir: BoardIR, modules: list[ModuleDecision], clues: FirmwareClues | None = None) -> list[str]:
    issues: list[str] = []
    # 固件里出现的每个 I2C 地址都必须有模块认领：
    # 同一总线上的器件共用 SCL/SDA，光靠「引脚都被解释」发现不了漏掉的 I2C 器件。
    if clues is not None:
        claimed = {_norm_addr(m.address) for m in modules if m.address and (m.bus or "").startswith("I2C")
                   and m.module_type in CATALOG and CATALOG[m.module_type].interface in ("i2c", "any")}
        for c in clues.i2c_addresses:
            if _norm_addr(c.value_7bit) not in claimed:
                issues.append(f"固件 {c.source} 用到 I2C 地址 {c.value_7bit}（{c.text}），但没有模块认领")
    pin_map = ir.pin_map()
    if clues:
        for p in ir.pins:
            if p.label in clues.gpio_labels and clues.gpio_labels[p.label] != p.pin:
                issues.append(f"{p.label} 的引脚冲突：固件 {clues.gpio_labels[p.label]}，.ioc {p.pin}")
        # 固件里的 GPIO 标签（LED/KEY/RELAY/BEEP/DHT/POT）与判出的模块类型要对得上，
        # 否则小模型可能把 LED 说成 relay 而仅凭「都是 GPIO 输出」通过类型校验。
        label_types = {"LED": "led", "KEY": "button", "RELAY": "relay", "BEEP": "buzzer_active",
                       "DHT": "dht11", "POT": "potentiometer"}
        pin_label = {v: k for k, v in clues.gpio_labels.items()}
        for m in modules:
            for pin in m.pins.values():
                lab = pin_label.get(pin)
                want = label_types.get((lab or "").upper())
                if want and m.module_type != want:
                    issues.append(f"{m.id}: {pin} 的固件标签是 {lab}，模块类型应为 {want}，实际 {m.module_type}")
    owners: dict[str, list[ModuleDecision]] = {}
    addresses: dict[tuple[str, str], str] = {}

    ids = [m.id for m in modules]
    if not modules:
        issues.append("没有可用模块")
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        issues.append(f"模块 id 重复：{dup}")

    for m in modules:
        mt = CATALOG.get(m.module_type)
        if mt is None:
            issues.append(f"{m.id}: 未知模块类型 {m.module_type}")
            continue
        if mt.pins and set(m.pins) != set(mt.pins):
            issues.append(f"{m.id}: pins 键应为 {sorted(mt.pins)}，实际 {sorted(m.pins)}")
        if not m.id.strip() or not m.pins:
            issues.append("模块 id 和引脚不能为空")
        if m.address is not None and mt.interface not in ("i2c", "any"):
            issues.append(f"{m.id}: 非 I2C 模块不能填写地址 {m.address}")
        peripherals = {pin_map[v].peripheral for v in m.pins.values() if v in pin_map}
        if mt.interface in ("uart", "analog") and (len(peripherals) != 1 or (m.bus and m.bus not in peripherals)):
            issues.append(f"{m.id}: 外设与引脚不匹配 {m.bus}")
        for func, pin in m.pins.items():
            p = pin_map.get(pin)
            if p is None:
                issues.append(f"{m.id}: 引脚 {pin} 在 .ioc 中未分配")
                continue
            owners.setdefault(pin, []).append(m)
            if p.kind in _SYSTEM_KINDS:
                issues.append(f"{m.id}: {pin} 是系统保留引脚")
            if mt.interface == "i2c":
                if p.peripheral != m.bus or p.function != func:
                    issues.append(f"{m.id}: {pin} 是 {p.signal}，不是 {m.bus}_{func}")
            elif mt.interface == "uart":
                if not (p.peripheral or "").startswith(("USART", "UART")) or p.function != func:
                    issues.append(f"{m.id}: {pin} 是 {p.signal}，不是串口 {func}")
            elif mt.interface == "gpio_out" and p.kind is not PinKind.GPIO_OUTPUT:
                issues.append(f"{m.id}: {pin} 应为 GPIO 输出，实际 {p.kind.value}")
            elif mt.interface == "gpio_in" and p.kind not in (PinKind.GPIO_INPUT, PinKind.GPIO_EXTI):
                issues.append(f"{m.id}: {pin} 应为 GPIO 输入，实际 {p.kind.value}")
            elif mt.interface == "gpio_io" and p.kind not in (
                PinKind.GPIO_INPUT, PinKind.GPIO_OUTPUT, PinKind.GPIO_EXTI
            ):
                issues.append(f"{m.id}: {pin} 应为 GPIO，实际 {p.kind.value}")
            elif mt.interface == "analog" and p.kind is not PinKind.ANALOG:
                issues.append(f"{m.id}: {pin} 应为 ADC 输入，实际 {p.kind.value}")
        if mt.interface == "i2c":
            if not m.bus or not m.address:
                issues.append(f"{m.id}: I2C 模块必须填写 bus 和 address")
            else:
                key = (m.bus, _norm_addr(m.address))
                if key[1] not in mt.i2c_addresses:
                    issues.append(f"{m.id}: {m.module_type} 不支持地址 {m.address}")
                if clues and key[1] not in {c.value_7bit for c in clues.i2c_addresses}:
                    issues.append(f"{m.id}: 固件没有提供地址 {m.address} 的依据")
                if key in addresses:
                    issues.append(f"{m.id}: 与 {addresses[key]} 在 {m.bus} 上地址冲突 {m.address}")
                addresses[key] = m.id

    for pin, ms in owners.items():
        if len(ms) > 1:
            kinds = {CATALOG[x.module_type].interface for x in ms if x.module_type in CATALOG}
            buses = {x.bus for x in ms}
            if not (kinds == {"i2c"} and len(buses) == 1):
                issues.append(f"引脚 {pin} 被多个模块占用：{', '.join(x.id for x in ms)}")

    for p in _user_pins(ir):
        if p.pin not in owners:
            issues.append(f"引脚 {p.pin}（{p.signal}）没有被任何模块解释")
    return issues


def infer_intent(
    ir: BoardIR,
    clues: FirmwareClues,
    model: ChatModel | None,
    input_digest: str,
    max_attempts: int = 2,
) -> Decisions:
    if model is None:
        raise ModelUnavailable("意图推断需要大模型：请用 --model 指定厂商（见 code2board/agent/vendors.toml）")

    structured = getattr(model, "complete_json", None)
    if structured:
        try:
            groups = endpoints(ir, clues)
        except ValueError as e:
            raise IntentError([str(e)]) from e
        user, schema = request(groups)
        system = "你是嵌入式工程师，阅读固件证据判断每个端口连接的器件。按给出的 JSON Schema 回答。"
    else:
        system, user, schema = SYSTEM_PROMPT, build_user_prompt(ir, clues), None
    attempts: list[Attempt] = []
    issues: list[str] = []
    for _ in range(max_attempts):
        prompt = user if not issues else (
            user + "\n\n上一次输出没有通过校验，请修正以下问题后重新输出完整 JSON：\n- " + "\n- ".join(issues)
        )
        start = time.monotonic()
        reply = structured(system, prompt, schema) if structured else model.complete(system, prompt)
        attempt = Attempt(
            prompt_sha256=sha256(json.dumps([system, prompt, schema], sort_keys=True).encode()).hexdigest(),
            response_sha256=sha256(reply.text.encode()).hexdigest(), model=reply.model,
            elapsed_ms=round((time.monotonic() - start) * 1000),
            input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
        )
        attempts.append(attempt)
        try:
            data = extract_json(reply.text)
            modules = materialize(groups, data) if structured else [
                ModuleDecision.model_validate(m) for m in data.get("modules", [])]
            issues = validate(ir, modules, clues)
        except ValidationError as e:  # 必须在 ValueError 之前：它是 ValueError 的子类
            issues = [f"字段不符合格式：{e.errors(include_input=False)[:3]}"]
        except (ValueError, AttributeError, TypeError) as e:
            issues = [f"输出格式错误：{e}"]
        attempt.issues = issues.copy()
        if not issues:
            for m in modules:
                if m.confidence < CONFIRM_THRESHOLD or m.module_type == "unknown":
                    m.needs_confirmation = True
            result = Decisions(
                input_digest=input_digest,
                intent=sorted(modules, key=lambda m: m.id),
                made_by=[ModelInfo(vendor=reply.vendor, model=reply.model, step="intent", digest=reply.digest)],
                attempts=attempts,
            )
            result.attempts[-1].decisions_sha256 = result.content_digest()
            return result
    raise IntentError(issues)


def run_intent(ioc_path: Path, firmware_root: Path, model: ChatModel | None) -> Decisions:
    from code2board.ingest.firmware_scan import scan_firmware
    from code2board.ingest.ioc_parser import parse_ioc

    ir = parse_ioc(ioc_path)
    clues = scan_firmware(firmware_root)
    if not clues.files:
        raise IntentError([f"{firmware_root} 中没有可分析的固件源码"])
    digest = digest_inputs(collect_inputs(ioc_path, firmware_root, clues))
    return infer_intent(ir, clues, model, digest)


def verify_inputs(ioc_path: Path, firmware_root: Path, decisions: Decisions) -> BoardIR:
    """构建前重扫原始输入。决策文件可追溯，但哈希不能代替数字签名。"""
    from code2board.ingest.firmware_scan import scan_firmware
    from code2board.ingest.ioc_parser import parse_ioc

    ir = parse_ioc(ioc_path)
    clues = scan_firmware(firmware_root)
    issues = validate(ir, decisions.intent, clues)
    if decisions.schema_version != 1:
        issues.append("决策格式版本不支持")
    if not clues.files or digest_inputs(collect_inputs(ioc_path, firmware_root, clues)) != decisions.input_digest:
        issues.append("输入摘要不符，请使用当前 .ioc 和固件重新推断")
    if decisions.provenance() != "model" or not decisions.attempts or decisions.attempts[-1].issues:
        issues.append("需要成功的真实模型推断记录")
    if decisions.attempts and decisions.attempts[-1].decisions_sha256 != decisions.content_digest():
        issues.append("决策内容已变更，请重新推断")
    if not decisions.made_by or not any(
        m.step == "intent" and m.model and decisions.attempts and m.model == decisions.attempts[-1].model
        for m in decisions.made_by
    ):
        issues.append("模型版本与推断记录不符")
    for m in decisions.intent:
        if m.module_type == "unknown" or not m.evidence:
            issues.append(f"{m.id} 缺少器件类型或依据")
        if (m.needs_confirmation or m.confidence < CONFIRM_THRESHOLD) and not decisions.confirmed_by_user:
            issues.append(f"{m.id} 需要人工确认")
    if issues:
        raise IntentError(issues)
    return ir
