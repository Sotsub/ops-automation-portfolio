"""Model adapters for the evaluation. Only local Bluefield tools are configured."""

import json

import httpx
from pydantic import SecretStr

from assistant.llm import GeminiClient, LLMError, ToolCall, Turn
from shared.config import Settings

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
CALL_TIMEOUT = 30.0


class EvaluationSettings(Settings):
    groq_api_key: SecretStr | None = None


class GroqClient:
    def __init__(self, model, key, *, transport=None):
        self.model = model
        self.http = httpx.Client(
            headers={"Authorization": f"Bearer {key}"},
            timeout=CALL_TIMEOUT,
            transport=transport,
        )

    def close(self):
        self.http.close()

    def user_message(self, text):
        return {"role": "user", "content": text}

    def tool_results_message(self, calls, results):
        return [
            {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)}
            for call, result in zip(calls, results, strict=True)
        ]

    def generate(self, system, messages, tools, allow_tools=True):
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                *(
                    message
                    for part in messages
                    for message in (part if isinstance(part, list) else [part])
                ),
            ],
        }
        if tools:
            body.update(
                tools=[{"type": "function", "function": tool} for tool in tools],
                tool_choice="auto" if allow_tools else "none",
                parallel_tool_calls=False,
            )
        try:
            response = self.http.post(GROQ_URL, json=body)
            response.raise_for_status()
            payload = response.json()
            message = payload["choices"][0]["message"]
            calls = [
                ToolCall(
                    call["function"]["name"],
                    json.loads(call["function"]["arguments"]),
                    call["id"],
                )
                for call in message.get("tool_calls") or []
            ]
            content = {
                key: message[key] for key in ("role", "content", "tool_calls") if key in message
            }
            usage = payload.get("usage") or {}
            return Turn(
                message.get("content") or "",
                calls,
                content,
                {
                    target: usage[source]
                    for source, target in (
                        ("prompt_tokens", "promptTokenCount"),
                        ("completion_tokens", "candidatesTokenCount"),
                        ("total_tokens", "totalTokenCount"),
                    )
                    if source in usage
                },
            )
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"Groq HTTP {exc.response.status_code}") from exc
        except (httpx.TransportError, IndexError, KeyError, TypeError, ValueError) as exc:
            raise LLMError(f"Groq response failed ({type(exc).__name__})") from exc


def client_for(candidate, settings):
    provider = candidate["provider"]
    if provider == "gemini":
        if settings.ai_provider != "gemini" or not settings.ai_api_key:
            return None
        return GeminiClient(
            candidate["model"],
            settings.ai_api_key.get_secret_value(),
            retries=1,
            timeout=CALL_TIMEOUT,
        )
    if provider == "groq":
        if not settings.groq_api_key:
            return None
        return GroqClient(candidate["model"], settings.groq_api_key.get_secret_value())
    raise ValueError(f"Unsupported candidate provider {provider}")
