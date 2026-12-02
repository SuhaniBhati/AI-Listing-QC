"""Groq API client with retry, json_validate_failed fallback, usage logging, and generic MockAIClient."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from groq import APIError, APITimeoutError, Groq, RateLimitError

from app.core.config import settings
from app.core.exceptions import GroqClientError
from app.core.logging import get_logger

logger = get_logger(__name__)

_DEFAULT_TIMEOUT = 60.0
_MAX_RETRIES = 2
_RETRY_WAIT = 5.0
_TPD_KEYWORDS = ("per day", "tokens per day", "tpd", "daily limit", "daily quota")


def _extract_usage(response: Any) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    if not usage:
        return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0}
    details = getattr(usage, "completion_tokens_details", None)
    reasoning = getattr(details, "reasoning_tokens", 0) if details else 0
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
        "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
        "total_tokens": getattr(usage, "total_tokens", 0) or 0,
        "reasoning_tokens": reasoning or 0,
    }


def _extract_retry_after(err: RateLimitError, default_wait: float) -> float:
    try:
        resp = getattr(err, "response", None)
        if resp is not None and getattr(resp, "headers", None):
            ra = resp.headers.get("retry-after") or resp.headers.get("Retry-After")
            if ra is not None:
                return max(1.0, min(float(ra), 60.0))
    except (ValueError, TypeError):
        pass
    return default_wait


class GroqClient:
    """Wrapper around Groq SDK with temperature=0, reasoning_effort='low', and failure recovery."""

    def __init__(self) -> None:
        if not settings.GROQ_API_KEY:
            raise GroqClientError(
                "GROQ_API_KEY is not set. Set MOCK_AI=true to run without a key."
            )
        self._client = Groq(api_key=settings.GROQ_API_KEY, timeout=_DEFAULT_TIMEOUT, max_retries=0)
        self._model = settings.EFFECTIVE_MODEL
        self.last_usage: dict[str, int] = {
            "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0
        }

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        tools: list[dict[str, Any]] | None = None,
        tool_executor: Any = None,
        max_steps: int = 6,
        max_wall_sec: float = 45.0,
        max_tokens: int = 8000,
    ) -> str:
        """Send a chat request: bounded tool-calling loop if tools provided, else single-shot JSON with fallback."""
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        self.last_usage = {
            "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0
        }

        models_to_try = [self._model] + [
            m for m in settings.GROQ_FALLBACK_MODELS if m != self._model
        ]

        last_err: Exception | None = None
        for model_name in models_to_try:
            if tools and tool_executor:
                try:
                    return self._run_tool_loop(
                        model_name,
                        list(messages),
                        tools,
                        tool_executor,
                        max_steps=max_steps,
                        max_wall_sec=max_wall_sec,
                        max_tokens=max_tokens,
                    )
                except _ModelNotFoundError as e:
                    logger.warning("Model '%s' unavailable: %s; trying next fallback.", model_name, e)
                    last_err = e
                    continue
                except (_RecoverableJSONFailure, GroqClientError) as e:
                    if "TPD" in str(e):
                        raise
                    logger.warning(
                        "Tool-calling loop failed on '%s' (%s); falling back to single-shot JSON.",
                        model_name, e,
                    )

            # Single-shot JSON mode with fallback without response_format
            try:
                return self._attempt_with_model(model_name, messages, use_json_mode=True)
            except _RecoverableJSONFailure as e:
                logger.warning(
                    "Model '%s' failed JSON mode (%s); retrying once WITHOUT response_format.",
                    model_name, e,
                )
                plain_messages = [
                    messages[0],
                    {
                        "role": "user",
                        "content": messages[1]["content"]
                        + "\n\nIMPORTANT: Return ONLY a single valid JSON object matching the schema. No prose.",
                    },
                ]
                try:
                    return self._attempt_with_model(model_name, plain_messages, use_json_mode=False)
                except (_RecoverableJSONFailure, GroqClientError) as e2:
                    logger.error("Model '%s' retry without response_format failed: %s", model_name, e2)
                    last_err = e2
                    continue
            except _ModelNotFoundError as e:
                logger.warning("Model '%s' unavailable: %s; trying next fallback.", model_name, e)
                last_err = e
                continue
            except GroqClientError as e:
                last_err = e
                break

        raise GroqClientError(f"All Groq attempts failed: {last_err}")

    def _run_tool_loop(
        self,
        model_name: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        tool_executor: Any,
        max_steps: int = 6,
        max_wall_sec: float = 45.0,
        max_tokens: int = 8000,
    ) -> str:
        """Bounded agent loop: up to max_steps tool turns, capped by wall time and token budget."""
        t0 = time.perf_counter()
        for step in range(max_steps):
            if time.perf_counter() - t0 >= max_wall_sec:
                logger.warning("Tool loop hit max_wall_sec=%.1fs at step %d", max_wall_sec, step)
                break
            if self.last_usage["total_tokens"] >= max_tokens:
                logger.warning("Tool loop hit token budget %d at step %d", max_tokens, step)
                break

            kwargs: dict[str, Any] = {
                "model": model_name,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
                "temperature": 0.0,
                "max_completion_tokens": 1500,
                "reasoning_effort": "low",
            }
            response = self._call_with_retries(model_name, kwargs, use_json_mode=False)
            choice = response.choices[0]
            msg = choice.message
            tool_calls = getattr(msg, "tool_calls", None) or []

            if not tool_calls:
                content = getattr(msg, "content", None) or ""
                if content.strip():
                    return content
                raise _RecoverableJSONFailure("empty_content in tool loop")

            messages.append({
                "role": "assistant",
                "content": getattr(msg, "content", None) or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            })

            for tc in tool_calls:
                fn_name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                try:
                    res = tool_executor(fn_name, args)
                    res_str = res if isinstance(res, str) else json.dumps(res, separators=(",", ":"))
                except Exception as exc:
                    res_str = json.dumps({"error": str(exc)})
                logger.info(
                    "Agent tool step %d/%d | tool=%s | args=%s | result_chars=%d",
                    step + 1, max_steps, fn_name, args, len(res_str),
                )
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": res_str[:2500],
                })

        # Finalize without tools if loop hit step/time/token limit
        final_messages = messages + [{
            "role": "user",
            "content": "Tool budget reached. Return ONLY the final valid JSON object matching the schema.",
        }]
        return self._attempt_with_model(model_name, final_messages, use_json_mode=True)

    def _call_with_retries(
        self, model_name: str, kwargs: dict[str, Any], use_json_mode: bool
    ) -> Any:
        """Execute a single completions.create call with TPD/TPM 429 and APIError handling."""
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = self._client.chat.completions.create(**kwargs)
                usage = _extract_usage(response)
                for k, v in usage.items():
                    self.last_usage[k] += v
                return response
            except RateLimitError as e:
                body_str = str(getattr(e, "body", None) or str(e)).lower()
                if any(kw in body_str for kw in _TPD_KEYWORDS):
                    logger.error("Groq TPD daily quota exceeded. Failing immediately. Body: %s", getattr(e, "body", str(e)))
                    raise GroqClientError("TPD quota exceeded") from e
                wait = min(_extract_retry_after(e, _RETRY_WAIT * (attempt + 1)), 65.0)
                if attempt < _MAX_RETRIES:
                    logger.warning(
                        "Groq 429 per-minute rate limit (attempt %d/%d). Sleeping %.1fs. Body: %s",
                        attempt + 1, _MAX_RETRIES, wait, getattr(e, "body", str(e)),
                    )
                    time.sleep(wait)
                else:
                    logger.error("Groq 429 exhausted retries. Body: %s", getattr(e, "body", str(e)))
                    raise GroqClientError("Groq API rate limit exceeded after retries.") from e
            except APITimeoutError as e:
                logger.error("Groq timeout on model=%s: %s", model_name, e)
                raise GroqClientError("Groq API request timed out.")
            except APIError as e:
                body = getattr(e, "body", None) or str(e)
                logger.error("Groq APIError on model=%s (json_mode=%s): %s", model_name, use_json_mode, body)
                body_str = str(body)
                if "model_not_found" in body_str:
                    raise _ModelNotFoundError(body_str) from e
                if "reasoning_effort" in body_str and "reasoning_effort" in kwargs:
                    kwargs.pop("reasoning_effort", None)
                    continue
                if "json_validate_failed" in body_str or "tool_use_failed" in body_str:
                    raise _RecoverableJSONFailure(body_str) from e
                raise GroqClientError(f"Groq API error: {getattr(e, 'message', body_str)}") from e

        raise GroqClientError("Groq client failed after all retries.")

    def _attempt_with_model(
        self, model_name: str, messages: list[dict[str, Any]], use_json_mode: bool
    ) -> str:
        kwargs: dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "temperature": 0.0,
            "max_completion_tokens": 1500,
            "reasoning_effort": "low",
        }
        if use_json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        response = self._call_with_retries(model_name, kwargs, use_json_mode)
        choice = response.choices[0]
        finish_reason = getattr(choice, "finish_reason", None)
        content = getattr(choice.message, "content", None) or ""

        if not content.strip() or finish_reason == "length":
            logger.warning(
                "Groq empty/truncated completion: model=%s finish_reason=%s",
                model_name, finish_reason,
            )
            if not content.strip():
                raise _RecoverableJSONFailure(
                    f"empty_content (finish_reason={finish_reason})"
                )
        return content


class _RecoverableJSONFailure(Exception):
    pass


class _ModelNotFoundError(Exception):
    pass


class MockAIClient:
    """Generic deterministic mock that simulates semantic QC without Groq API calls."""

    def __init__(self) -> None:
        self.last_usage = {
            "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0
        }

    def chat(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        findings: list[dict[str, Any]] = []

        listing_part = user_prompt
        spec_part = "{}"
        if "## Product Listing" in user_prompt and "## Specification Sheet" in user_prompt:
            listing_part = user_prompt.split("## Product Listing", 1)[1].split("## Specification Sheet", 1)[0]
        if "## Specification Sheet" in user_prompt and "## Marketplace Content Policy" in user_prompt:
            spec_part = user_prompt.split("## Specification Sheet", 1)[1].split("## Marketplace Content Policy", 1)[0]

        listing_low = listing_part.lower()
        spec_low = spec_part.lower()

        for assistant in ("Alexa", "Google Assistant", "Siri"):
            if assistant.lower() in listing_low:
                key = assistant.lower().replace(" ", "_")
                if f'"{key}": true' not in spec_low:
                    for line in listing_part.split("\n"):
                        if assistant.lower() in line.lower():
                            clean_line = line.strip().lstrip("-*• ").strip()
                            findings.append({
                                "category": "unsupported_claim",
                                "severity": "major",
                                "section": "about_this_item",
                                "quote": clean_line[:120],
                                "spec_path": f"compatibility.{key}",
                                "policy_id": "P9",
                                "explanation": f"Listing claims '{assistant}' support, which is not supported by the spec sheet.",
                                "suggested_fix": f"Remove the '{assistant}' claim.",
                            })
                            break

        if "[title]" in listing_low and "40" in listing_low and "32 hours" in listing_low:
            findings.append({
                "category": "internal_inconsistency",
                "severity": "major",
                "section": "title",
                "quote": "40",
                "target_section": "about_this_item",
                "target_quote": "32 hours",
                "explanation": "Title and body sections state conflicting battery duration values.",
                "suggested_fix": "Align the title with the verified battery specification.",
            })

        return json.dumps({"findings": findings})


class CachedAIClient:
    """Wraps an AI client to cache and replay LLM responses by prompt hash."""

    def __init__(self, inner: Any, cache_dir: Path) -> None:
        self._inner = inner
        self._cache_dir = cache_dir
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self.last_usage: dict[str, int] = {
            "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0
        }

    def chat(self, system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        key = hashlib.sha256(f"{system_prompt}\n---\n{user_prompt}".encode("utf-8")).hexdigest()
        cache_file = self._cache_dir / f"{key}.json"
        if cache_file.exists():
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            self.last_usage = data.get("usage", self.last_usage)
            logger.info("LLM cache hit: %s", cache_file.name)
            return data["response"]
        resp = self._inner.chat(system_prompt, user_prompt, **kwargs)
        self.last_usage = dict(getattr(self._inner, "last_usage", self.last_usage))
        cache_file.write_text(
            json.dumps({"response": resp, "usage": self.last_usage}, ensure_ascii=False),
            encoding="utf-8",
        )
        return resp


def get_ai_client():
    """Return a MockAIClient or GroqClient depending on MOCK_AI and GROQ_API_KEY."""
    if settings.MOCK_AI:
        logger.info("MOCK_AI=true: using MockAIClient (no Groq API calls will be made)")
        return MockAIClient()
    if not settings.HAS_REAL_GROQ_KEY:
        logger.warning(
            "WARNING: GROQ_API_KEY is missing or a placeholder; falling back to MockAIClient (mock_ai=true)."
        )
        return MockAIClient()
    return GroqClient()
