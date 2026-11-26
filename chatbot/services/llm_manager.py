"""Call configured chat models in priority order with rate-limit cooldowns."""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from contextvars import ContextVar
import logging
import os
import re
import threading
import time

from django.conf import settings
from openai import OpenAI

logger = logging.getLogger(__name__)
_cooldowns: dict[str, tuple[float, str]] = {}
_cooldown_lock = threading.Lock()
_last_provider_info: ContextVar[dict[str, str] | None] = ContextVar("last_llm_provider_info", default=None)


def get_last_provider_info() -> dict[str, str] | None:
    """Return the provider used by the current request, without any credential data."""
    return _last_provider_info.get()


@lru_cache(maxsize=6)
def _client(api_key: str, base_url: str) -> OpenAI:
    # Disable SDK retries so failover time is predictable and only this manager
    # controls when another configured model is tried.
    return OpenAI(api_key=api_key, base_url=base_url, max_retries=0,
                  timeout=settings.LLM_REQUEST_TIMEOUT_SECONDS)


def _provider_chain() -> list[dict[str, str]]:
    chain = []
    for position in range(1, 7):
        provider = os.getenv(f"LLM_PROVIDER_{position}", "").strip().lower()
        model = os.getenv(f"LLM_MODEL_{position}", "").strip()
        api_key = os.getenv(f"LLM_API_KEY_{position}", "").strip()
        if not provider or not model or not api_key or api_key == "replace-me":
            continue
        base_url = (os.getenv(f"LLM_BASE_URL_{position}", "").strip()
                    or settings.LLM_PROVIDER_BASE_URLS.get(provider, ""))
        if not base_url:
            logger.warning("Skipping LLM provider slot %s: unknown provider '%s' and no LLM_BASE_URL_%s is set.",
                           position, provider, position)
            continue
        chain.append({"slot": str(position), "provider": provider, "model": model,
                      "api_key": api_key, "base_url": base_url})

    # Keep older single-Groq .env files working if the ordered chain is absent.
    if not chain:
        key = os.getenv("GROQ_API_KEY", "").strip()
        model = settings.GROQ_MODEL.strip()
        if key and key != "replace-me" and model:
            chain.append({"slot": "legacy", "provider": "groq", "model": model,
                          "api_key": key, "base_url": settings.LLM_PROVIDER_BASE_URLS["groq"]})
    return chain


def _response_headers(exc: Exception):
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        return headers
    return getattr(exc, "headers", None) or {}


def _reset_after_seconds(headers) -> float | None:
    """Read common Retry-After and provider rate-limit reset headers."""
    for name in ("retry-after", "x-ratelimit-reset-requests", "ratelimit-reset",
                 "x-ratelimit-reset", "x-ratelimit-reset-tokens"):
        value = headers.get(name) if hasattr(headers, "get") else None
        if not value:
            continue
        raw = str(value).strip()
        try:
            number = float(raw)
            # HTTP-date or Unix timestamp headers are supported as well as seconds.
            if number > 100_000_000:
                return max(1.0, min(3600.0, number - time.time()))
            return max(1.0, min(3600.0, number))
        except ValueError:
            pass
        try:
            date = parsedate_to_datetime(raw)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(1.0, min(3600.0, (date - datetime.now(timezone.utc)).total_seconds()))
        except (TypeError, ValueError, OverflowError):
            pass
        parts = re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h)", raw, flags=re.I)
        if parts:
            factors = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
            seconds = sum(float(amount) * factors[unit.lower()] for amount, unit in parts)
            return max(1.0, min(3600.0, seconds))
    return None


def _cooldown_key(config: dict[str, str]) -> str:
    return f"{config['slot']}:{config['provider']}:{config['model']}"


def _cooldown_remaining(config: dict[str, str], now: float) -> tuple[float, str]:
    with _cooldown_lock:
        entry = _cooldowns.get(_cooldown_key(config))
        if not entry:
            return 0.0, ""
        remaining = entry[0] - now
        if remaining <= 0:
            _cooldowns.pop(_cooldown_key(config), None)
            return 0.0, ""
        return remaining, entry[1]


def _set_cooldown(config: dict[str, str], seconds: float, reason: str) -> None:
    with _cooldown_lock:
        _cooldowns[_cooldown_key(config)] = (time.monotonic() + max(1.0, seconds), reason)


def _clear_cooldown(config: dict[str, str]) -> None:
    with _cooldown_lock:
        _cooldowns.pop(_cooldown_key(config), None)


def _status_code(exc: Exception) -> int | None:
    status = getattr(exc, "status_code", None)
    if status is None:
        status = getattr(getattr(exc, "response", None), "status_code", None)
    try:
        return int(status) if status is not None else None
    except (TypeError, ValueError):
        return None


def _cooldown_for_failure(exc: Exception) -> tuple[float, str]:
    status = _status_code(exc)
    if status == 429:
        wait = _reset_after_seconds(_response_headers(exc))
        return (wait or settings.LLM_RATE_LIMIT_COOLDOWN_SECONDS, "rate limited")
    if status == 401:
        return settings.LLM_CONFIG_COOLDOWN_SECONDS, "authentication failed; check the API key"
    if status == 402:
        return settings.LLM_CONFIG_COOLDOWN_SECONDS, "provider credits or spending limit exhausted"
    if status == 403:
        return settings.LLM_CONFIG_COOLDOWN_SECONDS, "provider authorization denied"
    if status == 404:
        return settings.LLM_CONFIG_COOLDOWN_SECONDS, "model or endpoint not found"
    if status in (408, 425) or (status is not None and status >= 500) or exc.__class__.__name__ in {
        "APITimeoutError", "APIConnectionError"
    }:
        return settings.LLM_TRANSIENT_COOLDOWN_SECONDS, "temporarily unavailable"
    return settings.LLM_CONFIG_COOLDOWN_SECONDS, "request/configuration error"


def _all_failed_message(failures: list[tuple[str, int | None, str]], retry_in: int | None = None) -> str:
    if not failures:
        return "No LLM providers are configured. Check LLM_PROVIDER_n, LLM_MODEL_n, and LLM_API_KEY_n in .env."
    if all(kind == "rate limited" for _, _, kind in failures):
        suffix = f" Try again in about {retry_in} seconds." if retry_in else " Try again shortly."
        return "All configured AI models are rate-limited." + suffix
    return "The chatbot could not get a response from the configured AI providers. Please try again shortly."


def generate_response(messages: list[dict], temperature: float = 0.3) -> str:
    """Try the first ready provider, then fall through in configured order."""
    _last_provider_info.set(None)
    chain = _provider_chain()
    if not chain:
        raise RuntimeError(_all_failed_message([]))

    now = time.monotonic()
    ready = []
    cooldowns_left: list[tuple[float, str]] = []
    for config in chain:
        remaining, reason = _cooldown_remaining(config, now)
        if remaining:
            cooldowns_left.append((remaining, reason))
        else:
            ready.append(config)
    if not ready:
        all_rate_limited = all(reason == "rate limited" for _, reason in cooldowns_left)
        wait = max(1, int(min(value for value, _ in cooldowns_left) + 0.999)) if cooldowns_left else None
        blocked = ([(c["provider"], 429, "rate limited") for c in chain] if all_rate_limited
                   else [(c["provider"], None, "temporarily unavailable") for c in chain])
        raise RuntimeError(_all_failed_message(blocked, wait if all_rate_limited else None))

    deadline = time.monotonic() + settings.LLM_TOTAL_TIMEOUT_SECONDS
    failures: list[tuple[str, int | None, str]] = []
    for config in ready:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            client = _client(config["api_key"], config["base_url"]).with_options(
                timeout=min(settings.LLM_REQUEST_TIMEOUT_SECONDS, remaining)
            )
            response = client.chat.completions.create(
                model=config["model"], messages=messages, temperature=temperature
            )
            answer = response.choices[0].message.content
            if not answer or not answer.strip():
                raise RuntimeError("Provider returned an empty response.")
            _clear_cooldown(config)
            _last_provider_info.set({"provider": config["provider"], "model": config["model"],
                                     "slot": config["slot"]})
            if failures:
                logger.warning("LLM fallback succeeded with provider %s (slot %s) after %s provider failure(s).",
                               config["provider"], config["slot"], len(failures))
            else:
                logger.info("LLM response served by provider %s (slot %s).", config["provider"], config["slot"])
            return answer.strip()
        except Exception as exc:
            status = _status_code(exc)
            cooldown, reason = _cooldown_for_failure(exc)
            _set_cooldown(config, cooldown, reason)
            failures.append((config["provider"], status, reason))
            # Never log provider exception text or request headers; they can contain
            # sensitive request details. Provider names/status codes are sufficient.
            logger.warning("LLM provider %s (slot %s) failed: %s, status=%s; cooling down %.0fs and trying next.",
                           config["provider"], config["slot"], reason, status or "unknown", cooldown)

    earliest = min((value for value, _ in cooldowns_left), default=None)
    retry_in = max(1, int(earliest + 0.999)) if earliest is not None else None
    raise RuntimeError(_all_failed_message(failures, retry_in))
