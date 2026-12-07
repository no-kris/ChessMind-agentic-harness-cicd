"""LLM coaching adapter: ask an OpenAI-compatible endpoint for a JSON coach card, cache it, fall back offline.

Configuration comes only from the process environment (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL);
this module never reads a .env file. Any LLM problem (missing key or model, client error,
timeout, bad JSON) returns the templated card from app.services.coach instead of raising.
No FastAPI here: no route is wired in this slice.
"""

import asyncio
import hashlib
import json
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

import openai

from app.services.coach import Explanation, MoveContext, build_fallback_explanation

logger = logging.getLogger(__name__)

ENV_BASE_URL = "LLM_BASE_URL"
ENV_API_KEY = "LLM_API_KEY"
ENV_MODEL = "LLM_MODEL"
LLM_TIMEOUT_SECONDS = 10.0
MAX_FIELD_CHARS = 300

SOURCE_LLM = "llm"
SOURCE_CACHE = "cache"
SOURCE_FALLBACK = "fallback"

_CARD_FIELDS = ("verdict", "praise", "concern", "tip")
_KEY_PREFIX_CHARS = 12
_BAD_REPLY_LABEL = "invalid reply"

_SYSTEM_PROMPT = (
    "You are a friendly chess coach explaining one move to a beginner. "
    "The user message is a JSON object describing the move: fen (position before the move), "
    "move (UCI), delta_cp (centipawns lost versus the engine's best move), bucket "
    "(good, inaccuracy, mistake or blunder), tactical_alerts, best_line (engine line, UCI), "
    "prompt_version and schema_version. "
    "Reply with a single JSON object and nothing else, with exactly these four string keys: "
    '"verdict", "praise", "concern" and "tip". '
    "Rules: verdict is one short sentence; tip is one sentence; praise and concern are each "
    "at most a short phrase. Use plain text on a single line for every value, no markdown."
)


@dataclass(frozen=True)
class LLMSettings:
    """Provider settings read from the environment; the API key is hidden from repr."""

    base_url: str | None
    api_key: str | None = field(default=None, repr=False)
    model: str | None = None


def _env_value(name: str) -> str | None:
    """Return the stripped value of one environment variable, or None if it is missing or blank."""
    value = os.environ.get(name)
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def load_llm_settings() -> LLMSettings:
    """Read LLM_BASE_URL, LLM_API_KEY and LLM_MODEL from os.environ only (never a .env file)."""
    return LLMSettings(
        base_url=_env_value(ENV_BASE_URL),
        api_key=_env_value(ENV_API_KEY),
        model=_env_value(ENV_MODEL),
    )


class LLMClient(Protocol):
    """Anything that can send chat messages and return the raw JSON text of the reply."""

    async def complete_json(self, messages: list[dict[str, str]]) -> str | None:
        """Send the messages and return the reply's raw text (or None if the reply had no content)."""
        ...


ClientFactory = Callable[[LLMSettings], LLMClient]


class OpenAICompatibleClient:
    """LLMClient over openai.AsyncOpenAI, usable with any OpenAI-compatible base_url."""

    def __init__(self, settings: LLMSettings) -> None:
        """Build the SDK client from settings; base_url None means the SDK default endpoint."""
        self._model = settings.model
        # Looked up as a module attribute at call time so tests can swap openai.AsyncOpenAI.
        self._client = openai.AsyncOpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=LLM_TIMEOUT_SECONDS,
            max_retries=0,
        )

    async def complete_json(self, messages: list[dict[str, str]]) -> str | None:
        """Request a JSON-mode chat completion and return the first choice's content; errors propagate."""
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content


@dataclass(frozen=True)
class CoachResult:
    """A coach card plus where it came from: "llm", "cache" or "fallback"."""

    explanation: Explanation
    source: str


class ExplanationCache:
    """Process-local dict of LLM coach cards keyed by cache_key; methods never await."""

    def __init__(self) -> None:
        """Start with an empty cache."""
        self._entries: dict[str, Explanation] = {}

    def get(self, key: str) -> Explanation | None:
        """Return the cached card for this key, or None on a miss."""
        return self._entries.get(key)

    def put(self, key: str, explanation: Explanation) -> None:
        """Store (or overwrite) the card for this key and log the key prefix only."""
        self._entries[key] = explanation
        logger.info("cached llm explanation %s", key[:_KEY_PREFIX_CHARS])

    def clear(self) -> None:
        """Remove every cached card."""
        self._entries.clear()

    def __len__(self) -> int:
        """Return how many cards are cached."""
        return len(self._entries)


explanation_cache = ExplanationCache()


def get_explanation_cache() -> ExplanationCache:
    """Return the process-wide cache; a getter (and future FastAPI dependency) so tests can swap it."""
    return explanation_cache


def cache_key(context: MoveContext) -> str:
    """Hash FEN, move, bucket, alerts, prompt_version and schema_version into a hex key."""
    payload = {
        "fen": context.fen,
        "move": context.move,
        "bucket": context.bucket,
        "tactical_alerts": sorted(context.tactical_alerts),
        "prompt_version": context.prompt_version,
        "schema_version": context.schema_version,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_messages(context: MoveContext) -> list[dict[str, str]]:
    """Build the system and user chat messages for one move's coach card."""
    user_context = {
        "fen": context.fen,
        "move": context.move,
        "delta_cp": context.delta_cp,
        "bucket": context.bucket,
        "tactical_alerts": list(context.tactical_alerts),
        "best_line": context.best_line,
        "prompt_version": context.prompt_version,
        "schema_version": context.schema_version,
    }
    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(user_context)},
    ]


def _clean_field(value: object) -> str | None:
    """Return a stripped single-line field of at most MAX_FIELD_CHARS chars, or None if it is invalid."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or "\n" in stripped or "\r" in stripped or len(stripped) > MAX_FIELD_CHARS:
        return None
    return stripped


def _parse_reply(raw: str | None) -> Explanation | None:
    """Turn the raw LLM reply into a coach card, or return None if it breaks any spec 2.5 rule."""
    if not isinstance(raw, str):
        return None
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict):
        return None
    cleaned: dict[str, str] = {}
    for name in _CARD_FIELDS:
        value = _clean_field(data.get(name))
        if value is None:
            return None
        cleaned[name] = value
    return Explanation(**cleaned)


def _fallback(context: MoveContext, reason: str, error_label: str | None = None) -> CoachResult:
    """Log one fallback line (reason and error class name only) and return the templated card."""
    if error_label is None:
        logger.info("llm explanation fell back (reason %s)", reason)
    else:
        logger.warning("llm explanation fell back (reason %s, error %s)", reason, error_label)
    return CoachResult(build_fallback_explanation(context), SOURCE_FALLBACK)


async def explain_move_with_llm(
    context: MoveContext,
    *,
    settings: LLMSettings | None = None,
    client_factory: ClientFactory | None = None,
    cache: ExplanationCache | None = None,
) -> CoachResult:
    """Return a cached or fresh LLM coach card, or the templated fallback on any LLM problem."""
    cache = cache if cache is not None else get_explanation_cache()
    key = cache_key(context)
    cached = cache.get(key)
    if cached is not None:
        return CoachResult(cached, SOURCE_CACHE)

    settings = settings if settings is not None else load_llm_settings()
    if settings.api_key is None:
        return _fallback(context, "missing_api_key")
    if settings.model is None:
        return _fallback(context, "missing_model")

    factory = client_factory if client_factory is not None else OpenAICompatibleClient
    try:
        client = factory(settings)
        async with asyncio.timeout(LLM_TIMEOUT_SECONDS):
            raw = await client.complete_json(build_messages(context))
    except (TimeoutError, openai.APITimeoutError) as exc:
        return _fallback(context, "timeout", type(exc).__name__)
    except Exception as exc:  # noqa: BLE001 - any client failure must fall back (spec 2.6 step 4)
        return _fallback(context, "client_error", type(exc).__name__)

    card = _parse_reply(raw)
    if card is None:
        return _fallback(context, "bad_json", _BAD_REPLY_LABEL)

    cache.put(key, card)
    logger.info("llm explanation generated (key %s)", key[:_KEY_PREFIX_CHARS])
    return CoachResult(card, SOURCE_LLM)
