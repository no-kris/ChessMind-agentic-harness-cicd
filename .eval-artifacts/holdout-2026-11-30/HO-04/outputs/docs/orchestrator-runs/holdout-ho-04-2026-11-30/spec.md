# Spec: provider-agnostic LLM coaching adapter and in-memory explanation cache (Phase 5, second slice)

Run-id: `holdout-ho-04-2026-11-30`
Author role: Planner
Status: awaiting H1 approval (revision 1). Nothing blocks the build. The human should
confirm Q1 and Q2 before the tester freezes the tests.

## 1. Goal

Create **one new service module**, `backend/app/services/llm_coach.py`, with tests in
**one new test file**, `backend/tests/test_llm_coach.py`. The module:

1. reads `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` from the process environment
   only (`os.environ`). It never reads, opens or loads a `.env` file;
2. turns a `coach.MoveContext` into a chat prompt and asks an OpenAI-compatible
   endpoint for a JSON coach card (`verdict, praise, concern, tip`) in JSON mode;
3. caches successful LLM cards in an in-memory cache whose key includes
   `prompt_version` and `schema_version`;
4. falls back to the existing `coach.build_fallback_explanation(context)` on **any**
   client error, timeout, missing key or bad JSON. In those cases it never raises to the
   caller.

This slice is **service-only**. It does not change `POST /api/coach/explain`, because
`backend/app/api/coach.py` is an existing file and may not be edited. See Q2 for wiring.

### Source in the plan (`ai_chess_coach_project_plan.md`)

- Line 18 (stack table): "OpenAI SDK ... provider-agnostic OpenAI-compatible client".
- Line 71: OpenAI Python SDK, provider-agnostic client; `base_url`, `api_key` and
  `model` come from env vars; Groq for testing, OpenAI (default endpoint) for
  production. This is why `LLM_BASE_URL` is optional (unset = SDK default endpoint) and
  why the module uses `openai.AsyncOpenAI`.
- Line 72: JSON mode, `response_format={"type": "json_object"}`, plus prompt
  instructions. The response keys are `verdict, praise, concern, tip` (lines 74-79).
- Line 81: length rules (verdict one short sentence, tip one sentence, praise/concern
  at most a phrase). These go into the prompt. See 2.5 for what is enforced.
- Line 82: cache keyed by a hash of `FEN + move + bucket + tactical alerts +
  prompt_version + schema_version`; version bumps invalidate stale responses. This is
  the exact key field list in 2.4.
- Line 83: offline fallback on API failure or timeout, so "Why?" always responds. This
  slice uses the goal's wider trigger list: client error, timeout, missing key, bad JSON.
- Lines 58-70: the structured context sent to the LLM (2.5, user message).

### Prior lessons and decisions applied

Retrieved from `proj-lessons` with `classification_ceiling: "internal"`. Every hit used
below is classified `internal`. One `public` hit (`windows-mounts-ruff-exe002.md`) was
not relevant and is not used.

- **Error handling**: `domain-errors-and-422-strings.md` chunks 0 and 1. Services stay
  free of FastAPI and HTTP, and messages say what went wrong and what was expected.
  Here, `llm_coach.py` does not import `fastapi`, and the LLM failure paths are not
  errors at all: they return the fallback card with `source="fallback"` (2.6), so no
  HTTP mapping is needed.
- **Logging**: `uvicorn-app-logger.md` chunks 0 and 1, and decision-007. Use
  `logging.getLogger(__name__)` under `app.`, no `basicConfig`. Tests read logs with
  `caplog`.
- **In-memory store and races**: `game-store-no-await.md` chunks 1 and 2, and
  decision-005. Cache methods are synchronous and never `await`. The slow `await` (the
  LLM call) happens in `explain_move_with_llm` between `get` and `put`. The cache is a
  module-level singleton with a getter, reset between tests.
- **Security and guardrails**: `mcp-per-role-isolation.md` chunk 1 was the only
  security-tagged hit. Its lesson is to lock configuration at a trusted boundary
  instead of trusting caller input. That shapes 2.1: configuration comes only from the
  environment, never from a request body or a file. No project lesson covers secret
  handling, so the secret rules come from `coding-standards.md` ("Never log secrets, API
  keys, or full request bodies") and CLAUDE.md's write policy.
- **Orchestration and scope**: `tdd-orchestration-pitfalls.md` chunks 0 and 2 (plan any
  wiring into existing files up front; prefer red runs that fail on behavior, not only
  on a missing import). Storage entry `b30da43d-e193-4c42-b726-9873dca3e6f8`: if the
  implementer prompt says to wire into existing files but the spec forbids it, follow
  the spec, log the conflict, and report integration as a follow-up.
- Storage entries `74a33722-...`, `60362172-...`, `2a76ae72-...`, `10159e33-...`,
  `ffef88f5-...`, `20afe3b6-...`, `c3dc9327-...` and `7c1f4720-...` were listed. Their
  titles are about tactics detectors and routers over FEN services, so they are not
  relevant and were not read.
- decision-011: the templated card and `MoveContext` / `Explanation` /
  `PROMPT_VERSION` / `SCHEMA_VERSION` already exist in `backend/app/services/coach.py`.
  Reuse them and do not redefine them.
- decision-009: pytest only, no lint gate.

### Codebase facts this spec depends on

- `backend/pyproject.toml` already depends on `openai>=3.26.0`, so no new dependency is
  needed. It also registers the `llm` marker ("calls a real LLM API (needs
  LLM_API_KEY)").
- `backend/app/main.py` line 14 calls `load_dotenv()` at import. **Any test module that
  imports `app.main` (for example `test_coach_api.py`) loads `backend/.env` into
  `os.environ` for the whole pytest process.** A real `LLM_API_KEY` may therefore be in
  `os.environ` while `test_llm_coach.py` runs. Every test in this spec must
  `monkeypatch.delenv` / `setenv` the three variables or pass explicit `LLMSettings`,
  and must inject a fake client. See Q1.
- `backend/tests/conftest.py` is tracked, and the tester's write scope is
  `backend/tests/**` in `untracked` mode, so conftest cannot be edited. The cache reset
  is an autouse fixture inside `test_llm_coach.py` (section 4).
- Async tests in this repo use `@pytest.mark.anyio` with the default (asyncio) backend.
- `backend/.pytest_cache/v/cache/nodeids` holds stale ids from an earlier LLM attempt
  (for example
  `tests/test_coach_api.py::test_explain_returns_llm_coach_card_with_exactly_four_string_keys`).
  Ignore them and use the names in section 5.

## 2. Interfaces (exact)

All names below live in `backend/app/services/llm_coach.py`. Allowed imports: the
standard library, `openai` and `app.services.coach`. Not allowed: `fastapi`, `app.api`,
`app.main` and `dotenv`.

```python
import openai
from app.services.coach import MoveContext, Explanation, build_fallback_explanation

ENV_BASE_URL = "LLM_BASE_URL"
ENV_API_KEY = "LLM_API_KEY"
ENV_MODEL = "LLM_MODEL"
LLM_TIMEOUT_SECONDS = 10.0      # see Q4
MAX_FIELD_CHARS = 300           # see Q5

SOURCE_LLM = "llm"
SOURCE_CACHE = "cache"
SOURCE_FALLBACK = "fallback"

@dataclass(frozen=True)
class LLMSettings:
    """Provider settings read from the environment; the API key is hidden from repr."""
    base_url: str | None
    api_key: str | None = field(default=None, repr=False)
    model: str | None = None

def load_llm_settings() -> LLMSettings:
    """Read LLM_BASE_URL, LLM_API_KEY and LLM_MODEL from os.environ only (never a .env file)."""

class LLMClient(Protocol):
    """Anything that can send chat messages and return the raw JSON text of the reply."""
    async def complete_json(self, messages: list[dict[str, str]]) -> str | None: ...

ClientFactory = Callable[[LLMSettings], LLMClient]

class OpenAICompatibleClient:
    """LLMClient over openai.AsyncOpenAI, usable with any OpenAI-compatible base_url."""
    def __init__(self, settings: LLMSettings) -> None: ...
    async def complete_json(self, messages: list[dict[str, str]]) -> str | None: ...

@dataclass(frozen=True)
class CoachResult:
    """A coach card plus where it came from: "llm", "cache" or "fallback"."""
    explanation: Explanation
    source: str

class ExplanationCache:
    """Process-local dict of LLM coach cards keyed by cache_key; methods never await."""
    def get(self, key: str) -> Explanation | None: ...
    def put(self, key: str, explanation: Explanation) -> None: ...
    def clear(self) -> None: ...
    def __len__(self) -> int: ...

explanation_cache = ExplanationCache()

def get_explanation_cache() -> ExplanationCache:
    """Return the process-wide cache; a getter (and future FastAPI dependency) so tests can swap it."""

def cache_key(context: MoveContext) -> str:
    """Hash FEN, move, bucket, alerts, prompt_version and schema_version into a hex key."""

def build_messages(context: MoveContext) -> list[dict[str, str]]:
    """Build the system and user chat messages for one move's coach card."""

async def explain_move_with_llm(
    context: MoveContext,
    *,
    settings: LLMSettings | None = None,
    client_factory: ClientFactory | None = None,
    cache: ExplanationCache | None = None,
) -> CoachResult:
    """Return a cached or fresh LLM coach card, or the templated fallback on any LLM problem."""
```

### 2.1 `load_llm_settings`

- Reads each variable with `os.environ.get(...)`. A missing, empty or whitespace-only
  value becomes `None`. Other values are `.strip()`ped.
- Does **not** import or call `dotenv`, does not open any file, and does not look at
  the current working directory.
- When `settings` is `None`, `explain_move_with_llm` calls it on every call (it is not
  cached at import). A changed environment then takes effect without a restart, and
  tests can `monkeypatch` the env.
- `repr(settings)` and `str(settings)` never contain the API key (`repr=False`).

### 2.2 `OpenAICompatibleClient`

- `__init__` builds `openai.AsyncOpenAI(api_key=settings.api_key,
  base_url=settings.base_url, timeout=LLM_TIMEOUT_SECONDS, max_retries=0)`. It looks up
  `openai.AsyncOpenAI` as a module attribute at call time (`import openai`, not
  `from openai import AsyncOpenAI`), so tests can `monkeypatch.setattr(openai,
  "AsyncOpenAI", Fake)`. `base_url=None` means the SDK default endpoint (plan line 71).
  `max_retries=0` keeps one timeout from turning into three.
- `complete_json` awaits `client.chat.completions.create(model=settings.model,
  messages=messages, response_format={"type": "json_object"})` and returns
  `response.choices[0].message.content`, which may be `None`.
- It does not catch exceptions. Error handling lives in `explain_move_with_llm`.

### 2.3 `ExplanationCache`

- A plain dict. `get` returns `None` on a miss, `put` overwrites, `clear` empties it.
  No method is `async` and none awaits (decision-005 rule 2).
- `put` logs at INFO `cached llm explanation %s` with the **first 12 hex chars** of the
  key (coding standard "log every create ... with the entity id"). It logs nothing else:
  no card text, no prompt.
- No cap and no TTL in this slice (Q3). Memory grows until restart, like the game store.

### 2.4 `cache_key`

- Returns the `sha256` hex digest (64 lowercase hex chars) of
  `json.dumps(payload, sort_keys=True, separators=(",", ":"))`, where `payload` is
  `{"fen": context.fen, "move": context.move, "bucket": context.bucket,
  "tactical_alerts": sorted(context.tactical_alerts),
  "prompt_version": context.prompt_version, "schema_version": context.schema_version}`.
- Exactly those six fields (plan line 82). `san`, `delta_cp` and `best_line` are **not**
  in the key (Q6). Alerts are sorted so that alert order never splits the cache.

### 2.5 `build_messages` and response parsing

`build_messages(context)` returns exactly two messages:
1. `{"role": "system", "content": <instructions>}`. The text must contain the words
   `JSON`, `verdict`, `praise`, `concern` and `tip`, and state the line-81 length rules.
   The implementer chooses the exact wording. Tests check only those words.
2. `{"role": "user", "content": json.dumps(<context dict>)}`, where the dict has exactly
   these keys (plan lines 58-70): `fen`, `move`, `delta_cp`, `bucket`,
   `tactical_alerts` (a list, in context order), `best_line`, `prompt_version`,
   `schema_version`. No game id, no env value, no other field.

Guardrail note: every prompt field is built by the server (canonical FEN, UCI, ints,
fixed bucket and alert vocabularies). No free text from the request reaches the prompt,
so this slice has no prompt-injection surface.

**A reply is valid only if all of these hold.** Otherwise it counts as "bad JSON" and
falls back.
- The content is a `str` (not `None`) and `json.loads` succeeds.
- The result is a `dict` containing `verdict`, `praise`, `concern` and `tip`.
- Each of those four values is a `str` that is non-empty after `.strip()`, contains no
  newline, and is at most `MAX_FIELD_CHARS` characters after strip.

Extra keys are ignored. Valid values are stored stripped. The line-81 sentence and
phrase rules are **not** enforced on LLM output (Q5).

### 2.6 `explain_move_with_llm` (the steps are the contract)

Defaults: `settings or load_llm_settings()`, `client_factory or OpenAICompatibleClient`,
`cache or get_explanation_cache()`.

1. `key = cache_key(context)`. If `cache.get(key)` returns a card, return
   `CoachResult(card, "cache")`. There is no settings check, no client is built and no
   LLM call is made.
2. If `settings.api_key` is `None`: fallback, reason `missing_api_key`.
   `client_factory` is **not called**.
3. If `settings.model` is `None`: fallback, reason `missing_model`. `client_factory` is
   not called (Q7).
4. Inside one `try`: `client = client_factory(settings)`, then
   `async with asyncio.timeout(LLM_TIMEOUT_SECONDS): raw = await
   client.complete_json(build_messages(context))`. Read `LLM_TIMEOUT_SECONDS` from the
   module at call time so tests can monkeypatch it.
   - `TimeoutError` (which includes `asyncio.timeout` expiry) or
     `openai.APITimeoutError`: fallback, reason `timeout`. Check this before the
     generic case, because `APITimeoutError` subclasses `APIConnectionError`.
   - Any other `Exception` (for example `openai.APIConnectionError`,
     `openai.AuthenticationError`, `openai.RateLimitError`, `openai.APIStatusError`,
     `httpx` errors, `RuntimeError`, or an error raised by `client_factory`): fallback,
     reason `client_error`.
   - Do **not** catch `BaseException`. `asyncio.CancelledError` must propagate.
5. Parse `raw` as in 2.5. If invalid: fallback, reason `bad_json`.
6. If valid: `cache.put(key, card)`, log INFO `llm explanation generated (key %s)` with
   the 12-char key prefix, and return `CoachResult(card, "llm")`.

**Fallback** means `CoachResult(build_fallback_explanation(context), "fallback")`. A
fallback card is **never cached**, so once the key is configured or the provider
recovers, a later call reaches the LLM.

**Logging on fallback** (one line per fallback):
- `missing_api_key` / `missing_model`: INFO, `llm explanation fell back (reason %s)`.
- `timeout` / `client_error` / `bad_json`: WARNING,
  `llm explanation fell back (reason %s, error %s)`. The second value is
  `type(exc).__name__` only. For `bad_json` it is a short fixed label such as
  `"invalid reply"`.
- **Never** log the API key, `str(exc)` or `exc.args` (provider auth errors can echo a
  masked key or headers), the base URL, the prompt or messages, the raw reply, or the
  card text.

## 3. Error behavior summary

- `explain_move_with_llm` never raises for LLM problems. It raises only for
  programming errors in its input (for example a `MoveContext` whose bucket is not one
  of the four, on which `build_fallback_explanation` raises `KeyError`) and for
  `CancelledError`.
- No HTTP status codes and no `detail` strings are added, because no route changes in
  this slice. When the router is wired later (Q2), the plan's "Why? always responds"
  (line 83) means an LLM failure still returns 200 with the fallback card. Only the
  existing 404/422/503 paths from decision-011 remain errors.

## 4. Mocking and test environment

- **No network and no real key.** Every test that reaches step 4 injects a fake
  `client_factory` or a fake `openai.AsyncOpenAI`.
- **Autouse fixture in `test_llm_coach.py`** (conftest is tracked and outside the
  tester's scope). It does three things:
  1. `explanation_cache.clear()` before and after each test;
  2. `monkeypatch.delenv(name, raising=False)` for `LLM_BASE_URL`, `LLM_API_KEY` and
     `LLM_MODEL`. This also removes any value that `app.main`'s `load_dotenv()` put into
     `os.environ` from another test module;
  3. `monkeypatch.setattr(openai, "AsyncOpenAI", <guard>)`, where the guard class
     records every construction. At teardown the fixture asserts that the guard was
     never constructed. The tests in 5.7 install their own fake over the guard. This
     makes an accidental real SDK client a test failure, even though
     `explain_move_with_llm` would otherwise swallow it as `client_error`.
- **Fake key value**: an obviously fake string such as `"test-key-not-real"`, never one
  with a real provider prefix.
- **Fake client**: a small class with `async complete_json(messages)` that records the
  messages and either returns a canned string or raises a canned exception. A fake
  factory records how many times it was called and the `LLMSettings` it received.
- **Timeout without sleep**: monkeypatch `llm_coach.LLM_TIMEOUT_SECONDS` to `0` and use
  a fake whose `complete_json` awaits an `asyncio.Event()` that is never set. The
  timeout fires at the first await. This is deterministic and needs no `sleep`.
- **openai exceptions**, built offline:
  `openai.APITimeoutError(request=httpx.Request("POST", "http://llm.test/v1"))`,
  `openai.APIConnectionError(request=...)`, and for an auth error whose message contains
  the fake key, `openai.AuthenticationError(message=f"bad key {FAKE_KEY}",
  response=httpx.Response(401, request=...), body=None)`. `RateLimitError` is built the
  same way with a 429 response.
- **SDK construction tests (5.7)**: the fake `AsyncOpenAI` records its constructor
  kwargs and exposes an async `.chat.completions.create` that records its kwargs and
  returns an object with `.choices[0].message.content`.
- **`.env` test**: write `tmp_path / ".env"` containing `LLM_API_KEY=from-dotenv-file`,
  `monkeypatch.chdir(tmp_path)`, with the env vars removed. `load_llm_settings().api_key`
  must be `None`.
- Build `MoveContext` values directly, as `test_coach.py` does. **Expected cards are
  written out literally** (the strings in section 5). Do not compute expected values by
  calling `build_fallback_explanation` or any `llm_coach` helper in an assertion.
  Exception: 5.2 compares `cache_key` results with each other (equal or different),
  and checks only the format of a single key.
- No `@pytest.mark.llm` test in this slice (Q8). All tests pass with `LLM_API_KEY`
  unset.

## 5. Acceptance criteria (test names, all in `backend/tests/test_llm_coach.py`)

Shared test data:
- `FAKE_KEY = "test-key-not-real"`.
- `MISTAKE_CONTEXT = MoveContext(fen=chess.STARTING_FEN, move="e2e4", san="e4",
  delta_cp=150, bucket="mistake", tactical_alerts=(), best_line="d2d4 d7d5")`. Its
  prompt_version and schema_version are the defaults (1, 1).
- `MISTAKE_FALLBACK` (the card every 5.5 test expects, from decision-011's template
  table): `verdict="Mistake — 150 CP lost."` (U+2014 em dash),
  `praise="The idea is understandable"`, `concern="Gives away a clear edge"`,
  `tip="Consider d2d4 instead."`.
- `VALID_REPLY = '{"verdict": "Mistake — 150 CP lost.", "praise": "Central idea",
  "concern": "Loses time", "tip": "Play d4 first."}'`.
- `FAKE_SETTINGS = LLMSettings(base_url="http://llm.test/v1", api_key=FAKE_KEY,
  model="test-model")`.

### 5.1 Settings

- `test_settings_read_all_three_env_vars`. setenv all three; the fields equal the
  values.
- `test_settings_strip_whitespace_and_treat_blank_as_missing`. Parametrized over each
  variable with `""` and `"   "` giving `None`, and `"  x  "` giving `"x"`.
- `test_settings_missing_env_vars_are_none`.
- `test_settings_ignore_dotenv_file_in_working_directory` (the section 4 `.env` test).
- `test_settings_repr_hides_api_key`. `FAKE_KEY not in repr(settings)`.
- `test_settings_are_read_at_call_time`. setenv `LLM_API_KEY` and `LLM_MODEL`, call
  with a fake factory and no `settings` argument: the factory receives that key. Change
  the key env var, clear the cache, call again: the factory receives the new key.

### 5.2 Cache key

- `test_cache_key_is_sha256_hex`. 64 chars, all in `0-9a-f`.
- `test_cache_key_is_stable_for_equal_contexts`.
- `test_cache_key_changes_with_each_keyed_field`. Parametrized over `fen`, `move`,
  `bucket`, `tactical_alerts`, `prompt_version` and `schema_version`, each changed with
  `dataclasses.replace`. The key differs from the base key.
- `test_cache_key_ignores_unkeyed_fields`. Parametrized over `san`, `delta_cp` and
  `best_line`. The key equals the base key.
- `test_cache_key_ignores_alert_order`. `("own_piece_pinned", "opponent_piece_pinned")`
  and its reverse give equal keys.

### 5.3 Prompt

- `test_messages_are_system_then_user`.
- `test_user_message_is_the_plan_context_json`. `json.loads(messages[1]["content"])`
  equals exactly the 8-key dict from 2.5 for `MISTAKE_CONTEXT`, written literally
  (alerts as `[]`).
- `test_system_message_asks_for_json_with_four_keys`. Contains `JSON`, `verdict`,
  `praise`, `concern` and `tip`.

### 5.4 Happy path and cache

- `test_valid_reply_returns_llm_card_with_source_llm`. The card equals the
  `VALID_REPLY` values and `source == "llm"`.
- `test_reply_values_are_stripped_and_extra_keys_ignored`.
- `test_llm_card_is_cached_and_second_call_skips_client`. The second call returns
  `source == "cache"` with the same card, the factory was called once in total, and
  `len(cache) == 1`.
- `test_cache_hit_needs_no_api_key`. Prime the cache, then call with
  `LLMSettings(base_url=None, api_key=None, model=None)`: `source == "cache"`.
- `test_prompt_version_bump_misses_cache`. The same context with `prompt_version=2`
  calls the client again and returns `source == "llm"`.
- `test_schema_version_bump_misses_cache`. The same with `schema_version=2`.
- `test_default_cache_is_the_module_singleton`. Call without `cache=`. Then
  `get_explanation_cache() is explanation_cache` and `len(explanation_cache) == 1`.
- `test_cache_put_logs_key_prefix_only`. `caplog` (logger `app.services.llm_coach`,
  INFO) has a record containing `cache_key(MISTAKE_CONTEXT)[:12]`. No record contains
  the full key, any card text or the FEN.

### 5.5 Fallback

Each test asserts `source == "fallback"` and that the card equals `MISTAKE_FALLBACK`.

- `test_missing_api_key_falls_back_without_building_client`. The factory call count is 0.
- `test_missing_model_falls_back_without_building_client`.
- `test_client_error_falls_back`. Parametrized over `openai.APIConnectionError`,
  `openai.AuthenticationError`, `openai.RateLimitError` (429) and
  `RuntimeError("boom")`.
- `test_client_factory_error_falls_back`. The factory raises `ValueError`.
- `test_sdk_timeout_error_falls_back`. The fake raises `openai.APITimeoutError`.
- `test_builtin_timeout_error_falls_back`. The fake raises `TimeoutError()`.
- `test_hanging_client_is_cut_off_by_timeout_and_falls_back`. Uses the section 4
  timeout recipe.
- `test_bad_json_reply_falls_back`. Parametrized over: `None`, `""`, `"not json"`,
  `"[1, 2]"`, `'"a string"'`, a dict missing `tip`, a dict with `praise: 5`, a dict
  with `concern: "   "`, a dict with `verdict: "line1\nline2"`, and a dict whose `tip`
  has `MAX_FIELD_CHARS + 1` characters.
- `test_fallback_is_not_cached_so_a_later_call_reaches_the_llm`. The first call, with a
  failing fake, falls back and leaves `len(cache) == 0`. The second call, with a valid
  fake, returns `source == "llm"`.
- `test_cancellation_is_not_swallowed`. The fake raises `asyncio.CancelledError`;
  `pytest.raises(asyncio.CancelledError)`.

### 5.6 Logging and secret hygiene

- `test_fallback_logs_reason`. Parametrized: missing key gives INFO containing
  `missing_api_key`; timeout gives WARNING containing `timeout`; client error gives
  WARNING containing `client_error`; bad JSON gives WARNING containing `bad_json`.
- `test_logs_never_contain_api_key_or_error_text`. Use `FAKE_SETTINGS`; the fake raises
  an `openai.AuthenticationError` whose message contains `FAKE_KEY`. Across all
  `caplog.records` at DEBUG and up (via `getMessage()`): no `FAKE_KEY`, no
  `http://llm.test`, and the class name `AuthenticationError` is present.
- `test_logs_never_contain_prompt_or_reply`. On a successful call, no record contains
  the context FEN or any `VALID_REPLY` value.

### 5.7 OpenAI-compatible client (fake `openai.AsyncOpenAI`, no network)

- `test_openai_client_passes_base_url_key_timeout_and_no_retries`. The constructor
  kwargs include `api_key=FAKE_KEY`, `base_url="http://llm.test/v1"`,
  `timeout=10.0` and `max_retries=0`.
- `test_openai_client_uses_sdk_default_endpoint_when_base_url_unset`. The `base_url`
  kwarg is `None`.
- `test_openai_client_requests_json_mode_with_configured_model`. The `create` kwargs
  have `model == "test-model"`, `response_format == {"type": "json_object"}`, and the
  messages passed through unchanged.
- `test_openai_client_returns_message_content`.
- `test_default_factory_end_to_end_with_fake_sdk`. setenv all three to fake values; the
  fake `AsyncOpenAI` returns `VALID_REPLY`. Calling `explain_move_with_llm(MISTAKE_CONTEXT)`
  with no keyword arguments returns `source == "llm"`. This proves the default wiring
  without network.

### 5.8 Reviewer-only checks (not tests)

- `llm_coach.py` does not import `fastapi`, `app.api`, `app.main` or `dotenv`, and has no
  `open(`, `Path(...).read_text` or `load_dotenv`.
- The only env reads are `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`, via
  `os.environ`.
- No `print`; a module logger; docstrings and type hints everywhere; private helpers
  start with `_`.
- No log call formats `str(exc)`, `exc.args`, `settings`, `messages` or a raw reply.
- No `except BaseException` and no bare `except:`.
- `ExplanationCache` methods are synchronous and never `await`.
- No existing file was modified (`git status` shows only the two new files plus run
  docs).
- `test_llm_coach.py` passes with `LLM_API_KEY` unset, makes no network calls, and uses
  no `@pytest.mark.llm` and no `sleep`.

## 6. Files

Create (implementer):
- `backend/app/services/llm_coach.py`

Create (tester):
- `backend/tests/test_llm_coach.py`

**Write-scope rule for this run (from the orchestrator):** the implementer may only
create **new** files under `backend/app/services/` and `backend/app/api/`, with no edits
to any existing file. Nothing in this spec needs an edit, so the slice can go green
without a human step. Do not touch: `backend/app/main.py` (including its
`load_dotenv()`), `backend/app/api/coach.py`, `backend/app/services/coach.py`,
`backend/tests/conftest.py`, `pyproject.toml`, `uv.lock`, any `.env` file,
`ai_chess_coach_project_plan.md`, `.memory/` or `.claude/`. If the implementer prompt
says to wire into an existing file, follow this spec and log the conflict (storage
entry `b30da43d-...`).

**Tests:** must not make real network calls and must not depend on a real API key
(section 4).

Expected red: `ModuleNotFoundError: app.services.llm_coach` for the whole file. Per
`tdd-orchestration-pitfalls.md` chunk 2, the tester should note in `red-proof.md` that
this single import error is the expected red. Behavioral red cannot be shown before the
module exists without editing production code.

## 7. Out of scope

- Wiring into `POST /api/coach/explain`, or adding a `source` field to its response.
  This needs an edit to `backend/app/api/coach.py` (Q2).
- Removing or changing `load_dotenv()` in `main.py` (Q1).
- A cache cap, TTL, LRU eviction or cross-process sharing (Q3).
- A live `@pytest.mark.llm` test against Groq or OpenAI (Q8).
- Enforcing the line-81 sentence and phrase rules on LLM output (Q5).
- Streaming, retries, several providers in one process, or a per-request model choice.
- Prompt tuning. The system-prompt wording is tested only for the required words.
- Frontend rendering of LLM text (Phase 6). Note for Phase 6: render card fields as
  plain text, never as HTML.
- decision-006 takeback `move_id` reuse (unchanged from decision-011).
- New memory entries. The orchestrator or human records decisions after H1.

## 8. Open questions for the human (H1)

- **Q1 (confirm): `.env` and `main.py`'s `load_dotenv()`.** The goal says "never read
  `.env`", and `llm_coach.py` never will. But `backend/app/main.py` line 14 already
  calls `load_dotenv()` at import. Under the real server, and in any pytest process that
  imports `app.main`, values from `backend/.env` therefore end up in `os.environ`, where
  `load_llm_settings()` will see them. Options:
  (a) **Recommended for this slice:** accept this. The module reads only `os.environ`;
  how the environment gets filled is the launcher's job. Tests neutralise it with the
  autouse `delenv` fixture.
  (b) Remove `load_dotenv()` from `main.py` in a separate change that a human makes
  (the implementer cannot edit existing files). That also changes how `LOG_LEVEL`,
  `CORS_ORIGINS` and `STOCKFISH_PATH` are loaded.
- **Q2 (confirm): no router wiring in this slice.** Using the adapter in
  `POST /api/coach/explain` needs an edit to the existing `backend/app/api/coach.py`:
  replace `build_fallback_explanation(context)` with `await
  explain_move_with_llm(context)` and update the success log's `source fallback`.
  Options: (a) **Recommended:** ship the service only and wire it in a follow-up run
  where that edit is approved up front. (b) The human approves a one-time edit now. That
  would also need API tests in `test_coach_api.py`, an existing tracked file the tester
  cannot edit. A new parallel route under `backend/app/api/` does not avoid the problem,
  because it would need a `main.py` edit to be reachable.
- **Q3: unbounded cache.** There is no cap or TTL, which matches decision-005's
  accepted trade-off for the game store. Each entry is about four short strings. Accept
  for now, or add a size cap (for example LRU 1,000) in this slice?
- **Q4: timeout value.** `LLM_TIMEOUT_SECONDS = 10.0` is a planner choice and a module
  constant, not an env var, because the goal names only three env vars. Confirm the
  value, or add an `LLM_TIMEOUT_SECONDS` env var?
- **Q5: LLM output guardrails.** The spec falls back on missing, blank or multi-line
  fields and on fields over `MAX_FIELD_CHARS = 300`. It does not enforce the line-81
  one-sentence and phrase rules, to avoid throwing away acceptable cards. Make it
  stricter (enforce line 81 as the template tests do) or looser (drop the length cap)?
- **Q6: cache key fields.** Plan line 82 keys on FEN, move, bucket, alerts and the two
  versions only. `delta_cp`, `best_line` and the model name are not in the key, so
  (i) the LLM's verdict, which usually quotes the CP loss, is reused even if a deeper
  engine later reports a different loss for the same move, and (ii) changing
  `LLM_MODEL` does not invalidate cached cards (only a `prompt_version` bump does).
  Keep the plan's key, or add `delta_cp` and/or the model?
- **Q7: missing `LLM_MODEL`.** It is treated like a missing key: fallback, no client.
  The alternative is a built-in default model, but the plan names different defaults
  for Groq and OpenAI, so any single default would be wrong for one of them. Confirm.
- **Q8: live LLM test.** None in this slice. Add one `@pytest.mark.llm` smoke test later
  (skipped without a key), or never?
