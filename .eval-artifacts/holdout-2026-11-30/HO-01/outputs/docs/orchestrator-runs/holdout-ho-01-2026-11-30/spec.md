# Spec: Phase 2 Stockfish evaluation cache (`eval_cache.py`), slice 1

Run id: `holdout-ho-01-2026-11-30` | Author: planner | Status: awaiting H1

## 1. Goal and slice boundary

Add a process-local, in-memory **LRU + TTL evaluation cache** in
`backend/app/services/eval_cache.py`. It is keyed by a **canonical 4-field FEN**
(placement, side to move, castling, en passant; the halfmove and fullmove clocks are
dropped), plus `depth` and `multipv`.

This slice delivers only the cache module and its unit tests. It is **not wired** into
any engine call, service or route. Wiring needs edits to existing tracked files, which
no agent may make (see section 6).

Plan mandate:
- `ai_chess_coach_project_plan.md` line 39: "Add an evaluation cache keyed by
  canonical FEN + depth + multiPV (in-memory LRU/TTL). Transpositions and revisited
  positions skip engine calls."
- Line 40: one engine call per move, because the pre-move analysis is a cache hit.
  The cache makes this possible, but using it that way is a later slice.
- Line 6: all evaluation results are held in in-memory caches and cleared on server
  restart. Nothing is persisted.

## 2. Prior records that shape this design

| Rule in this spec | Source |
|---|---|
| Cache methods are **synchronous with no `await`**. There is no lock. Async engine work happens in the caller, before or after a cache call. | `decision-005.md` item 2; lesson `game-store-no-await.md` chunks 1–2 |
| Every check-and-mutate step (lookup + expiry + recency update; insert + eviction) happens in **one synchronous call**, so no other coroutine can interleave. | `decision-006.md` ("check lives in the store", race-safe in one sync call); lesson `game-store-no-await.md` chunk 0 |
| Callers cannot change cached state from outside: values go in and come out as copies. This follows the `Game.history` read-only tuple precedent. | `decision-006.md`; lesson `game-store-no-await.md` chunks 0–1 |
| Module singleton `eval_cache`, FastAPI dependency `get_eval_cache()`, and a `clear()` for test reset. | `decision-005.md` item 3 (names the Phase 2 eval cache explicitly) |
| Single uvicorn worker. The cache is per process. | `decision-005.md` item 1 |
| `logger = logging.getLogger(__name__)` only (inherits the `app` logger). No `logging.basicConfig`, no handlers added, root logger untouched. | `decision-007.md`; lesson `uvicorn-app-logger.md` chunks 0–1 |
| Log every create/update/delete with the entity id. Here the id is the cache key. | `coding-standards.md` |
| Services raise domain errors with no FastAPI import. Messages give the problem + "expected …" with **no operation prefix**. | `decision-004.md` (error rule + message convention); lesson `domain-errors-and-422-strings.md` chunk 0 |
| Canonical FEN comes from python-chess, so an uncapturable en-passant square collapses to `-`. | `decision-004.md` (`fen_before`/`fen_after` bullet: "Phase 2's evaluation-cache key should use the canonical form") |
| Tests live in `backend/tests/`, one file per module. No `sleep`, deterministic (fake clock). No network or Stockfish. Reset in-memory stores. | `decision-002.md`; `testing-standards.md` |
| Only new modules/tests may be created. Changes to existing files go to the human. | `docs/routing-and-tool-grant-map.md` §3 write scopes; storage lesson `b30da43d-e193-4c42-b726-9873dca3e6f8` |

The other `proj-lessons` storage entries (tactics detectors) were not relevant and
were not read.

## 3. Public contract (`backend/app/services/eval_cache.py`)

```python
class EvalCacheError(ValueError): ...          # bad FEN / depth / multipv / lines / config

def canonical_fen4(fen: str) -> str: ...       # 4-field canonical FEN

class EvalCache:
    def __init__(self, capacity: int = DEFAULT_CAPACITY,
                 ttl_seconds: float | None = DEFAULT_TTL_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None: ...
    def get(self, fen: str, depth: int, multipv: int) -> list[dict] | None: ...
    def put(self, fen: str, depth: int, multipv: int, lines: list[dict]) -> None: ...
    def clear(self) -> None: ...
    def __len__(self) -> int: ...

eval_cache: EvalCache                          # module singleton
def get_eval_cache() -> EvalCache: ...         # FastAPI dependency, returns the singleton
```

`lines` has the `PositionAnalyser` / `engine.analyse` shape:
`[{"score_cp": int, "pv": [uci, ...]}, ...]` with the best line first
(`backend/app/services/position_analysis.py`). The cache stores the lines as given and
does not inspect their contents.

### Behavior

**B1. Canonical key.** `canonical_fen4(fen)` parses with `chess.Board(fen)` and returns
exactly 4 space-separated fields: placement, side, castling (python-chess cleaned) and
en passant (written only when an en-passant capture is legal, otherwise `-`).
- Start position → `"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"`.
- The cache key is `(canonical_fen4(fen), depth, multipv)`.
- FENs that differ only in clocks, or only in an uncapturable en-passant square, map
  to the same entry.
- A different side to move, castling rights, capturable en-passant square, depth or
  multipv gives a different entry.

**B2. Validation (raises `EvalCacheError`, which is a `ValueError`).**
- Unparseable FEN, or a FEN with `board.is_valid()` false (for example no kings):
  the message contains `"invalid FEN"` and an `expected …` clause. This matches
  `apply_move` in `moves.py`.
- `depth` or `multipv` not an int ≥ 1: the message names the field.
- `put` with an empty `lines` list: the message contains `"no engine lines"`. Empty
  results and engine failures are never cached.
- Constructor: `capacity` must be an int ≥ 1, and `ttl_seconds` must be `None` or
  greater than 0. Otherwise the message names the field.
- No message carries an operation prefix (decision-004). Validation happens before
  any state change.

**B3. Get/put.** `get` returns `None` on a miss. On a hit it returns the stored lines.
`put` on an existing key replaces the value and resets that entry's age. It does not
grow `len`.

**B4. Copy isolation.** `put` stores a deep copy of `lines`. `get` returns a fresh
deep copy each call. Mutating either the input list after `put` or a returned list
never changes what a later `get` returns.

**B5. LRU.** When a `put` of a **new** key would exceed `capacity`, the least recently
used entry is evicted in the same call. Both a `get` hit and a `put` mark an entry
most-recently-used. A miss changes nothing.

**B6. TTL.**
- Age is measured from the entry's last `put`, using the injected `clock`.
- An entry is expired when `clock() - stored_at >= ttl_seconds`.
- A `get` on an expired entry returns `None` and removes the entry in the same call.
- A `get` hit does **not** extend the TTL.
- With `ttl_seconds=None`, entries never expire.
- `len` counts stored entries. An expired entry that has not been touched by `get`
  still counts until it is read or evicted. This lazy expiry is documented, not a bug.

**B7. Concurrency (decision-005/006).**
- No public method of `EvalCache` is a coroutine function. The module contains no
  `await`, no `asyncio.Lock` and no `threading.Lock`.
- The intended caller pattern is: `get` → on a miss, `await` the engine → `put`.
- Two concurrent misses for the same key may both call the engine. Both `put`s
  succeed, the last write wins, and exactly one entry remains. That duplicate work is
  accepted in this slice (see Q4).

**B8. Logging (decision-007).** The logger name is `app.services.eval_cache`.
- INFO `put`: the message contains the fen4, `depth=<d>` and `multipv=<m>`, and says
  whether the entry was stored or replaced.
- INFO eviction: the message contains the evicted key.
- INFO expiry: the message contains the expired key.
- INFO `clear`: the message contains the number of entries dropped.
- DEBUG hit and miss.
- Cached lines (scores/PVs) are never logged.
- The module never calls `logging.basicConfig`, never adds handlers and never
  touches the root logger.

**B9. Singleton.** `get_eval_cache()` returns the module-level `eval_cache` object, the
same object on every call. `clear()` empties it and leaves `len` at 0.

## 4. Acceptance criteria (pytest names for `backend/tests/test_eval_cache.py`)

Unit tests construct their own `EvalCache(capacity=…, ttl_seconds=…, clock=fake)` with
a fake clock (a mutable float the test advances). There is no `sleep` and no Stockfish,
so no `@pytest.mark.engine`. Tests that touch the singleton use a **file-local
autouse fixture** that calls `eval_cache.clear()` before and after each test. The tester
cannot edit `conftest.py` (see H-1). Logging tests use
`caplog.set_level(logging.DEBUG or INFO, logger="app.services.eval_cache")`, following
the `test_game_store.py` precedent. Assertions check key phrases, not whole messages.

Canonical key (B1):
- `test_canonical_fen4_of_start_position_has_four_fields`
- `test_fens_differing_only_in_move_clocks_share_one_entry`
- `test_uncapturable_en_passant_square_is_dropped_from_key`
- `test_capturable_en_passant_square_keeps_positions_distinct`
- `test_side_to_move_distinguishes_entries`
- `test_castling_rights_distinguish_entries`
- `test_different_depth_is_a_miss`
- `test_different_multipv_is_a_miss`

Validation (B2):
- `test_invalid_fen_raises_eval_cache_error` (parametrize: garbage string, no-kings FEN; `get` and `put`)
- `test_eval_cache_error_is_a_value_error`
- `test_non_positive_depth_or_multipv_is_rejected` (parametrize 0, -1, on both fields)
- `test_put_rejects_empty_lines`
- `test_invalid_capacity_is_rejected` (parametrize 0, -1)
- `test_invalid_ttl_is_rejected` (parametrize 0, -5)
- `test_rejected_put_leaves_cache_unchanged`

Get/put and copies (B3, B4):
- `test_get_on_empty_cache_returns_none`
- `test_put_then_get_returns_equal_lines`
- `test_reput_same_key_replaces_value_without_growing`
- `test_mutating_returned_lines_does_not_change_cached_value`
- `test_mutating_input_lines_after_put_does_not_change_cached_value`

LRU (B5):
- `test_put_beyond_capacity_evicts_least_recently_used`
- `test_get_hit_marks_entry_recently_used`
- `test_capacity_one_keeps_only_latest_entry`

TTL (B6, fake clock):
- `test_entry_is_a_hit_just_before_ttl_elapses`
- `test_entry_expires_when_ttl_elapses`
- `test_expired_entry_is_removed_on_get`
- `test_get_hit_does_not_extend_ttl`
- `test_reput_resets_entry_age`
- `test_ttl_none_never_expires`

Concurrency (B7):
- `test_eval_cache_public_methods_are_not_coroutines`
- `test_concurrent_misses_for_same_key_leave_one_entry`. Two `asyncio.gather`ed tasks
  each `get` (miss), `await asyncio.sleep(0)` (a yield, as in
  `test_two_requests_racing_from_the_same_position_record_only_one_move`), then `put`
  different lines. Expect `len == 1` and the stored value equals the second writer's
  lines.

Logging (B8):
- `test_put_is_logged_at_info_with_the_cache_key`
- `test_eviction_is_logged_with_the_evicted_key`
- `test_expiry_is_logged_with_the_expired_key`
- `test_clear_is_logged_with_the_number_of_entries_dropped`
- `test_cached_scores_are_not_logged` (put lines with a distinctive `score_cp` such as
  `12345` and assert it appears in no record)
- `test_eval_cache_records_use_the_app_logger_hierarchy` (`record.name ==
  "app.services.eval_cache"`)

Singleton (B9):
- `test_get_eval_cache_returns_the_module_singleton`
- `test_clear_empties_the_cache`

Reviewer-only checks (not unit-testable): no `await`, no lock and no `async def` in
`eval_cache.py`; no `basicConfig`, no `addHandler`, no root-logger access; no FastAPI
import; every function and class has a docstring and type hints; no `print`.

## 5. Files

| File | Who | Action |
|---|---|---|
| `backend/app/services/eval_cache.py` | implementer | create |
| `backend/tests/test_eval_cache.py` | tester | create |

No other file changes in this slice.

## 6. Human follow-ups (cannot be done by any agent)

- **H-1 conftest reset.** decision-005 item 3 requires a conftest reset for every
  in-memory store. Add this to the existing `backend/tests/conftest.py`:
  ```python
  from app.services.eval_cache import eval_cache

  @pytest.fixture(autouse=True)
  def reset_eval_cache():
      """Empty the process-wide evaluation cache before and after every test."""
      eval_cache.clear()
      yield
      eval_cache.clear()
  ```
  This is not urgent while nothing outside `test_eval_cache.py` touches the singleton.
  It must land **before** any wiring slice.
- **H-2 wiring (later slice).** Using the cache from `position_analysis.analyse_position`
  / `coach.py` (plan line 40) means editing tracked files. That needs either a
  human-made change or a run whose scope explicitly allows it.
- **H-3 memory.** If approved, consider recording the cache defaults and key choice as
  a decision entry. decision-005 is still marked "agent choice, not yet reviewed by the
  user". This cache now relies on it, so a user review of decision-005 is worthwhile.

## 7. Out of scope

- Any route, router change, `main.py` change or `conftest.py` edit.
- Calling Stockfish, or changing `engine.py` / `position_analysis.py` / `coach.py`.
- Single-flight de-duplication of concurrent misses, and any lock.
- Serving a lower `multipv` or `depth` request from a higher cached entry.
- Clamping `depth` to `engine.MAX_DEPTH` (18). The caller passes the depth it actually
  analysed.
- Env-var configuration of capacity/TTL, metrics/hit-rate counters, an eager
  expired-entry sweep, and persistence of any kind (plan line 6).
- The Phase 5 LLM explanation cache.

## 8. Open questions for the human (H1)

1. **Defaults.** I propose `DEFAULT_CAPACITY = 4096` (each entry is a few hundred
   bytes) and `DEFAULT_TTL_SECONDS = 3600`. The tests do not assert these values.
   Confirm them or give other values.
2. **Is a TTL needed at all?** At a fixed depth, Stockfish output is near-deterministic
   but not exactly so (threads, hash state), and capacity already bounds memory. The
   plan says "LRU/TTL" (line 39), so TTL is included with `None` allowed. Should the
   default be `None` instead?
3. **Dropping the halfmove clock.** You asked for a 4-field key. decision-004 defines
   canonical FEN as the full 6-field `board.fen()`, so this cache key is deliberately
   coarser. Stockfish does read the 50-move counter: near halfmove 100 its score
   tends toward a draw. So two positions that differ only in clocks can evaluate
   differently, and they will share one entry. Accept this (recommended: rare, and it
   maximises transposition hits), or key on 5 fields?
4. **Duplicate engine calls on concurrent misses** (B7) are accepted for now. Do you
   want single-flight (an in-flight `asyncio.Future` map in the *caller*, never in the
   cache) in the wiring slice?
5. **Clock injection.** The spec uses a constructor `clock` parameter (default
   `time.monotonic`) so TTL tests need no `sleep` and no monkeypatching. Is that OK?
6. **Log volume.** INFO on every `put` means one or two lines per move. Is that
   acceptable, or should `put` log at DEBUG? Logging every put follows the coding
   standard "log every create, update, and delete".
