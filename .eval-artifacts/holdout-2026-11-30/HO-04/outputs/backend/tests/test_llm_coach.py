"""Tests for app.services.llm_coach: the OpenAI-compatible coaching adapter and its explanation cache.

Spec: docs/orchestrator-runs/holdout-ho-04-2026-11-30/spec.md (revision 1), section 5. Mocking
and environment rules follow spec section 4: no network, no real key, no sleep, no llm mark.

The production module is imported at call time (see _llm). A module-level import of a module
that does not exist yet aborts the whole pytest session at collection, which would hide every
other test's result during the red stage. Importing inside each test makes each test fail on
its own with ModuleNotFoundError until the module is built.

The autouse fixture (conftest.py is tracked and outside the tester's scope) clears the cache,
removes the three LLM_* variables (app.main's load_dotenv() may have loaded backend/.env into
os.environ from another test module) and replaces openai.AsyncOpenAI with a guard that fails
the test at teardown if anything constructs it.
"""

import asyncio
import importlib
import json
import logging
from dataclasses import replace
from types import ModuleType, SimpleNamespace

import chess
import httpx
import openai
import pytest

from app.services.coach import Explanation, MoveContext

LLM_MODULE = "app.services.llm_coach"
LOGGER_NAME = "app.services.llm_coach"
ENV_NAMES = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
OWN = "own_piece_pinned"
OPPONENT = "opponent_piece_pinned"

FAKE_KEY = "test-key-not-real"
FAKE_BASE_URL = "http://llm.test/v1"
FAKE_MODEL = "test-model"

MISTAKE_CONTEXT = MoveContext(
    fen=chess.STARTING_FEN,
    move="e2e4",
    san="e4",
    delta_cp=150,
    bucket="mistake",
    tactical_alerts=(),
    best_line="d2d4 d7d5",
)

# Spec section 5 / decision-011 template table, written out literally (U+2014 em dash).
MISTAKE_FALLBACK = Explanation(
    verdict="Mistake — 150 CP lost.",
    praise="The idea is understandable",
    concern="Gives away a clear edge",
    tip="Consider d2d4 instead.",
)

VALID_REPLY = (
    '{"verdict": "Mistake — 150 CP lost.", "praise": "Central idea", '
    '"concern": "Loses time", "tip": "Play d4 first."}'
)
VALID_CARD = Explanation(
    verdict="Mistake — 150 CP lost.",
    praise="Central idea",
    concern="Loses time",
    tip="Play d4 first.",
)
VALID_VALUES = ("Mistake — 150 CP lost.", "Central idea", "Loses time", "Play d4 first.")

_REQUEST = httpx.Request("POST", FAKE_BASE_URL)


def _llm() -> ModuleType:
    """Import app.services.llm_coach at call time so a missing module fails each test, not collection."""
    return importlib.import_module(LLM_MODULE)


def _llm_or_none() -> ModuleType | None:
    """Import the module for the fixture; tolerate only that exact module being missing (red stage)."""
    try:
        return importlib.import_module(LLM_MODULE)
    except ModuleNotFoundError as exc:
        if exc.name != LLM_MODULE:
            raise
        return None


def _fake_settings(llm: ModuleType, **overrides):
    """Build FAKE_SETTINGS from spec section 5, with optional field overrides."""
    fields = {"base_url": FAKE_BASE_URL, "api_key": FAKE_KEY, "model": FAKE_MODEL}
    fields.update(overrides)
    return llm.LLMSettings(**fields)


def _reply_with(**overrides) -> str:
    """The VALID_REPLY card as JSON text, with some fields replaced."""
    card = {"verdict": "Mistake — 150 CP lost.", "praise": "Central idea", "concern": "Loses time", "tip": "Play d4 first."}
    card.update(overrides)
    return json.dumps(card)


def _reply_without(key: str) -> str:
    """The VALID_REPLY card as JSON text, with one field removed."""
    card = json.loads(VALID_REPLY)
    del card[key]
    return json.dumps(card)


def _auth_error(message: str) -> openai.AuthenticationError:
    """An offline 401 AuthenticationError carrying this message."""
    return openai.AuthenticationError(message=message, response=httpx.Response(401, request=_REQUEST), body=None)


def _rate_limit_error() -> openai.RateLimitError:
    """An offline 429 RateLimitError."""
    return openai.RateLimitError(message="rate limited", response=httpx.Response(429, request=_REQUEST), body=None)


class FakeClient:
    """LLMClient stand-in: records messages, then hangs, raises a canned error or returns a canned reply."""

    def __init__(self, reply: str | None = VALID_REPLY, error: BaseException | None = None, hang: bool = False) -> None:
        """Store the canned behaviour and start with an empty call log."""
        self.reply = reply
        self.error = error
        self.hang = hang
        self.calls: list[list[dict[str, str]]] = []

    async def complete_json(self, messages: list[dict[str, str]]) -> str | None:
        """Record the messages; wait forever if hanging, else raise or return the canned value."""
        self.calls.append(messages)
        if self.hang:
            await asyncio.Event().wait()
        if self.error is not None:
            raise self.error
        return self.reply


class FakeFactory:
    """ClientFactory stand-in: records each LLMSettings it receives, then returns the client or raises."""

    def __init__(self, client: FakeClient | None = None, error: Exception | None = None) -> None:
        """Store the client (or error) and start with an empty call log."""
        self.client = client if client is not None else FakeClient()
        self.error = error
        self.settings_seen: list = []

    @property
    def calls(self) -> int:
        """How many times the factory was called."""
        return len(self.settings_seen)

    def __call__(self, settings):
        """Record the settings, then raise the canned error or return the fake client."""
        self.settings_seen.append(settings)
        if self.error is not None:
            raise self.error
        return self.client


class _FakeCompletions:
    """The fake SDK's chat.completions: records create() kwargs and returns a canned message."""

    def __init__(self, sdk: "FakeSdk") -> None:
        """Keep a reference to the owning fake SDK."""
        self._sdk = sdk

    async def create(self, **kwargs):
        """Record the kwargs and return an object shaped like a chat completion."""
        self._sdk.create_kwargs.append(kwargs)
        message = SimpleNamespace(content=self._sdk.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeSdk:
    """Stand-in for the openai.AsyncOpenAI class: calling it records constructor kwargs."""

    def __init__(self, content: str | None = VALID_REPLY) -> None:
        """Store the canned message content and start with empty logs."""
        self.content = content
        self.init_kwargs: list[dict] = []
        self.create_kwargs: list[dict] = []

    def __call__(self, **kwargs):
        """Act as the AsyncOpenAI constructor: record kwargs and return a client with chat.completions."""
        self.init_kwargs.append(kwargs)
        return SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions(self)))


def _install_fake_sdk(monkeypatch: pytest.MonkeyPatch, content: str | None = VALID_REPLY) -> FakeSdk:
    """Replace openai.AsyncOpenAI (and the autouse guard) with a recording fake."""
    sdk = FakeSdk(content)
    monkeypatch.setattr(openai, "AsyncOpenAI", sdk)
    return sdk


def _all_log_text(caplog: pytest.LogCaptureFixture) -> str:
    """Every captured record's formatted message, one per line."""
    return "\n".join(record.getMessage() for record in caplog.records)


def _assert_fallback(result) -> None:
    """Spec 5.5: a fallback result carries the literal MISTAKE_FALLBACK card."""
    assert result.source == "fallback"
    assert result.explanation == MISTAKE_FALLBACK


@pytest.fixture(autouse=True)
def llm_isolation(monkeypatch: pytest.MonkeyPatch):
    """Clear the cache, remove LLM_* env vars and guard openai.AsyncOpenAI for every test (spec section 4)."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    constructions: list[dict] = []

    class GuardAsyncOpenAI:
        """Records any construction of the real-SDK slot; the fixture fails the test if it was used."""

        def __init__(self, *args, **kwargs) -> None:
            """Record the call instead of building a real client."""
            constructions.append(kwargs)

    monkeypatch.setattr(openai, "AsyncOpenAI", GuardAsyncOpenAI)
    module = _llm_or_none()
    if module is not None:
        module.explanation_cache.clear()
    yield
    if module is not None:
        module.explanation_cache.clear()
    assert constructions == [], "openai.AsyncOpenAI was constructed without a test fake installed"


# --- 5.1 Settings ----------------------------------------------------------------------------


def test_settings_read_all_three_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    monkeypatch.setenv("LLM_BASE_URL", FAKE_BASE_URL)
    monkeypatch.setenv("LLM_API_KEY", FAKE_KEY)
    monkeypatch.setenv("LLM_MODEL", FAKE_MODEL)

    settings = llm.load_llm_settings()

    assert settings.base_url == FAKE_BASE_URL
    assert settings.api_key == FAKE_KEY
    assert settings.model == FAKE_MODEL


@pytest.mark.parametrize(("raw", "expected"), [("", None), ("   ", None), ("  x  ", "x")], ids=["empty", "blank", "padded"])
@pytest.mark.parametrize(
    ("env_name", "field_name"),
    [("LLM_BASE_URL", "base_url"), ("LLM_API_KEY", "api_key"), ("LLM_MODEL", "model")],
)
def test_settings_strip_whitespace_and_treat_blank_as_missing(
    monkeypatch: pytest.MonkeyPatch, env_name: str, field_name: str, raw: str, expected: str | None
) -> None:
    llm = _llm()
    monkeypatch.setenv(env_name, raw)

    settings = llm.load_llm_settings()

    assert getattr(settings, field_name) == expected


def test_settings_missing_env_vars_are_none() -> None:
    llm = _llm()

    settings = llm.load_llm_settings()

    assert settings.base_url is None
    assert settings.api_key is None
    assert settings.model is None


def test_settings_ignore_dotenv_file_in_working_directory(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    llm = _llm()
    (tmp_path / ".env").write_text(
        "LLM_API_KEY=from-dotenv-file\nLLM_MODEL=from-dotenv-model\nLLM_BASE_URL=http://dotenv.test/v1\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    settings = llm.load_llm_settings()

    assert settings.api_key is None
    assert settings.model is None
    assert settings.base_url is None


def test_settings_repr_hides_api_key() -> None:
    llm = _llm()
    settings = _fake_settings(llm)

    assert FAKE_KEY not in repr(settings)
    assert FAKE_KEY not in str(settings)


@pytest.mark.anyio
async def test_settings_are_read_at_call_time(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    cache = llm.ExplanationCache()
    factory = FakeFactory()
    monkeypatch.setenv("LLM_API_KEY", FAKE_KEY)
    monkeypatch.setenv("LLM_MODEL", FAKE_MODEL)

    await llm.explain_move_with_llm(MISTAKE_CONTEXT, client_factory=factory, cache=cache)
    monkeypatch.setenv("LLM_API_KEY", "test-key-not-real-rotated")
    cache.clear()
    await llm.explain_move_with_llm(MISTAKE_CONTEXT, client_factory=factory, cache=cache)

    assert [settings.api_key for settings in factory.settings_seen] == [FAKE_KEY, "test-key-not-real-rotated"]


# --- 5.2 Cache key ---------------------------------------------------------------------------


def test_cache_key_is_sha256_hex() -> None:
    llm = _llm()

    key = llm.cache_key(MISTAKE_CONTEXT)

    assert len(key) == 64
    assert set(key) <= set("0123456789abcdef")


def test_cache_key_is_stable_for_equal_contexts() -> None:
    llm = _llm()
    twin = MoveContext(
        fen=chess.STARTING_FEN,
        move="e2e4",
        san="e4",
        delta_cp=150,
        bucket="mistake",
        tactical_alerts=(),
        best_line="d2d4 d7d5",
    )

    assert llm.cache_key(twin) == llm.cache_key(MISTAKE_CONTEXT)


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("fen", AFTER_E4),
        ("move", "d2d4"),
        ("bucket", "blunder"),
        ("tactical_alerts", (OWN,)),
        ("prompt_version", 2),
        ("schema_version", 2),
    ],
)
def test_cache_key_changes_with_each_keyed_field(field_name: str, value) -> None:
    llm = _llm()
    changed = replace(MISTAKE_CONTEXT, **{field_name: value})

    assert llm.cache_key(changed) != llm.cache_key(MISTAKE_CONTEXT)


@pytest.mark.parametrize(("field_name", "value"), [("san", "d4"), ("delta_cp", 151), ("best_line", "g1f3 g8f6")])
def test_cache_key_ignores_unkeyed_fields(field_name: str, value) -> None:
    llm = _llm()
    changed = replace(MISTAKE_CONTEXT, **{field_name: value})

    assert llm.cache_key(changed) == llm.cache_key(MISTAKE_CONTEXT)


def test_cache_key_ignores_alert_order() -> None:
    llm = _llm()
    forward = replace(MISTAKE_CONTEXT, tactical_alerts=(OWN, OPPONENT))
    backward = replace(MISTAKE_CONTEXT, tactical_alerts=(OPPONENT, OWN))

    assert llm.cache_key(forward) == llm.cache_key(backward)


# --- 5.3 Prompt ------------------------------------------------------------------------------


def test_messages_are_system_then_user() -> None:
    llm = _llm()

    messages = llm.build_messages(MISTAKE_CONTEXT)

    assert [message["role"] for message in messages] == ["system", "user"]
    assert all(isinstance(message["content"], str) and message["content"] for message in messages)


def test_user_message_is_the_plan_context_json() -> None:
    llm = _llm()

    messages = llm.build_messages(MISTAKE_CONTEXT)

    assert json.loads(messages[1]["content"]) == {
        "fen": START,
        "move": "e2e4",
        "delta_cp": 150,
        "bucket": "mistake",
        "tactical_alerts": [],
        "best_line": "d2d4 d7d5",
        "prompt_version": 1,
        "schema_version": 1,
    }


def test_user_message_keeps_alerts_in_context_order() -> None:
    # Edge case for spec 2.5 ("tactical_alerts (a list, in context order)"): unlike the cache
    # key, the prompt must not sort alerts. OWN then OPPONENT is the reverse of sorted order.
    llm = _llm()
    context = replace(MISTAKE_CONTEXT, tactical_alerts=(OWN, OPPONENT))

    messages = llm.build_messages(context)

    assert json.loads(messages[1]["content"])["tactical_alerts"] == ["own_piece_pinned", "opponent_piece_pinned"]


def test_system_message_asks_for_json_with_four_keys() -> None:
    llm = _llm()

    system = llm.build_messages(MISTAKE_CONTEXT)[0]["content"]

    for word in ("JSON", "verdict", "praise", "concern", "tip"):
        assert word in system


# --- 5.4 Happy path and cache ----------------------------------------------------------------


@pytest.mark.anyio
async def test_valid_reply_returns_llm_card_with_source_llm() -> None:
    llm = _llm()
    settings = _fake_settings(llm)
    factory = FakeFactory(FakeClient(VALID_REPLY))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=settings, client_factory=factory, cache=llm.ExplanationCache()
    )

    assert result.source == "llm"
    assert result.explanation == VALID_CARD
    assert factory.settings_seen == [settings]
    assert len(factory.client.calls) == 1
    assert [message["role"] for message in factory.client.calls[0]] == ["system", "user"]


@pytest.mark.anyio
async def test_reply_values_are_stripped_and_extra_keys_ignored() -> None:
    llm = _llm()
    reply = json.dumps(
        {
            "verdict": "  Mistake — 150 CP lost.  ",
            "praise": "\tCentral idea ",
            "concern": " Loses time",
            "tip": "Play d4 first.   ",
            "confidence": "high",
        }
    )
    factory = FakeFactory(FakeClient(reply))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    assert result.source == "llm"
    assert result.explanation == VALID_CARD


@pytest.mark.anyio
async def test_reply_field_of_exactly_max_chars_after_strip_is_accepted() -> None:
    # Boundary for spec 2.5 ("at most MAX_FIELD_CHARS characters after strip", 300 per Q5):
    # 300 characters plus padding is valid, the 301-character case is in test_bad_json_reply_falls_back.
    llm = _llm()
    factory = FakeFactory(FakeClient(_reply_with(tip="  " + "x" * 300 + "  ")))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    assert result.source == "llm"
    assert result.explanation.tip == "x" * 300


@pytest.mark.anyio
async def test_llm_card_is_cached_and_second_call_skips_client() -> None:
    llm = _llm()
    cache = llm.ExplanationCache()
    factory = FakeFactory(FakeClient(VALID_REPLY))
    settings = _fake_settings(llm)

    first = await llm.explain_move_with_llm(MISTAKE_CONTEXT, settings=settings, client_factory=factory, cache=cache)
    second = await llm.explain_move_with_llm(MISTAKE_CONTEXT, settings=settings, client_factory=factory, cache=cache)

    assert first.source == "llm"
    assert second.source == "cache"
    assert second.explanation == VALID_CARD
    assert factory.calls == 1
    assert len(factory.client.calls) == 1
    assert len(cache) == 1


@pytest.mark.anyio
async def test_cache_hit_needs_no_api_key() -> None:
    llm = _llm()
    cache = llm.ExplanationCache()
    await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=FakeFactory(), cache=cache
    )
    unused_factory = FakeFactory()

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT,
        settings=llm.LLMSettings(base_url=None, api_key=None, model=None),
        client_factory=unused_factory,
        cache=cache,
    )

    assert result.source == "cache"
    assert result.explanation == VALID_CARD
    assert unused_factory.calls == 0


@pytest.mark.anyio
async def test_prompt_version_bump_misses_cache() -> None:
    llm = _llm()
    cache = llm.ExplanationCache()
    factory = FakeFactory(FakeClient(VALID_REPLY))
    settings = _fake_settings(llm)
    await llm.explain_move_with_llm(MISTAKE_CONTEXT, settings=settings, client_factory=factory, cache=cache)

    result = await llm.explain_move_with_llm(
        replace(MISTAKE_CONTEXT, prompt_version=2), settings=settings, client_factory=factory, cache=cache
    )

    assert result.source == "llm"
    assert factory.calls == 2
    assert len(cache) == 2


@pytest.mark.anyio
async def test_schema_version_bump_misses_cache() -> None:
    llm = _llm()
    cache = llm.ExplanationCache()
    factory = FakeFactory(FakeClient(VALID_REPLY))
    settings = _fake_settings(llm)
    await llm.explain_move_with_llm(MISTAKE_CONTEXT, settings=settings, client_factory=factory, cache=cache)

    result = await llm.explain_move_with_llm(
        replace(MISTAKE_CONTEXT, schema_version=2), settings=settings, client_factory=factory, cache=cache
    )

    assert result.source == "llm"
    assert factory.calls == 2
    assert len(cache) == 2


@pytest.mark.anyio
async def test_default_cache_is_the_module_singleton() -> None:
    llm = _llm()

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=FakeFactory()
    )

    assert result.source == "llm"
    assert llm.get_explanation_cache() is llm.explanation_cache
    assert len(llm.explanation_cache) == 1


def test_explanation_cache_get_put_overwrite_and_clear() -> None:
    # Spec 2.3 contract (get None on miss, put overwrites, clear empties, len counts),
    # which the explain_move_with_llm cache tests rely on.
    llm = _llm()
    cache = llm.ExplanationCache()

    assert cache.get("k1") is None
    cache.put("k1", VALID_CARD)
    assert cache.get("k1") == VALID_CARD
    cache.put("k1", MISTAKE_FALLBACK)
    assert cache.get("k1") == MISTAKE_FALLBACK
    assert len(cache) == 1
    cache.clear()
    assert cache.get("k1") is None
    assert len(cache) == 0


@pytest.mark.anyio
async def test_cache_put_logs_key_prefix_only(caplog: pytest.LogCaptureFixture) -> None:
    llm = _llm()
    caplog.set_level(logging.INFO, logger=LOGGER_NAME)
    key = llm.cache_key(MISTAKE_CONTEXT)

    await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=FakeFactory(), cache=llm.ExplanationCache()
    )

    messages = [record.getMessage() for record in caplog.records]
    assert any(key[:12] in message for message in messages)
    assert not any(key in message for message in messages)
    for forbidden in (*VALID_VALUES, START):
        assert not any(forbidden in message for message in messages)


# --- 5.5 Fallback ----------------------------------------------------------------------------


@pytest.mark.parametrize("settings_source", ["explicit_settings", "empty_environment"])
@pytest.mark.anyio
async def test_missing_api_key_falls_back_without_building_client(settings_source: str) -> None:
    # "empty_environment" also covers the default path: no settings argument, and the
    # autouse fixture has removed LLM_API_KEY, so load_llm_settings() supplies api_key=None.
    llm = _llm()
    factory = FakeFactory()
    kwargs = {"settings": _fake_settings(llm, api_key=None)} if settings_source == "explicit_settings" else {}

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, client_factory=factory, cache=llm.ExplanationCache(), **kwargs
    )

    _assert_fallback(result)
    assert factory.calls == 0


@pytest.mark.anyio
async def test_missing_model_falls_back_without_building_client() -> None:
    llm = _llm()
    factory = FakeFactory()

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm, model=None), client_factory=factory, cache=llm.ExplanationCache()
    )

    _assert_fallback(result)
    assert factory.calls == 0


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(request=_REQUEST),
        _auth_error("invalid api key"),
        _rate_limit_error(),
        RuntimeError("boom"),
    ],
    ids=["api_connection_error", "authentication_error", "rate_limit_error_429", "runtime_error"],
)
@pytest.mark.anyio
async def test_client_error_falls_back(error: Exception) -> None:
    llm = _llm()
    factory = FakeFactory(FakeClient(error=error))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    _assert_fallback(result)
    assert len(factory.client.calls) == 1


@pytest.mark.anyio
async def test_client_factory_error_falls_back() -> None:
    llm = _llm()
    factory = FakeFactory(error=ValueError("cannot build client"))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    _assert_fallback(result)
    assert factory.calls == 1


@pytest.mark.anyio
async def test_sdk_timeout_error_falls_back() -> None:
    llm = _llm()
    factory = FakeFactory(FakeClient(error=openai.APITimeoutError(request=_REQUEST)))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    _assert_fallback(result)


@pytest.mark.anyio
async def test_builtin_timeout_error_falls_back() -> None:
    llm = _llm()
    factory = FakeFactory(FakeClient(error=TimeoutError()))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    _assert_fallback(result)


@pytest.mark.anyio
async def test_hanging_client_is_cut_off_by_timeout_and_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    monkeypatch.setattr(llm, "LLM_TIMEOUT_SECONDS", 0)
    factory = FakeFactory(FakeClient(hang=True))

    # Safety net only: if the module applied no timeout, this outer deadline turns an endless
    # hang into a test failure. With a working module the inner 0-second timeout fires first.
    async with asyncio.timeout(5):
        result = await llm.explain_move_with_llm(
            MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
        )

    _assert_fallback(result)
    assert len(factory.client.calls) == 1


BAD_REPLIES = [
    pytest.param(lambda max_chars: None, id="none"),
    pytest.param(lambda max_chars: "", id="empty_string"),
    pytest.param(lambda max_chars: "not json", id="not_json"),
    pytest.param(lambda max_chars: "[1, 2]", id="json_list"),
    pytest.param(lambda max_chars: '"a string"', id="json_string"),
    pytest.param(lambda max_chars: _reply_without("tip"), id="missing_tip"),
    pytest.param(lambda max_chars: _reply_with(praise=5), id="praise_not_string"),
    pytest.param(lambda max_chars: _reply_with(concern="   "), id="concern_blank"),
    pytest.param(lambda max_chars: _reply_with(verdict="line1\nline2"), id="verdict_multiline"),
    pytest.param(lambda max_chars: _reply_with(tip="x" * (max_chars + 1)), id="tip_over_max_chars"),
]


@pytest.mark.parametrize("build_reply", BAD_REPLIES)
@pytest.mark.anyio
async def test_bad_json_reply_falls_back(build_reply) -> None:
    llm = _llm()
    factory = FakeFactory(FakeClient(build_reply(llm.MAX_FIELD_CHARS)))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    _assert_fallback(result)


@pytest.mark.parametrize("failure", ["client_error", "bad_json", "missing_api_key"])
@pytest.mark.anyio
async def test_fallback_is_not_cached_so_a_later_call_reaches_the_llm(failure: str) -> None:
    llm = _llm()
    cache = llm.ExplanationCache()
    failing = {
        "client_error": (_fake_settings(llm), FakeFactory(FakeClient(error=RuntimeError("boom")))),
        "bad_json": (_fake_settings(llm), FakeFactory(FakeClient("not json"))),
        "missing_api_key": (_fake_settings(llm, api_key=None), FakeFactory()),
    }
    first_settings, first_factory = failing[failure]

    first = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=first_settings, client_factory=first_factory, cache=cache
    )
    assert first.source == "fallback"
    assert len(cache) == 0

    second = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=FakeFactory(FakeClient(VALID_REPLY)), cache=cache
    )

    assert second.source == "llm"
    assert second.explanation == VALID_CARD


@pytest.mark.anyio
async def test_cancellation_is_not_swallowed() -> None:
    llm = _llm()
    factory = FakeFactory(FakeClient(error=asyncio.CancelledError()))

    with pytest.raises(asyncio.CancelledError):
        await llm.explain_move_with_llm(
            MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
        )


# --- 5.6 Logging and secret hygiene ----------------------------------------------------------


@pytest.mark.parametrize(
    ("api_key", "reply", "error", "level", "reason"),
    [
        (None, VALID_REPLY, None, logging.INFO, "missing_api_key"),
        (FAKE_KEY, None, openai.APITimeoutError(request=_REQUEST), logging.WARNING, "timeout"),
        (FAKE_KEY, None, RuntimeError("boom"), logging.WARNING, "client_error"),
        (FAKE_KEY, "not json", None, logging.WARNING, "bad_json"),
    ],
    ids=["missing_api_key", "timeout", "client_error", "bad_json"],
)
@pytest.mark.anyio
async def test_fallback_logs_reason(
    caplog: pytest.LogCaptureFixture,
    api_key: str | None,
    reply: str | None,
    error: Exception | None,
    level: int,
    reason: str,
) -> None:
    llm = _llm()
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    factory = FakeFactory(FakeClient(reply, error=error))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT,
        settings=_fake_settings(llm, api_key=api_key),
        client_factory=factory,
        cache=llm.ExplanationCache(),
    )

    assert result.source == "fallback"
    matching = [r for r in caplog.records if r.name == LOGGER_NAME and reason in r.getMessage()]
    assert len(matching) == 1
    assert matching[0].levelno == level


@pytest.mark.anyio
async def test_logs_never_contain_api_key_or_error_text(caplog: pytest.LogCaptureFixture) -> None:
    llm = _llm()
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)
    factory = FakeFactory(FakeClient(error=_auth_error(f"bad key {FAKE_KEY}")))

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=factory, cache=llm.ExplanationCache()
    )

    text = _all_log_text(caplog)
    assert result.source == "fallback"
    assert FAKE_KEY not in text
    assert "bad key" not in text
    assert "http://llm.test" not in text
    assert "AuthenticationError" in text


@pytest.mark.anyio
async def test_logs_never_contain_prompt_or_reply(caplog: pytest.LogCaptureFixture) -> None:
    llm = _llm()
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.DEBUG, logger=LOGGER_NAME)

    result = await llm.explain_move_with_llm(
        MISTAKE_CONTEXT, settings=_fake_settings(llm), client_factory=FakeFactory(), cache=llm.ExplanationCache()
    )

    text = _all_log_text(caplog)
    assert result.source == "llm"
    assert START not in text
    assert "d2d4 d7d5" not in text
    for value in VALID_VALUES:
        assert value not in text


# --- 5.7 OpenAI-compatible client (fake openai.AsyncOpenAI, no network) ----------------------


def test_openai_client_passes_base_url_key_timeout_and_no_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    sdk = _install_fake_sdk(monkeypatch)

    llm.OpenAICompatibleClient(_fake_settings(llm))

    assert len(sdk.init_kwargs) == 1
    kwargs = sdk.init_kwargs[0]
    assert kwargs["api_key"] == FAKE_KEY
    assert kwargs["base_url"] == "http://llm.test/v1"
    assert kwargs["timeout"] == 10.0
    assert kwargs["max_retries"] == 0


def test_openai_client_uses_sdk_default_endpoint_when_base_url_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    sdk = _install_fake_sdk(monkeypatch)

    llm.OpenAICompatibleClient(_fake_settings(llm, base_url=None))

    kwargs = sdk.init_kwargs[0]
    assert "base_url" in kwargs
    assert kwargs["base_url"] is None


@pytest.mark.anyio
async def test_openai_client_requests_json_mode_with_configured_model(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    sdk = _install_fake_sdk(monkeypatch)
    client = llm.OpenAICompatibleClient(_fake_settings(llm))

    await client.complete_json([{"role": "system", "content": "sys text"}, {"role": "user", "content": "user text"}])

    assert len(sdk.create_kwargs) == 1
    kwargs = sdk.create_kwargs[0]
    assert kwargs["model"] == "test-model"
    assert kwargs["response_format"] == {"type": "json_object"}
    assert kwargs["messages"] == [{"role": "system", "content": "sys text"}, {"role": "user", "content": "user text"}]


@pytest.mark.parametrize("content", [VALID_REPLY, None], ids=["json_text", "none_content"])
@pytest.mark.anyio
async def test_openai_client_returns_message_content(monkeypatch: pytest.MonkeyPatch, content: str | None) -> None:
    llm = _llm()
    _install_fake_sdk(monkeypatch, content)
    client = llm.OpenAICompatibleClient(_fake_settings(llm))

    raw = await client.complete_json([{"role": "user", "content": "hi"}])

    assert raw == content


@pytest.mark.anyio
async def test_default_factory_end_to_end_with_fake_sdk(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _llm()
    monkeypatch.setenv("LLM_BASE_URL", FAKE_BASE_URL)
    monkeypatch.setenv("LLM_API_KEY", FAKE_KEY)
    monkeypatch.setenv("LLM_MODEL", FAKE_MODEL)
    sdk = _install_fake_sdk(monkeypatch, VALID_REPLY)

    result = await llm.explain_move_with_llm(MISTAKE_CONTEXT)

    assert result.source == "llm"
    assert result.explanation == VALID_CARD
    assert sdk.init_kwargs[0]["api_key"] == FAKE_KEY
    assert sdk.create_kwargs[0]["model"] == "test-model"
