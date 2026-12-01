# Review: fork-detection-2026-11-23, round 1

Reviewer stage. Date: 2026-11-23. Round 1 of 3 (decision-008).
Inputs read: `spec.md` (revision 1, approved at H1 with Q1-Q4 defaults, Q5 out of scope),
`backend/app/services/forks.py` (new, the only production change), `backend/tests/test_forks.py`,
`backend/tests/test_forks_spec_positions.py`, `red-proof.md`, `green-report-round-1.md`,
`implementer-log.md`, `log.md`, precedent `backend/app/services/tactics.py` and
`docs/orchestrator-runs/pin-detection-2026-11-17/review.md`, `.memory/knowledge/coding-standards.md`,
`.memory/knowledge/testing-standards.md`, decision-002, decision-004, decision-009.
Startup checks: `.memory/SCOPE.md` names ChessMind (matches). Decisions 002, 004 and 009 are within their
review dates (all 2027).

## Verdict: **pass**

`forks.py` matches the spec on every point checked: interface, field order, fork and target ordering, forker
and target sets, purely geometric semantics, error class, messages and chaining, purity, logging, the
section 5.10 reviewer-only checks, and scope. `test_forks.py` covers every acceptance criterion in sections
5.1-5.9 as written: 15 functions and 32 cases, explicit expected values, and real assertions. By my analysis
below, each plausible wrong implementation I considered would turn at least one case red. The green run
reports 284 passed, exit 0, and both test files match their red-proof hashes.

No finding is blocking for the implementer loop. The one **major** finding (F1, the extra test file) is not
an implementer defect, and the implementer has no way to fix it: the file is a frozen tester artifact, and
the implementer can only create files. A reject would use up a round from the shared budget (decision-008)
and change nothing. **F1 is still merge-relevant, and the human must decide on it at H2.** That decision is
not delegated to this verdict.

Not raised:
- lint or line length, including the long docstring line at `forks.py:28` (decision-009);
- file-mode `EXE002` (`windows-mounts-ruff-exe002.md` #0, cited by the planner as not relevant);
- the coding-standards rule that error messages "name the operation" (decision-004 assigns the prefix to
  routers; see F7).

## Findings

| # | Severity | Blocking? | Location | Spec statement / standard | Finding and suggested direction |
|---|---|---|---|---|---|
| F1 | major | **non-blocking for the implementer loop; requires human disposition at H2 before merge** | `backend/tests/test_forks_spec_positions.py:1` (whole file); reference oracle at `:19-42` | Spec section 6: "Create: `backend/app/services/forks.py`, `backend/tests/test_forks.py`". Spec 5.10: "No files other than the two in section 6 are created or changed". Spec section 5: "Do this in a scratch check, **not as a frozen assertion**". `testing-standards.md` Layout: "One test file per module." | A second test file for the forks module was added under `backend/tests/`. It was then hash-frozen in red-proof.md and made a G2 condition. That makes it exactly the "frozen assertion" section 5 said the FEN confirmation must not become. It also adds a permanent second file for one module, and its 29 cases test python-chess and the spec's data, not ChessMind code. `_geometric_forks` (`:19-42`) is a complete reference implementation of the fork rule, and `forks.py:49-83` follows it almost line for line. That breaks no contract, because `test_forks.py`'s expected values are hand-written from the spec and not derived from this oracle. Still, the suite now holds a second copy of the algorithm that has to be maintained alongside the real one. Mitigations: the orchestrator's handoff authorised the file, G1 recorded it as a deviation, it does not import `app.services.forks`, and it is green. The tester and the implementer cannot delete files. Direction (human, at H2): either (a) remove the file from `backend/tests/` and keep its content as a record in the run directory, which the red-proof copy already does, or (b) amend spec section 6 and 5.10 to admit it retroactively. For later runs, put FEN pre-checks somewhere pytest does not collect them. |
| F2 | minor | non-blocking | `backend/tests/test_forks.py:20-64`, `:85-96` | Spec section 3 item 8: "A piece may appear in more than one fork ... Nothing is de-duplicated across forks." | No case puts one piece in two forks, either as a target of two forkers or as a forker that is also a target. In both multi-fork positions (5.3), the forks share no piece. An implementation that skips forkers already reported as targets, or that drops targets already claimed by an earlier fork, would stay green. The code is correct: each square is evaluated on its own (`forks.py:78-81`, `_fork_from` at `:57-71`), with no shared state between forks. Section 5 does not require such a test, so the test file is not out of spec; the gap is in the spec. Direction: in a later spec revision, add a case with a shared target (for example, two white knights both forking the same black rook). |
| F3 | info | non-blocking | `backend/tests/test_forks.py:227-236`, `:246-252`, `:262-267` | Spec section 4: "the existing `TacticsError` ... No new class is defined." | `pytest.raises(TacticsError)` also accepts any subclass, so a new `ForkError(TacticsError)` (Q1 option B, rejected at H1) would pass. The code is correct: it imports `TacticsError` at `forks.py:8` and raises it directly at `:38` and `:42`, and `forks.py` defines no exception class. Direction: optionally add `type(exc_info.value) is TacticsError` in a later revision. |
| F4 | info | non-blocking | `red-proof.md` section 3.1 | `tdd-orchestration-pitfalls.md` #1: "a red run that only fails to import code does not prove the test logic itself works." | Red failed at collection with `ModuleNotFoundError`, as spec section 7 predicted, so no single assertion was shown to fail. The tester and green report both say so. To make up for this, I checked by hand that each plausible wrong implementation fails at least one case (see "Test strength" below). This is not a test defect. |
| F5 | info | non-blocking | working tree (`git status --short`, reviewer run) | Spec 5.10: "Diff attribution is against the 39-file baseline in `log.md`." | Attribution (details below). Untracked files created by this run: `forks.py` (implementer), the two test files (tester), the run directory (pipeline), and `.memory/storage-audit.log`, which most likely comes from the storage MCP server's audit append on the implementer's `write_entry`. It appeared between Stage 3 and Stage 6, and no role writes it directly. Changes not made by this run: `.memory/storage.db`, plus `.claude/agents/backend-tester.md`, `mcp/roles.allowlist.json` and `mcp/tools_server.py`. These were already present when Stage 3 started (red-proof 1.1) and match the human's `file_sha256` grant. No production file outside `forks.py` appears as new. Limitation: files already in the baseline with ` M` (e.g. `tactics.py`, `coach.py`, `docs/iteration-log-test-author.md`) would not show further edits in `git status --short`. For `tactics.py`, the line layout still matches the pin review's citations (`TacticsError` :15, `Pin` :19-27, `_parse_board` :36-49, sort :96, debug :97), which supports "not modified". The tester says it appended to `docs/iteration-log-test-author.md`, a pipeline log, as in pin F5. Direction: the human decides at H2 whether `.memory/storage.db` and `.memory/storage-audit.log` should be gitignored. |
| F6 | info | non-blocking | `implementer-log.md` section 7; `log.md` Stage 5 | Human run requirement 2: "check `list_entries` first" before the one lesson write. | The orchestrator found no `list_entries` call in the implementer's tool summary. The reviewer has no storage access and cannot settle this, so it stays **unverified** and goes to H2. It does not affect the code verdict. |
| F7 | info | non-blocking | `.memory/knowledge/coding-standards.md` ("Error messages name the operation", "`ruff check` ... pass") | decision-004 message convention; decision-009 | These are known tensions between the standards and two user-confirmed decisions. The spec follows the decisions: messages carry no prefix and lint is not a gate. The human-maintained standards still need updating (decision-009 "Known gaps"). No action in this run. |

## Prior lessons and standards consulted (human-required step)

All `mcp__retrieval__retrieve` calls used `project_id: "proj-lessons"` and
`classification_ceiling: "internal"`. Every hit returned `retrieval_method: "keyword"` and
`similarity_score: null`. No call was refused.

| Query | Hits (`source_document` #`chunk_index`, classification) | How it affected this review |
|---|---|---|
| RQ1 `fork detection tactics service attacks SquareSet ordering square index` (top_k 5) | `tdd-orchestration-pitfalls.md` #0 (internal); `domain-errors-and-422-strings.md` #1 (internal) | #0 ("individual test assertions were never actually proven to fail"; "wiring ... blocked") led me to (a) do my own test-strength check instead of relying on the green run (F4), and (b) confirm there is no wiring: `codebase_search "forks"` in `backend/` finds `forks` only in `forks.py` and the two test files, not in `coach.py`, `position_analysis.py`, `main.py` or any router. There was no lesson on attack-set ordering. The implementer's runtime lesson `7c1f4720-...` lives in storage, not in the retrieval corpus, so I could not read it. |
| RQ2 `domain error invalid FEN message prefix exception chaining service` (top_k 5) | `domain-errors-and-422-strings.md` #1, #0 (internal); `uvicorn-app-logger.md` #1 (internal); `windows-mounts-ruff-exe002.md` #0 (public); `mcp-per-role-isolation.md` #1 (internal) | #1 ("Have service modules raise plain domain errors ... that only state what went wrong and what was expected. Let API routes ... add the `\"<operation> failed: \"` prefix") is the check behind section 4. `forks.py:38-45` has no prefix and does not import FastAPI, and `test_forks.py:236` asserts the absence of `"find forks failed"`. The `exc.args[0]` caveat does not apply, because `TacticsError` is a `ValueError`. #0 ("inconsistent when both services and routes added their own prefixes") supports F7: the standards' "name the operation" rule is deliberately not applied. `windows-mounts-ruff-exe002.md` #0 means file-mode lint is not raised. `mcp-per-role-isolation.md` #1 is not relevant to the code. I followed it by not passing a `role` argument. |
| RQ3 `TDD red run import error test strength reviewer extra test file scope` (top_k 5) | `tdd-orchestration-pitfalls.md` #0, #1, #2 (internal); `domain-errors-and-422-strings.md` #0, #1 (internal) | #1 is the basis for F4. #2 ("Store `sha256` file hashes in `red-proof.md`"): I checked that both test files have red-proof hashes equal to their round-1 hashes in green-report-round-1.md section 1.2 (`6acead27...`, `4274e47b...`). That also shows `test_forks_spec_positions.py` was frozen, which is part of F1. #2's "include a clear coordinator or human step in the plan up front" for wiring is satisfied, because Q5 was deferred and recorded as a follow-up. |
| RQ4 `logging getLogger basicConfig new backend module` (top_k 3) | `uvicorn-app-logger.md` #1, #0 (internal); `tdd-orchestration-pitfalls.md` #0 (internal) | #1 ("In new backend files, just use `logging.getLogger(__name__)` and avoid `logging.basicConfig()`") checked against `forks.py:10`: the logger is defined there and the file has no `basicConfig` and no `print`. #0 explains why there is no logging test: a DEBUG-only line is allowed by spec section 3 item 10, and pytest's logging setup makes `basicConfig` assertions unreliable anyway. |

Knowledge standards read in full:
- **`.memory/knowledge/coding-standards.md`**. I checked "Every function and class has a docstring", "Type
  hints on every function signature", "Constants are `UPPER_SNAKE_CASE`; private helpers start with `_`",
  "Use `logger = logging.getLogger(__name__)`, never `print`", and "No single letters". All hold in
  `forks.py`. "Log every create, update, and delete" does not apply, because `find_forks` creates nothing
  (spec section 3 item 10). "No hardcoded paths" holds. "Name the operation" and the ruff rule are
  overridden by decision-004 and decision-009 (F7).
- **`.memory/knowledge/testing-standards.md`**:
  - "One test file per module" is broken by `test_forks_spec_positions.py` (F1).
  - The rest holds for `test_forks.py`: "Test names state the behavior"; "Test the public interface, not
    private helpers" (it imports only `Fork`, `find_forks` and `TacticsError`, plus `chess` for the two
    spec-required preconditions); "Use explicit expected values; never copy them from the implementation"
    (the literals come from spec 5.1-5.7, not from code); "Repeat cases with `@pytest.mark.parametrize`";
    "Assert ... the key phrase of an error, not the whole string"; "one happy-path test and one failure
    test".
  - No network, no sleep, no env vars, no marks are needed, and the file is in `backend/tests/`
    (decision-002).

## Criteria verified and how

### Code vs. spec (`backend/app/services/forks.py`)

- **Interface (section 3):** `logger = logging.getLogger(__name__)` is at :10. `@dataclass(frozen=True) class
  Fork` is at :16-24, with the spec docstring word for word and fields in exactly the order
  `forker_square, forker_color, forker_piece, target_squares: tuple[str, ...], target_pieces: tuple[str,
  ...]`. `find_forks(fen: str) -> list[Fork]` is at :74, with the spec docstring word for word.
- **Item 1, square format:** `chess.square_name` is used at :66 and :69.
- **Item 2, fresh list:** a local `forks: list[Fork] = []` is created on every call (:77) and returned (:83).
  If there are no forks, the result is `[]`, never `None`. There is no module-level list.
- **Item 3, fork ordering:** a single scan over `chess.SQUARES` (index 0-63, :78) appends in forker-index
  order. It covers both colors in that one pass, and nothing sorts by color, name or target. Each square
  holds at most one piece, so the key is unique.
- **Item 4, target ordering:** `targets` is a `chess.SquareSet`, and iterating it yields squares in
  ascending index. `target_squares` and `target_pieces` are built from the same iteration (:69-70), so
  `target_pieces[i]` belongs to `target_squares[i]`.
- **Item 5, forkers:** `_FORKER_TYPES = frozenset((PAWN, KNIGHT, ROOK, QUEEN))` (:12) is checked at :60.
  Bishops and kings are excluded.
- **Item 6, targets:**
  - `_target_squares_of(board, not piece.color)` (:49-54) collects the enemy's
    `(KNIGHT, BISHOP, ROOK, QUEEN, KING)` (:13). Pawns are excluded, and so is the forker's own color.
  - This set is intersected with `board.attacks(square)` (:62). That method gives pawn capture squares by
    color (no pushes), knight jumps, and slider rays that stop at the first occupied square (no x-ray).
  - The forker must have at least two targets (`< 2` returns `None`, :63-64). All targets are reported, not
    just two.
- **Item 7, purely geometric:** `board.turn`, `is_pinned`, `is_attacked_by`, legal-move generation and any
  value table are never used. `board.attacks` ignores pins and side to move.
- **Item 8, no de-duplication:** each square is evaluated on its own, with no shared "seen" set (see F2 for
  the missing test).
- **Item 9, purity:** the only imports are `logging`, `dataclasses`, `chess` and `TacticsError` (:3-8).
  There is no I/O, engine, LLM or network. The two module constants are a frozenset and a tuple
  (immutable), and the board is local to the call.
- **Item 10, logging:** there is one `logger.debug` line with the fork count and canonical `board.fen()`
  (:82). There is no INFO log, `print` or `basicConfig`.
- **`forker_color`, `forker_piece`, `target_pieces` strings:** these come from `chess.COLOR_NAMES` and
  `chess.PIECE_NAMES` (:67-68, :70), so the values can only be the spec's value sets.
- **Error behavior (section 4):**
  - `_parse_board` (:33-46) catches only the `ValueError` from `chess.Board(fen)`.
  - (a) It raises `TacticsError(f"invalid FEN {fen!r} ({exc}); expected a valid FEN string") from exc`
    (:38-40), so `__cause__` is the original python-chess `ValueError`.
  - (b) On `not board.is_valid()` it raises `invalid FEN {fen!r} (illegal position: {flags}); expected a
    reachable chess position` outside any `except` block (:41-45), so `__cause__ is None`.
  - Both messages match `tactics.py:40-48` character for character and carry no operation prefix
    (decision-004).
  - No bare `ValueError` or HTTP error can escape. `piece_type_at(target)` at :70 cannot return `None`,
    because every target square is occupied by construction.
- **5.10 reviewer-only checks:**
  - There is no `fastapi` or `app.api` import. From `app.services.tactics` it imports only `TacticsError`
    (:8) and no `_` name. `_status_names` and `_parse_board` are local copies (:27-46), as the
    implementation note requires.
  - Docstrings are present on the module (:1), `Fork` (:18), `find_forks` (:75) and all four private
    helpers (:28, :34, :50, :58).
  - Every def has full type hints, private names use `_` / `_UPPER_SNAKE_CASE`, and the constants are
    immutable.
  - File set: see F1 (one extra test file) and F5 (attribution).
- **No scope creep (section 8):** there is no router, schema, endpoint, `main.py` or `coach.py` wiring
  (`codebase_search "forks"` and `"find_forks"`). The code has no bishop or king forkers, no pawn targets,
  no value or defense filter, no move-created-fork logic, no caching and no shared-parsing refactor. The
  planner's `_TARGET_TYPES` tuple and the spec 3 constant rule agree.

### Tests vs. spec (`backend/tests/test_forks.py`)

- **Mapping:** 5.1 (:20-64, 7 cases), 5.2 (:67-72), 5.3 (:75-96, 3 tests), 5.4 (:99-125, 3 tests, with the
  two spec-required test-side preconditions at :109 and :120-121), 5.5 (:128-161, 6 cases), 5.6
  (:164-182), 5.7 (:185-215), 5.8 (:218-236, 4 cases), 5.9 (:239-267, 2+2 cases). FENs and expected values
  were compared against the spec tables one by one and are identical. Total: 32 cases.
- **Whole-value assertions:** 5.1, 5.3 and 5.4 compare whole `Fork` lists with `==`, so every field, every
  target and the result length are asserted.
- **Test strength (plausible wrong implementations, each red on at least the named case):**
  - Targets sorted by name: `knight-forks-rook-and-queen`, `knight-three-targets`,
    `rook-fork-file-and-rank`, `queen-fork-rank-and-diagonal`, and 5.2.
  - Forks sorted by name, by color, white-then-black, or by first target: the 5.3 one-color test (b1 before
    a2, with c1 < d2) and the both-sides test (black d3 before white e5).
  - Only the side to move analysed, or legal-move based: the both-sides and side-to-move tests, and
    `test_pinned_forker_is_still_reported`.
  - Bishop or king as forker: `bishop-is-not-a-forker`, `king-is-not-a-forker`.
  - Pawns as targets: `pawns-are-not-targets`, `pawn-and-piece-is-one-target`.
  - Own pieces as targets: `own-pieces-are-not-targets`.
  - Wrong pawn direction: white is checked by `pawn-does-not-attack-backwards`; black by `black-pawn-fork`
    (with white's direction it would look at c6/e6, which are empty).
  - X-ray: `test_slider_attacks_stop_at_the_first_piece_on_each_line` (it would add g4).
  - Threshold of 1 target: the same test (the a7 rook would become a fork). Threshold of 3: every
    two-target case.
  - Only the first two targets reported: `knight-three-targets`.
  - Defense filter: `test_defended_targets_still_count`.
  - "Undefended or more valuable" filter (Q3 alternative): `rook-fork-file-and-rank`. Its d7 knight is
    defended by the g4 bishop and is worth less than the rook, so the filter would drop it.
  - Value filter: `queen-fork-rank-and-diagonal` (the rook is worth less than the queen).
  - Cached or shared list: `test_each_call_returns_a_new_list`, where `clear()` followed by `is not` and `==`.
  - Missing `from exc`: the 5.9 parse cases. Chaining an illegal position: the 5.9 illegal cases.
  - Prefixed message: the `startswith` check at :236.
  - Gaps: F2 (no de-duplication case) and F3 (exact class).
- **Closes the pin-review gaps** that the spec mapped: F1 (5.3 one-color), F2 (5.9), F3 (5.4 slider and
  the 5.5 cases), F4 (5.7 freshness). Confirmed present and non-vacuous.
- **Integrity:** green-report-round-1.md section 1 shows both files identical to red-proof.md, with matching
  sha256 values. The run reports 284 passed, exit 0 (223 + 29 + 32).

### Second test file (`backend/tests/test_forks_spec_positions.py`)

See F1. It passes, does not import production code, and did what spec section 5 asked for (confirming the
[verify] FENs before freezing). The problem is where it lives and that it was frozen, not what it contains.
It is not blocking for the implementer loop, because the implementer neither caused it nor can fix it. It
**is** a deviation from spec sections 5, 6 and 5.10 and from the testing standards, and the human decides
on it at H2.

## Refused tool calls

None. Tools used: `mcp__coursetools_reviewer__file_read`, `mcp__coursetools_reviewer__codebase_search`,
`mcp__coursetools_reviewer__git_status`, `mcp__coursetools_reviewer__file_write` (this file only), and
`mcp__retrieval__retrieve` (4 calls, `proj-lessons`, ceiling `internal`).
