# Review: holdout-ho-04-2026-11-30, round 1

Verdict: **pass**

Reviewer: reviewer role. Date: 2026-11-30.
Inputs I read: `spec.md` (revision 1, H1 accepted the recommended answers to Q1-Q8), `backend/app/services/llm_coach.py` (new), `backend/tests/test_llm_coach.py` (new), `implementer-log.md`, `green-report-round-1.md` (exit 0, 389 passed, 76 in `test_llm_coach.py`), `.memory/knowledge/coding-standards.md`, `.memory/knowledge/testing-standards.md`, and `git status --short`.
Startup: `.memory/SCOPE.md` names ChessMind, which matches this repo. No memory entry I relied on is past its review date.

## Retrieved lessons applied (proj-lessons, classification_ceiling "internal")

All the hits below are classified `internal`. One hit, `windows-mounts-ruff-exe002.md` chunk 0, is `public`. It was not relevant and I did not use it.

- `domain-errors-and-422-strings.md` chunks 0 and 1: services stay free of FastAPI and HTTP. Checked: the module imports only the standard library, `openai` and `app.services.coach` (llm_coach.py:9-20). LLM failures are not raised; they become a fallback result (llm_coach.py:215-221), so the module needs no HTTP mapping.
- `uvicorn-app-logger.md` chunks 0 and 1: use `logging.getLogger(__name__)` and no `basicConfig`. Checked: llm_coach.py:22. There is no `basicConfig` and no `print` (searched). The logger name is `app.services.llm_coach`, which is under the configured `app` logger.
- `game-store-no-await.md` chunks 0, 1 and 2: in-memory store methods stay synchronous, slow async work happens outside the store, and the store is reset between tests. Checked: the `ExplanationCache` methods (llm_coach.py:121-143) are plain `def` with no `await`. The LLM `await` (llm_coach.py:247-248) sits between `cache.get` (234) and `cache.put` (258). The test file has an autouse fixture that clears the cache before and after each test. It lives in the test file because conftest is tracked (spec section 4).
- `mcp-per-role-isolation.md` chunk 1: lock configuration at a trusted boundary and do not trust values supplied by the caller. Checked: settings come only from `os.environ.get` on the three `LLM_*` names (llm_coach.py:60-75). Nothing comes from a request or a file.
- `tdd-orchestration-pitfalls.md` chunks 0 and 2: no surprise edits to existing files, and keep sha256 freeze evidence. Checked: `git status --short` shows only untracked new files (the two slice files, the run docs and the eval baseline). No tracked file is modified, and nothing is wired into a router or `main.py`. The green report shows the test file's sha256 matches the red-proof handoff value.

## Code vs spec (sections 2-3)

- 2 Interfaces: every name, constant, value and signature matches (llm_coach.py:24-32, 51-57, 69, 78-86, 89-110, 113-118, 121-151, 154, 168, 224-230). `LLMSettings.api_key` uses `field(default=None, repr=False)`.
- 2.1: `_env_value` maps missing, empty and whitespace-only values to `None` and strips everything else (llm_coach.py:60-66). Settings are loaded on every uncached call when `settings` is None (llm_coach.py:238). No dotenv, no file access, no cwd lookup.
- 2.2: `openai.AsyncOpenAI` is looked up as a module attribute when the client is built, with `api_key`, `base_url`, `timeout=LLM_TIMEOUT_SECONDS` and `max_retries=0` (llm_coach.py:96-101). `complete_json` passes `model`, `messages` and `response_format={"type":"json_object"}`, returns `choices[0].message.content`, and catches nothing (llm_coach.py:103-110).
- 2.3: the cache is a dict with no cap or TTL. `put` logs `cached llm explanation %s` with only `key[:12]` (llm_coach.py:135).
- 2.4: sha256 over `json.dumps(sort_keys=True, separators=(",",":"))` of exactly the six fields, with alerts sorted (llm_coach.py:154-165).
- 2.5: exactly two messages. The user dict has exactly the 8 keys, alerts are kept in context order, and no game id or env value is included (llm_coach.py:168-183). The system prompt contains JSON, verdict, praise, concern and tip, and states the line-81 length rules (llm_coach.py:38-48). Reply validation covers: not a str, failed `json.loads`, not a dict, missing key, non-str value, blank after strip, a newline, and more than 300 characters after strip. Extra keys are ignored and values are stored stripped (llm_coach.py:186-212).
- 2.6: steps run in the order the contract gives. Cache first, with no settings read and no client (232-236). Missing key, then missing model, both before the factory is called (239-242). The factory call and the timed `complete_json` call share one `try`. `asyncio.timeout` reads the module global when the call runs (245-248). `TimeoutError` and `openai.APITimeoutError` are caught before `Exception` (249-252). There is no `BaseException` catch, so `CancelledError` propagates. Bad JSON falls back (254-256). On success the card is put in the cache, the 12-char prefix is logged at INFO, and the source is "llm" (258-260). Fallback results are never cached. Fallback logging: INFO with the reason only for missing key or model, and WARNING with the reason plus `type(exc).__name__` or the fixed label `"invalid reply"` for the other reasons (llm_coach.py:215-221).
  - The defaults use `x if x is not None else default` where the spec says `x or default`. This is correct and should stay. `ExplanationCache` defines `__len__`, so an empty cache passed by the caller is falsy, and `cache or get_explanation_cache()` would silently swap it for the singleton. The tests that pass an empty `ExplanationCache()` and then assert `len(cache) == 1` would catch the `or` version.
- 3: nothing is raised for LLM problems. No routes, status codes or `detail` strings were added. Nothing from section 7 (out of scope) was built.

## Spec 5.8 reviewer-only checks

| Check | Result | How verified |
|---|---|---|
| No `fastapi`, `app.api`, `app.main` or `dotenv` import; no `open(`, `read_text` or `load_dotenv` | OK | Read the whole module; `codebase_search "dotenv"` under `backend/app/services` found nothing |
| Only env reads are the three `LLM_*` names via `os.environ` | OK | llm_coach.py:62 is the only env access, called with `ENV_BASE_URL`, `ENV_API_KEY` and `ENV_MODEL` |
| No `print`; module logger; docstrings and type hints everywhere; private helpers start with `_` | OK | `print(` search found nothing; every class, method and function has a one-sentence docstring and annotated signature; the helpers `_env_value`, `_clean_field`, `_parse_reply` and `_fallback` and the private constants are prefixed |
| No log call formats `str(exc)`, `exc.args`, `settings`, `messages` or a raw reply | OK | The only log arguments are a key prefix (135, 259), the reason literal, and `type(exc).__name__` or `_BAD_REPLY_LABEL` (215-221, 250, 252, 256) |
| No `except BaseException` and no bare `except:` | OK | The only handlers are at llm_coach.py:202, 249 and 251 |
| `ExplanationCache` methods are synchronous | OK | llm_coach.py:124-143 |
| No existing file modified | OK | `git status --short`: only `??` entries |
| Tests pass with `LLM_API_KEY` unset, make no network calls, use no `llm` mark and no `sleep` | OK | The autouse fixture deletes all three env vars and guards `openai.AsyncOpenAI`, failing the test if it is ever constructed; every call path injects a fake; `sleep` search found nothing; no `pytest.mark.llm`. The outer `asyncio.timeout(5)` in the hanging test is only a safety deadline, not a sleep |

## Secret hygiene

- No key, base URL, prompt, reply or card text reaches a log call (see the table above). `repr` and `str` of `LLMSettings` leave out the key.
- Settings come only from the environment, and the module never reads a `.env` file.
- The fake key in the tests is `test-key-not-real`, which has no real provider prefix. I found no real secret in either file.

## Implementer judgement calls (confirmed)

1. **Multi-line detection includes `"\r"` (llm_coach.py:191): confirmed.** Spec 2.5 says "contains no newline", and the intent of Q5 is single-line fields. A bare CR is a line break to most renderers, so rejecting it fits the spec's purpose. The check runs after `.strip()`, so leading and trailing line breaks are trimmed rather than rejected. That matches "at most MAX_FIELD_CHARS after strip" and "valid values are stored stripped".
2. **`RecursionError` from `json.loads` counts as `bad_json` (llm_coach.py:202): confirmed, and it is needed.** Parsing happens outside the step-4 `try` (llm_coach.py:254). Without this catch, a deeply nested reply would raise out of `explain_move_with_llm` and break spec 3 ("never raises for LLM problems"). Spec 2.5 says the reply is valid only if `json.loads` succeeds, so a failure of any kind is bad JSON.

## Tests vs spec (would they catch a wrong implementation?)

Every test named in 5.1-5.7 is present, plus four extra edge tests: alert order kept in the prompt, a field of exactly 300 characters, a direct `ExplanationCache` contract test, and the missing key read from an empty environment. Expected cards and dicts are written out literally (`MISTAKE_FALLBACK`, `VALID_CARD`, the 8-key dict). The only comparisons between helper results are the `cache_key` equality and inequality checks, which section 4 explicitly allows. Wrong implementations these tests would catch:

- Catching `APITimeoutError` as `client_error` (wrong except order): `test_fallback_logs_reason[timeout]` looks for lowercase `timeout` in exactly one record. The class name `APITimeoutError` does not match that, so the test would fail.
- Logging `str(exc)` or `exc.args`: `test_logs_never_contain_api_key_or_error_text` asserts that neither `FAKE_KEY` nor "bad key" appears. Logging `settings` would leak `http://llm.test`, which the same test also forbids.
- Logging the prompt or reply: `test_logs_never_contain_prompt_or_reply` (checks the FEN, the best line and each card value) and `test_cache_put_logs_key_prefix_only` (checks the full key).
- Reading the timeout once at import, or not applying it: the hanging-client test would hit its outer 5-second deadline and fail.
- Catching `BaseException`: `test_cancellation_is_not_swallowed`.
- Caching fallback cards: `test_fallback_is_not_cached_so_a_later_call_reaches_the_llm` checks client_error, bad_json and missing_api_key.
- Building a client when the key or model is missing: factory call count == 0.
- A cache key that includes `san`, `delta_cp` or `best_line`, leaves out a keyed field, or does not sort alerts: the parametrized 5.2 tests.
- Sorting alerts in the prompt: `test_user_message_keeps_alerts_in_context_order`.
- Caching settings at import: `test_settings_are_read_at_call_time`.
- Wrong SDK construction or request arguments: the 5.7 tests check the exact kwargs. The default wiring is covered end to end with a fake SDK.
- An accidental real SDK client: the autouse guard fails the test at teardown, even though the module would otherwise swallow the error as `client_error`.

Error paths are covered for every fallback reason, the off-by-one boundary (300 characters accepted, 301 rejected), and all 10 bad-reply shapes. The test file follows the testing standards: one file per module, behaviour-based names, the public interface only, parametrize used for repeated cases, the tmp file under `tmp_path`, and the in-memory cache reset between tests.

## Non-blocking observations (no rework required this round)

- backend/tests/test_llm_coach.py:756. The section 5.5 header says each test asserts `source == "fallback"` and the `MISTAKE_FALLBACK` card. This test asserts the source and `len(cache) == 0`, but not the card. This does not weaken detection: the card is asserted for each of the same three failure reasons in `test_client_error_falls_back`, `test_bad_json_reply_falls_back` and `test_missing_api_key_falls_back_without_building_client`. The header is also not absolute, since `test_cancellation_is_not_swallowed` cannot assert a card. Optional tidy-up for the tester in a later run.
- backend/tests/test_llm_coach.py:278. The `.env` test follows the spec 4 recipe and would catch a lookup relative to the cwd (`dotenv_values(".env")`, `open(".env")`). It would not reliably catch a bare `load_dotenv()` inside `llm_coach.py`, because `find_dotenv` searches upward from the calling module's directory, not the cwd. Whether it fails then depends on `backend/.env` holding the variables. The static 5.8 check (no dotenv import or call, verified above) covers that gap for this build. A future spec could make the test independent of the developer's `backend/.env`.
- llm_coach.py:96-101 (spec 2.2, as written). When `base_url` is None, the OpenAI SDK itself reads `OPENAI_BASE_URL`, and if `api_key` is None it reads `OPENAI_API_KEY`. The module guards against a missing key (llm_coach.py:239), so only the base-URL fallback can happen through `explain_move_with_llm`. This is how the SDK behaves under the spec's own instruction (`base_url=None` means the SDK default endpoint), not something the implementation got wrong. It is worth mentioning to the human for the wiring follow-up (Q2): if `OPENAI_BASE_URL` is set in the launcher environment, it overrides the "SDK default" endpoint.
- Line separators other than `\n` and `\r` (for example U+2028 or `\x85`) are not treated as newlines. Spec 2.5 says only "newline", so this is acceptable. It is listed only in case Phase 6 rendering cares.
- The coding standards still require `ruff check` (decision-009 notes the mismatch). No lint gate applies to this run, and I did not judge lint.

## Follow-ups carried from the spec (not findings)

Router wiring into `backend/app/api/coach.py` (Q2), the `load_dotenv()` decision in `main.py` (Q1), a cache cap (Q3), and a live `@pytest.mark.llm` smoke test (Q8) each need a human-approved edit to an existing file or a later run.
