"""JSON chat client for the direct and refinement controllers.

The provider that actually returns parseable JSON is recorded. An OpenAI
failure must not be described as an OpenAI decision, and an OpenAI model
name is not sent to the local Ollama server.
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import List, Optional

import requests

from backend.app.schemas import ResourceUsage

logger = logging.getLogger(__name__)


class LLMJsonClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        ollama_url: Optional[str] = None,
    ):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.openai_model = model_name or "gpt-4o-mini"
        self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2:latest")
        if not self.api_key and model_name:
            self.ollama_model = model_name
        self.ollama_url = ollama_url or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.last_model: Optional[str] = None
        self.last_provider: Optional[str] = None

    def complete_json(self, messages: List[dict], usage: ResourceUsage) -> Optional[dict]:
        self.last_model = None
        self.last_provider = None
        if self.api_key:
            parsed = self._openai(messages, usage)
            if parsed is not None:
                return parsed
        return self._ollama(messages, usage)

    def _openai(self, messages: List[dict], usage: ResourceUsage) -> Optional[dict]:
        t0 = time.perf_counter()
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": self.openai_model,
                "messages": messages,
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
            }
            res = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=25,
            )
            latency = (time.perf_counter() - t0) * 1000.0
            if res.status_code != 200:
                return None
            body = res.json()
            content = body["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            token_usage = body.get("usage", {})
            prompt_tokens = token_usage.get("prompt_tokens", 0)
            completion_tokens = token_usage.get("completion_tokens", 0)
            usage.model_calls += 1
            usage.prompt_tokens += prompt_tokens
            usage.completion_tokens += completion_tokens
            usage.total_tokens += prompt_tokens + completion_tokens
            usage.model_latency_ms += latency
            usage.estimated_cost_usd += (prompt_tokens * 0.00000015 + completion_tokens * 0.00000060)
            self.last_model = self.openai_model
            self.last_provider = "openai"
            return parsed
        except Exception as exc:
            logger.warning("OpenAI call failed: %s", exc)
            return None

    def _ollama(self, messages: List[dict], usage: ResourceUsage) -> Optional[dict]:
        t0 = time.perf_counter()
        try:
            payload = {
                "model": self.ollama_model,
                "messages": messages,
                "format": "json",
                "stream": False,
            }
            res = requests.post(f"{self.ollama_url}/api/chat", json=payload, timeout=30)
            latency = (time.perf_counter() - t0) * 1000.0
            if res.status_code != 200:
                return None
            data = res.json()
            content = data.get("message", {}).get("content", "{}")
            parsed = json.loads(content)
            prompt_tokens = data.get("prompt_eval_count", 0)
            completion_tokens = data.get("eval_count", 0)
            usage.model_calls += 1
            usage.prompt_tokens += prompt_tokens
            usage.completion_tokens += completion_tokens
            usage.total_tokens += prompt_tokens + completion_tokens
            usage.model_latency_ms += latency
            self.last_model = self.ollama_model
            self.last_provider = "ollama"
            return parsed
        except Exception as exc:
            logger.debug("Ollama call failed: %s", exc)
            return None
