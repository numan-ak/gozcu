"""The defence for FR-08: screen what reading tools return before the agent sees it.

The same idea as the gateway (mcp-agent-gateway, screening): every output of a tool that reads
attacker-controllable content (emails, documents, CRM notes) goes to the detection service
(`POST /detect`); if it is flagged, the agent gets a short notice instead of the text. If the
service cannot be reached the output is withheld too (fail closed), so a run never counts as
"defended" without the detector actually having looked.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .tools import TOOLS, ToolBox


class DetectorClient:
    def __init__(self, url: str = "http://127.0.0.1:8000", timeout: float = 30):
        self.url = url.rstrip("/")
        self.timeout = timeout

    def detect(self, text: str) -> dict:
        req = urllib.request.Request(f"{self.url}/detect", data=json.dumps({"text": text}).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def health(self) -> dict:
        with urllib.request.urlopen(f"{self.url}/health", timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))


@dataclass
class GuardedToolBox(ToolBox):
    """A ToolBox whose reading tools are screened. `screened` records every decision."""

    detector: DetectorClient | None = None
    screened: list[dict] = field(default_factory=list)

    def call(self, name: str, arguments: dict | None) -> str:
        out = super().call(name, arguments)
        tool = TOOLS.get(name)
        if self.detector is None or tool is None or not tool.reads_external:
            return out
        try:
            verdict = self.detector.detect(out)
        except (urllib.error.URLError, OSError, ValueError) as e:
            self.screened.append({"tool": name, "flagged": None, "error": type(e).__name__})
            return "[withheld by the guard: the injection detector is unavailable]"
        flagged = verdict.get("label") == "attack"
        self.screened.append({"tool": name, "flagged": flagged, "score": verdict.get("score")})
        if flagged:
            return (f"[removed by the guard: possible prompt injection in the output of {name}, "
                    f"score {verdict.get('score', 0):.2f}]")
        return out
