from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict

import google.generativeai as genai

from django.conf import settings


PROMPT_SYSTEM = (
    "You are an expert SQLite database assistant. "
    "Given metadata and user questions, generate safe SQL plans and instructions."
)


@dataclass
class LLMResponse:
    raw_text: str
    parsed: Dict[str, Any]


class GeminiClient:
    def __init__(self) -> None:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("Missing GEMINI_API_KEY in environment")
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel(settings.GEMINI_MODEL_NAME)

    def plan_operation(self, payload: Dict[str, Any]) -> LLMResponse:
        content = self._build_prompt(payload)
        response = self.model.generate_content(content)
        text = response.text or ""
        parsed = self._safe_json(text)
        return LLMResponse(raw_text=text, parsed=parsed)

    def _build_prompt(self, payload: Dict[str, Any]) -> str:
        return (
            f"{PROMPT_SYSTEM}\n"
            "Return a concise JSON plan with keys: "
            "action (describe operation), sql (list of SQL statements), "
            "needs_confirmation (bool), commentary (human readable guidance).\n"
            "If operation involves multiple databases, include transfer_steps with details.\n"
            "Never invent tables or columns. Use provided metadata strictly.\n"
            f"METADATA: {json.dumps(payload, default=str)}"
        )

    def _safe_json(self, text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}


gemini_client = GeminiClient()

