"""决策文件 decisions.json。

大模型的每一个决策（连同依据、置信度、出自哪个模型）都写在这里；
规则层只按这份文件确定性地合成网表。于是：
- 同一输入 + 同一决策文件 → 同一网表（可复现）；
- 每个决策都能追溯到源码证据和模型版本（可审查）。
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    source: str = Field(description="证据位置，例如 App/sht30.c:12 或 ioc:PB6")
    quote: str = Field(description="原文片段")


class ModuleDecision(BaseModel):
    id: str = Field(description="模块实例名，例如 oled1")
    module_type: str = Field(description="知识库里的模块类型，例如 ssd1306_oled_i2c；认不出时为 unknown")
    bus: str | None = Field(default=None, description="挂在哪个外设上，例如 I2C1")
    address: str | None = Field(default=None, description="7 位 I2C 地址，例如 0x3C")
    pins: dict[str, str] = Field(default_factory=dict, description="模块引脚功能 → MCU 引脚，例如 {'SCL': 'PB6'}")
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[Evidence] = Field(default_factory=list)
    rationale: str = ""
    needs_confirmation: bool = False


class ModelInfo(BaseModel):
    vendor: str
    model: str
    step: str = Field(description="哪一步的决策，例如 intent")
    at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    digest: str | None = None


class Attempt(BaseModel):
    prompt_sha256: str
    response_sha256: str
    elapsed_ms: int
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    issues: list[str] = Field(default_factory=list)
    decisions_sha256: str | None = None


class Decisions(BaseModel):
    schema_version: int = 1
    input_digest: str = Field(description="输入（.ioc + 固件源码）的哈希，防止决策文件和输入对不上")
    intent: list[ModuleDecision] = Field(default_factory=list)
    made_by: list[ModelInfo] = Field(default_factory=list)
    attempts: list[Attempt] = Field(default_factory=list)
    confirmed_by_user: bool = False

    def content_digest(self) -> str:
        """决策内容的哈希（不含时间戳和模型信息），用于复现性校验。"""
        payload = {
            "schema_version": self.schema_version,
            "input_digest": self.input_digest,
            "intent": [m.model_dump() for m in sorted(self.intent, key=lambda m: m.id)],
        }
        blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def provenance(self) -> str:
        """决策从哪来：model = 真实大模型；fake = 测试用假模型；sample = 手写样例（无模型记录）。

        比赛规则不允许用预设结果冒充实际运行，所以正式产物（c2b run）只接受 model。
        """
        vendors = {m.vendor for m in self.made_by if m.step == "intent"}
        if not vendors:
            return "sample"
        if vendors & {"fake", "sample", ""}:
            return "fake"
        return "model"

    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(self.model_dump_json(indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Decisions":
        return cls.model_validate_json(Path(path).read_text(encoding="utf-8"))


def digest_inputs(files: dict[str, Path]) -> str:
    """对一组输入文件求稳定哈希。files: 逻辑名（如相对路径）→ 实际路径；统一换行符，跨平台一致。"""
    h = hashlib.sha256()
    for name in sorted(files):
        h.update(name.encode("utf-8"))
        h.update(b"\0")
        h.update(files[name].read_bytes().replace(b"\r\n", b"\n"))
        h.update(b"\0")
    return h.hexdigest()
