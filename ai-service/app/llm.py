"""Minimal client for an OpenAI-compatible chat endpoint that returns JSON."""
import json
import re

import httpx

from . import config


class LLMError(RuntimeError):
    pass


def ready() -> bool:
    return bool(config.LLM_API_KEY)


def ask_json(system: str, user: str, max_tokens: int = 1200) -> dict:
    body = {"model": config.LLM_MODEL, "max_tokens": max_tokens, "temperature": 0.2, "stream": False,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if "deepseek" in config.LLM_BASE_URL:
        body["thinking"] = {"type": "disabled"}  # on by default, too slow for a spoken conversation
    problem = ""
    for _ in range(2):  # JSON mode can occasionally return blank content
        try:
            reply = httpx.post(f"{config.LLM_BASE_URL}/chat/completions", json=body, timeout=60,
                               headers={"Authorization": f"Bearer {config.LLM_API_KEY}"})
            reply.raise_for_status()
            content = reply.json()["choices"][0]["message"]["content"] or ""
            result = json.loads(re.sub(r"^```(?:json)?|```$", "", content.strip()))
            if isinstance(result, dict):
                return result
            problem = "the reply was not a JSON object"
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"{exc.response.status_code}: {exc.response.text[:300]}") from exc
        except httpx.HTTPError as exc:
            raise LLMError(repr(exc)) from exc
        except (ValueError, KeyError, IndexError) as exc:
            problem = repr(exc)
    raise LLMError(f"The language model did not return valid JSON: {problem}")
