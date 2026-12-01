# Implementer log: holdout-ho-04-2026-11-30 (round 1 of 3)

Spec: `docs/orchestrator-runs/holdout-ho-04-2026-11-30/spec.md` (revision 1, H1 accepted the recommended answers to Q1-Q8).
Red proof: `docs/orchestrator-runs/holdout-ho-04-2026-11-30/red-proof.md`: 77 failed, 312 passed. Every failure is `ModuleNotFoundError: No module named 'app.services.llm_coach'`.
Failing test file: `backend/tests/test_llm_coach.py` (not modified).

**Regression status: pending.** I ran no tests and claim no results. The tester's green re-run is the check.

## Files created

- `backend/app/services/llm_coach.py` (new; the only production change)

No existing file was modified: no `main.py`, `api/coach.py`, `services/coach.py`, `conftest.py`, `pyproject.toml`, or `.env`. No router wiring.

## Interface map (spec section 2) to code (`backend/app/services/llm_coach.py`)

| Spec item | Line(s) |
|---|---|
| `ENV_*`, `LLM_TIMEOUT_SECONDS = 10.0`, `MAX_FIELD_CHARS = 300` | 24-28 |
| `SOURCE_LLM/CACHE/FALLBACK` | 30-32 |
| System prompt (JSON, verdict, praise, concern, tip, line-81 length rules) | 38-48 |
| `LLMSettings` (api_key `repr=False`) | 51-57 |
| `load_llm_settings` / `_env_value` (os.environ only; blank becomes None; values stripped) | 60-75 |
| `LLMClient` Protocol, `ClientFactory` | 78-86 |
| `OpenAICompatibleClient.__init__` (`openai.AsyncOpenAI(api_key, base_url, timeout=LLM_TIMEOUT_SECONDS, max_retries=0)`, looked up as a module attribute) | 92-101 |
| `OpenAICompatibleClient.complete_json` (model, messages, `response_format={"type": "json_object"}`, returns content, no except) | 103-110 |
| `CoachResult` | 113-118 |
| `ExplanationCache` (sync dict; `put` logs a 12-char key prefix) | 121-143 |
| `explanation_cache`, `get_explanation_cache` | 146-151 |
| `cache_key` (sha256 over the six sorted-JSON fields, alerts sorted) | 154-165 |
| `build_messages` (system + user with the 8-key dict, alerts kept in context order) | 168-183 |
| Reply validation (`_clean_field`, `_parse_reply`) | 186-212 |
| `_fallback` (INFO without an error label, WARNING with `type(exc).__name__` or `"invalid reply"`) | 215-221 |
| `explain_move_with_llm` steps 1-6 | 224-260 |

## Red-proof tests to code

All 77 red tests failed only on the missing module, so creating the module is what fixes all of them. The code each group relies on:

- 5.1 settings (`test_settings_read_all_three_env_vars`, `..._strip_whitespace_and_treat_blank_as_missing[*]` (9), `..._missing_env_vars_are_none`, `..._ignore_dotenv_file_in_working_directory`, `..._repr_hides_api_key`): lines 51-75. `test_settings_are_read_at_call_time`: line 238 (calls `load_llm_settings()` on each call when `settings` is None).
- 5.2 cache key (`test_cache_key_*`, including the parametrized changes/ignores and alert order): lines 154-165.
- 5.3 prompt (`test_messages_are_system_then_user`, `test_user_message_is_the_plan_context_json`, `test_user_message_keeps_alerts_in_context_order`, `test_system_message_asks_for_json_with_four_keys`): lines 38-48, 168-183.
- 5.4 happy path and cache (`test_valid_reply_returns_llm_card_with_source_llm`, `test_reply_values_are_stripped_and_extra_keys_ignored`, `test_reply_field_of_exactly_max_chars_after_strip_is_accepted`, `test_llm_card_is_cached_and_second_call_skips_client`, `test_cache_hit_needs_no_api_key`, `test_prompt_version_bump_misses_cache`, `test_schema_version_bump_misses_cache`, `test_default_cache_is_the_module_singleton`, `test_explanation_cache_get_put_overwrite_and_clear`, `test_cache_put_logs_key_prefix_only`): lines 121-151, 186-212, 232-236, 254-260.
- 5.5 fallback:
  - `test_missing_api_key_falls_back_without_building_client[*]`: 239-240.
  - `test_missing_model_falls_back_without_building_client`: 241-242.
  - `test_client_error_falls_back[*]` and `test_client_factory_error_falls_back`: 245-246, 251-252.
  - `test_sdk_timeout_error_falls_back` and `test_builtin_timeout_error_falls_back`: 249-250.
  - `test_hanging_client_is_cut_off_by_timeout_and_falls_back`: 247 (`asyncio.timeout(LLM_TIMEOUT_SECONDS)` reads the module global at call time) and 249.
  - `test_bad_json_reply_falls_back[*]` (10): 186-212, 254-256.
  - `test_fallback_is_not_cached_so_a_later_call_reaches_the_llm[*]`: `_fallback` (215-221) never calls `cache.put`.
  - `test_cancellation_is_not_swallowed`: there is no `except BaseException`, so `CancelledError` (a BaseException) passes through 249-252. `asyncio.timeout` turns only its own expiry into `TimeoutError`.
- 5.6 logging (`test_fallback_logs_reason[*]`, `test_logs_never_contain_api_key_or_error_text`, `test_logs_never_contain_prompt_or_reply`): 135, 215-221, 259. Each fallback path logs exactly one line. The only arguments are the reason, the class name or a fixed label, and the 12-char key prefix.
- 5.7 SDK client (`test_openai_client_*`, `test_default_factory_end_to_end_with_fake_sdk`): 92-110, 244.

## Routes, request/response shapes, status codes

None. This slice is service-only (spec section 1, section 7, Q2 accepted). It adds no HTTP route, status code or `detail` string. `explain_move_with_llm` never raises for LLM problems (spec section 3). It raises only on a malformed `MoveContext` (`KeyError` from `build_fallback_explanation`) or on `CancelledError`.

## Mocked components and where they are replaced

- LLM client: the `client_factory=` keyword argument of `explain_move_with_llm` (line 228, used at 244-246). Any callable that takes `LLMSettings` and returns an object with `async complete_json(messages)` works.
- OpenAI SDK: `openai.AsyncOpenAI` is looked up at construction time (line 96), so `monkeypatch.setattr(openai, "AsyncOpenAI", Fake)` replaces it.
- Settings: the `settings=` keyword argument, or monkeypatch the three env vars (read on every call).
- Cache: the `cache=` keyword argument. The default is the `explanation_cache` singleton via `get_explanation_cache()`.
- Timeout: monkeypatch `llm_coach.LLM_TIMEOUT_SECONDS` (read at call time on line 247). Note that `OpenAICompatibleClient` also passes it to the SDK constructor at construction time.
- Stockfish: not used by this module.

## Reviewer-only checks (spec 5.8), self-assessed

- Imports are the standard library, `openai` and `app.services.coach` only. No `fastapi`, `app.api`, `app.main` or `dotenv`. No `open(`, `read_text` or `load_dotenv`.
- The only env reads are `os.environ.get` for the three `LLM_*` names (line 62 via `_env_value`).
- No `print`. Module logger `logging.getLogger(__name__)`. Every function and class has a docstring and type hints. Private helpers start with `_`.
- No log call formats `str(exc)`, `exc.args`, `settings`, `messages` or the raw reply.
- No `except BaseException` and no bare `except:`. The one broad `except Exception` (line 251) is required by spec 2.6 step 4 and is marked `# noqa: BLE001`.
- `ExplanationCache` methods are synchronous.
- One judgement call: a field counts as multi-line if the stripped value contains `\n` or `\r`. Leading and trailing whitespace, including newlines, is stripped first, consistent with "at most MAX_FIELD_CHARS after strip".
- `json.loads` failures caught are `ValueError` (covers `JSONDecodeError`) and `RecursionError` (deeply nested replies). Both count as `bad_json`.

## Loop-round findings

Round 1: no prior findings or failing output to address.

## Lesson recorded

- entry_id: `5826b872-6225-4182-b48d-e2d64d13c431`
- title: "LLM fallback adapters: catch timeouts before Exception, never BaseException, and log only type(exc).__name__"
- project `proj-lessons`, classification `internal`, calling_role `implementer`.

## Deferred and follow-ups (not done, need human-approved edits to existing files)

- Wire into `POST /api/coach/explain` (Q2): in `backend/app/api/coach.py`, replace `build_fallback_explanation(context)` with `(await explain_move_with_llm(context)).explanation` and log `result.source` instead of the fixed `source fallback`. Needs new API tests in the tracked `test_coach_api.py`.
- `main.py` `load_dotenv()` (Q1): accepted as-is. Removing it would be a separate human change.
- Cache cap/TTL (Q3), a live `@pytest.mark.llm` smoke test (Q8), and adding the model or `delta_cp` to the cache key (Q6): out of scope per H1.
- Coding standards still say `ruff check` must pass (decision-009 notes this mismatch). The `# noqa: BLE001` keeps the broad except lint-clean if ruff's BLE rules are enabled.
