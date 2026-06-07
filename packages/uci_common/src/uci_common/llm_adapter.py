"""Pluggable LLM adapters for mission advisor (Phase C)."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Any

from uci_common.mission_advisor_rules import AdvisorAction


class LLMAdapter(ABC):
    @abstractmethod
    def enhance_actions(self, actions: list[AdvisorAction], context: dict[str, Any]) -> list[AdvisorAction]:
        """Optionally re-rank or enrich advisor actions."""


class RulesOnlyAdapter(LLMAdapter):
    """Default Phase A/B — no model call."""

    def enhance_actions(self, actions: list[AdvisorAction], context: dict[str, Any]) -> list[AdvisorAction]:
        return actions


class OpenAIAdapter(LLMAdapter):
    """Optional OpenAI-compatible chat completion for suggestion narrative."""

    def __init__(self, model: str | None = None, api_key: str | None = None) -> None:
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")

    def enhance_actions(self, actions: list[AdvisorAction], context: dict[str, Any]) -> list[AdvisorAction]:
        if not self.api_key or not actions:
            return actions
        try:
            import urllib.request

            prompt = (
                "You are a CAOC advisor. For each action JSON, add a short operator-facing "
                "reason clause (one sentence). Return same JSON array with 'reason' updated.\n"
                f"Context sim_minutes={context.get('sim_minutes', 0)}\n"
                f"Actions: {json.dumps([{'rule_id': a.rule_id, 'role': a.role, 'target': a.target_entity_id, 'reason': a.reason} for a in actions])}"
            )
            body = json.dumps(
                {
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                }
            ).encode()
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=body,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode())
            text = data["choices"][0]["message"]["content"]
            # Best-effort: if model returns prose, keep original actions
            if text.strip().startswith("["):
                parsed = json.loads(text)
                for i, row in enumerate(parsed):
                    if i < len(actions) and row.get("reason"):
                        actions[i].reason = row["reason"]
        except Exception:
            pass
        return actions


def get_llm_adapter() -> LLMAdapter:
    provider = os.getenv("LLM_PROVIDER", "rules").lower()
    if provider in ("openai", "gpt"):
        return OpenAIAdapter()
    return RulesOnlyAdapter()
