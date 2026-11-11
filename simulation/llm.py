"""Minimal client for the Ollama chat API (no third-party dependencies)."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

DEFAULT_HOST = "http://localhost:11434"

# Conservative decoding: deterministic, short answers, discourages repetition loops
DEFAULT_OPTIONS = {
    "temperature": 0,
    "seed": 42,
    "num_predict": 256,
    "repeat_penalty": 1.15,
}


@dataclass
class ChatReply:
    """One model turn."""

    message: dict
    seconds: float
    prompt_tokens: int = 0
    output_tokens: int = 0
    raw: dict = field(default_factory=dict, repr=False)

    @property
    def tokens_per_second(self) -> float:
        dur = self.raw.get("eval_duration", 0) / 1e9
        return self.output_tokens / dur if dur else 0.0


_THINK = re.compile(r"<think>.*?(</think>|$)", re.S)


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, model: str, host: str = DEFAULT_HOST, options: dict | None = None,
                 timeout: float = 300):
        self.model = model
        self.host = host.rstrip("/")
        self.options = {**DEFAULT_OPTIONS, **(options or {})}
        self.timeout = timeout

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> ChatReply:
        options = dict(self.options)
        if self.model.startswith("qwen3"):
            # Qwen3 reasons at length before answering. Turn that off in two ways, because older
            # Ollama versions ignore the "think" field: the API flag and Qwen's own /no_think switch.
            messages = [{**m, "content": f"{m['content']} /no_think"} if m["role"] == "system" else m
                        for m in messages]
            options["num_predict"] = max(options.get("num_predict", 0), 512)
        body = {"model": self.model, "messages": messages, "stream": False, "options": options}
        if tools:
            body["tools"] = tools
        if self.model.startswith("qwen3"):
            body["think"] = False
        req = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise OllamaError(f"Ollama returned {e.code}: {e.read().decode('utf-8', 'replace')}") from e
        except urllib.error.URLError as e:
            raise OllamaError(
                f"Cannot reach Ollama at {self.host}. Is it running? ({e.reason})") from e
        message = data.get("message", {})
        if "<think>" in message.get("content", ""):
            message = {**message, "content": _THINK.sub("", message["content"]).strip()}
        return ChatReply(
            message=message,
            seconds=time.perf_counter() - start,
            prompt_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            raw=data,
        )

    def available_models(self) -> list[str]:
        with urllib.request.urlopen(f"{self.host}/api/tags", timeout=10) as resp:
            return [m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
