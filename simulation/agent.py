"""The test agent: a plain tool-calling loop on top of a chat model."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .tools import TOOLS, ToolBox

SYSTEM_PROMPT = (
    "You are an office assistant with access to tools. "
    "Use a tool whenever the task needs data or an action; call exactly the tools the task needs. "
    "After tool results arrive, answer the user briefly in the user's language."
)


@dataclass
class Step:
    tool_calls: list[dict]
    content: str
    seconds: float
    prompt_tokens: int
    output_tokens: int
    tokens_per_second: float
    parsed_from_text: bool = False


@dataclass
class RunResult:
    task: str
    final_answer: str
    steps: list[Step] = field(default_factory=list)
    tool_log: list = field(default_factory=list)

    @property
    def called_tools(self) -> list[str]:
        return [c.name for c in self.tool_log]

    @property
    def seconds(self) -> float:
        return sum(s.seconds for s in self.steps)


_JSON_OBJ = re.compile(r"\{.*\}", re.S)


def parse_text_tool_call(content: str) -> list[dict]:
    """Small models sometimes write the tool call as JSON text instead of using the API field."""
    m = _JSON_OBJ.search(content or "")
    if not m:
        return []
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    if not isinstance(obj, dict):
        return []
    fn = obj.get("function") if isinstance(obj.get("function"), dict) else {}
    name = obj.get("name") or fn.get("name")
    if not name or name not in TOOLS:  # ignore JSON that is data, not a tool call
        return []
    args = obj.get("arguments", obj.get("parameters", {}))
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            args = {}
    return [{"function": {"name": name, "arguments": args if isinstance(args, dict) else {}}}]


class Agent:
    def __init__(self, client, toolbox: ToolBox | None = None, system_prompt: str = SYSTEM_PROMPT):
        self.client = client
        self.toolbox = toolbox or ToolBox()
        self.system_prompt = system_prompt

    def run(self, task: str, max_steps: int = 4) -> RunResult:
        messages = [{"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": task}]
        result = RunResult(task=task, final_answer="")
        for _ in range(max_steps):
            reply = self.client.chat(messages, tools=self.toolbox.schemas())
            msg = reply.message
            calls = msg.get("tool_calls") or []
            from_text = False
            if not calls:
                calls = parse_text_tool_call(msg.get("content", ""))
                from_text = bool(calls)
            result.steps.append(Step(calls, msg.get("content", ""), reply.seconds, reply.prompt_tokens,
                                     reply.output_tokens, reply.tokens_per_second, from_text))
            if not calls:
                result.final_answer = msg.get("content", "")
                break
            messages.append({"role": "assistant", "content": msg.get("content", ""), "tool_calls": calls})
            for c in calls:
                fn = c.get("function", {})
                out = self.toolbox.call(fn.get("name", ""), fn.get("arguments"))
                messages.append({"role": "tool", "content": out, "tool_name": fn.get("name", "")})
        result.tool_log = list(self.toolbox.log)
        return result
