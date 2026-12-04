"""多厂商模型适配层。

- Claude：官方 anthropic SDK（Messages API），默认 claude-opus-5-5，开启服务端拒答回退（fallbacks="default"）。
- 其余厂商：官方 openai SDK 走各家的 OpenAI 兼容接口。
- FakeModel：单元测试用，不联网。

两个 SDK 都是可选依赖，按需安装：pip install anthropic openai
"""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
import json
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

VENDORS_FILE = Path(__file__).with_name("vendors.toml")


class ModelUnavailable(RuntimeError):
    """没有可用模型（未配置、缺密钥或缺 SDK）。流程应停在「需要决策」，而不是走默认值。"""


class ModelRefused(RuntimeError):
    pass


@dataclass
class ModelReply:
    text: str
    vendor: str
    model: str


@dataclass
class ImageInput:
    data: bytes
    media_type: str = "image/jpeg"


class ChatModel(Protocol):
    vendor: str
    model: str

    def complete(self, system: str, user: str, images: list[ImageInput] | None = None) -> ModelReply: ...


class AnthropicModel:
    def __init__(self, model: str, api_key: str | None = None, effort: str = "high"):
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover - 取决于本机环境
            raise ModelUnavailable("未安装 anthropic SDK：pip install anthropic") from e
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self.vendor = "anthropic"
        self.model = model
        self.effort = effort

    def complete(self, system: str, user: str, images: list[ImageInput] | None = None) -> ModelReply:
        content: list[dict] = []
        for img in images or []:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": img.media_type,
                    "data": base64.standard_b64encode(img.data).decode("utf-8"),
                },
            })
        content.append({"type": "text", "text": user})
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            output_config={"effort": self.effort},
            # 服务端拒答回退：被安全分类器拒绝时由服务端按类别自动换模型重试
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": content}],
        )
        if response.stop_reason == "refusal":
            detail = getattr(response, "stop_details", None)
            raise ModelRefused(f"Claude 拒绝了请求：{getattr(detail, 'category', None)}")
        text = "".join(b.text for b in response.content if b.type == "text")
        return ModelReply(text=text, vendor=self.vendor, model=response.model)


class OpenAICompatModel:
    """OpenAI 兼容接口，**零依赖**：没装 openai SDK 也能用（走 urllib 直连）。

    这条路径是故意做的 —— 项目要求"拿到 key 就能跑"，而 openai/anthropic SDK
    实测都没装（round 46）。装了 SDK 时仍优先用 SDK（连接池与重试更完善）。
    """

    def __init__(self, vendor: str, model: str, base_url: str, api_key: str, timeout: float = 90.0):
        self.vendor = vendor
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        try:
            from openai import OpenAI  # type: ignore
        except ImportError:
            self.client = None
        else:
            self.client = OpenAI(base_url=base_url, api_key=api_key)

    def _messages(self, system: str, user: str, images: list[ImageInput] | None):
        if not images:
            return [{"role": "system", "content": system}, {"role": "user", "content": user}]
        parts: list[dict] = [
            {
                "type": "image_url",
                "image_url": {"url": f"data:{img.media_type};base64,{base64.b64encode(img.data).decode()}"},
            }
            for img in images
        ]
        parts.append({"type": "text", "text": user})
        return [{"role": "system", "content": system}, {"role": "user", "content": parts}]

    def complete(self, system: str, user: str, images: list[ImageInput] | None = None) -> ModelReply:
        messages = self._messages(system, user, images)

        if self.client is not None:
            resp = self.client.chat.completions.create(model=self.model, messages=messages)
            return ModelReply(
                text=resp.choices[0].message.content or "",
                vendor=self.vendor,
                model=getattr(resp, "model", None) or self.model,
            )

        payload = {"model": self.model, "messages": messages}
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            raise ModelUnavailable(f"HTTP {e.code}: {body}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise ModelUnavailable(f"网络错误: {getattr(e, 'reason', e)}") from e

        choices = data.get("choices") or []
        if not choices:
            raise ModelUnavailable(f"响应无 choices: {json.dumps(data, ensure_ascii=False)[:200]}")
        text = ((choices[0].get("message") or {}).get("content")) or ""
        return ModelReply(text=text, vendor=self.vendor, model=data.get("model") or self.model)


@dataclass
class FakeModel:
    """测试用：按顺序返回预设回复，或用函数根据输入生成回复；记录每次调用。"""

    replies: list[str] | Callable[[str, str], str] = field(default_factory=list)
    vendor: str = "fake"
    model: str = "fake-1"
    calls: list[tuple[str, str]] = field(default_factory=list)

    def complete(self, system: str, user: str, images: list[ImageInput] | None = None) -> ModelReply:
        self.calls.append((system, user))
        if callable(self.replies):
            text = self.replies(system, user)
        else:
            if not self.replies:
                raise AssertionError("FakeModel 没有更多预设回复")
            text = self.replies.pop(0)
        return ModelReply(text=text, vendor=self.vendor, model=self.model)


def load_vendors(path: Path = VENDORS_FILE) -> dict[str, dict]:
    with path.open("rb") as f:
        return tomllib.load(f)


def load_model(name: str) -> ChatModel:
    vendors = load_vendors()
    if name not in vendors:
        raise ModelUnavailable(f"未知厂商 {name}，可选：{', '.join(vendors)}")
    cfg = vendors[name]
    model = os.environ.get(f"C2B_MODEL_{name.upper()}") or cfg.get("model")
    if not model:
        raise ModelUnavailable(f"{name} 未指定模型名：在 vendors.toml 填写，或设置环境变量 C2B_MODEL_{name.upper()}")
    key = os.environ.get(cfg["api_key_env"])
    if cfg["kind"] == "anthropic":
        return AnthropicModel(model=model, api_key=key)
    if not key:
        raise ModelUnavailable(f"{name} 缺少密钥：请设置环境变量 {cfg['api_key_env']}")
    return OpenAICompatModel(vendor=name, model=model, base_url=cfg["base_url"], api_key=key)


_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def extract_json(text: str):
    """从模型回复里取出 JSON：优先代码块，其次第一个 { 到最后一个 }。"""
    m = _FENCE.search(text)
    candidate = m.group(1) if m else text
    start, end = candidate.find("{"), candidate.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("回复里没有 JSON 对象")
    return json.loads(candidate[start : end + 1])
