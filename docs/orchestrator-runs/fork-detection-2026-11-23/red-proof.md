# Red proof: fork-detection-2026-11-23 (Stage 3)

Author role: tester (backend-tester). Date: 2026-11-23.
Spec: `docs/orchestrator-runs/fork-detection-2026-11-23/spec.md`, revision 1, approved at H1
(Q1-Q4 defaults, Q5 out of scope).

Gate G1 instruction from the human applies: this file quotes the verbatim failure output and
the full content of every new test file, which overrides the "short summary" line in spec
section 7. It also records the `file_sha256` output for every new test file, as required.

Quoting convention: every `test_runner` output below is reproduced as returned, with only the
terminal colour escape sequences (ANSI SGR codes such as `ESC[32m`) removed. No other text was
changed, cut or reordered unless a block says so explicitly.

## 1. Baseline (captured before any test was written)

### 1.1 `git_status` at stage start (exit 0)

```
 M .claude/agents/backend-tester.md
 M .memory/project/MEMORY_INDEX.md
 M .memory/project/decisions/decision-011.md
 M .memory/reference/domain-errors-and-422-strings.md
 M .memory/reference/game-store-no-await.md
 M .memory/reference/guardrail-bypass-gaps.md
 M .memory/reference/mcp-per-role-isolation.md
 M .memory/reference/tdd-orchestration-pitfalls.md
 M .memory/reference/uvicorn-app-logger.md
 M .memory/reference/windows-mounts-ruff-exe002.md
 M backend/app/api/coach.py
 M backend/app/main.py
 M backend/app/services/coach.py
 M backend/app/services/position_analysis.py
 M backend/app/services/tactics.py
 M backend/tests/test_coach.py
 M backend/tests/test_coach_api.py
 M backend/tests/test_position_analysis.py
 M backend/tests/test_tactics.py
 M docs/iteration-log-orchestration.md
 M docs/iteration-log-test-author.md
 M docs/orchestrator-runs/coach-explain-2026-11-17/green-report-round-1.md
 M docs/orchestrator-runs/coach-explain-2026-11-17/implementer-log.md
 M docs/orchestrator-runs/coach-explain-2026-11-17/log.md
 M docs/orchestrator-runs/coach-explain-2026-11-17/red-proof.md
 M docs/orchestrator-runs/coach-explain-2026-11-17/review.md
 M docs/orchestrator-runs/coach-explain-2026-11-17/spec.md
 M docs/orchestrator-runs/pin-detection-2026-11-17/green-report-round-1.md
 M docs/orchestrator-runs/pin-detection-2026-11-17/implementer-log.md
 M docs/orchestrator-runs/pin-detection-2026-11-17/log.md
 M docs/orchestrator-runs/pin-detection-2026-11-17/red-proof.md
 M docs/orchestrator-runs/pin-detection-2026-11-17/review.md
 M docs/orchestrator-runs/pin-detection-2026-11-17/spec.md
 M docs/retrieval-ground-truth.md
 M docs/retrieval-quality-report.md
 M docs/storage-retrieval-access.md
 M mcp/retrieval/SCEMA.md
 M mcp/retrieval/server.py
 M mcp/roles.allowlist.json
 M mcp/storage/SCEMA.md
 M mcp/storage/server.py
 M mcp/tools_server.py
?? .memory/storage.db
?? docs/orchestrator-runs/fork-detection-2026-11-23/
```

Difference from the orchestrator's 39-file baseline in `log.md` (reported, not changed): three
more tracked files were already modified when this stage started:
`.claude/agents/backend-tester.md`, `mcp/roles.allowlist.json` and `mcp/tools_server.py`. These
match the `file_sha256` grant described in `log.md` Stage 2. `.memory/storage.db` was also already
untracked. None of these was touched by the tester.

### 1.2 Baseline suite: `uv run pytest` (test_runner, path `backend`), exit 0

```
Project: backend (python)
== uv run pytest (exit 0) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 223 items

tests/test_api.py .......                                                [  3%]
tests/test_classify.py ..........                                        [  7%]
tests/test_classify_positions.py .............                           [ 13%]
tests/test_coach.py .................................................... [ 36%]
.........................                                                [ 47%]
tests/test_coach_api.py ................                                 [ 55%]
tests/test_engine.py ..                                                  [ 56%]
tests/test_engine_unit.py ....................                           [ 65%]
tests/test_game_store.py .............                                   [ 70%]
tests/test_games_api.py ....................                             [ 79%]
tests/test_moves.py ...........                                          [ 84%]
tests/test_position_analysis.py .......                                  [ 87%]
tests/test_tactics.py ...........................                        [100%]

=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 223 passed, 1 warning in 7.49s ========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpd8YfEO` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: PASS (uv run pytest exit code 0)
```

The baseline is green: 223 passed. The two `tests/test_engine.py` tests ran and passed (they were
not skipped), so `STOCKFISH_PATH` is set. I did not install or locate Stockfish. No new test needs
Stockfish or an LLM.

## 2. Position confirmation (before freezing the tests)

**Approach used: a separate scratch test file**, `backend/tests/test_forks_spec_positions.py`.
I did not put the confirmation checks inside `test_forks.py`, because spec section 5 says
"Do this in a scratch check, not as a frozen assertion". The only test-side preconditions inside
`test_forks.py` are the two the spec itself requires (5.4 `is_pinned` and `is_attacked_by`).

The scratch file uses test-side python-chess only and does not import `app.services.forks`. It
checks:

- every FEN in spec 5.1 to 5.6 (21 positions): `chess.Board(fen).is_valid()` is `True`, and for
  every pawn, knight, rook and queen of either color, `board.attacks(square)` intersected with the
  enemy's knights, bishops, rooks, queens and king gives exactly the spec's expected forks. That
  covers forker square, color, piece, target squares, target pieces, square-index ordering of the
  targets and of the forkers, and an empty result for every no-fork case;
- that the excluded-forker cases (5.5) really do have the bishop or king attacking both enemy
  pieces, and that the 5.4 slider case has the g4 bishop behind d4 and outside the rook's attacks;
- the two 5.4 preconditions used in `test_forks.py` (`is_pinned(WHITE, E4)`, and
  `is_attacked_by(BLACK, D5/F5)`);
- the 5.8/5.9 inputs: `"not a fen"` and `""` make `chess.Board` raise `ValueError`; the no-kings
  and opposite-side-in-check FENs parse but fail `is_valid()`.

This file stays in the tree, because the tester cannot delete files. It is a new test file under
`backend/tests/`, listed in section 5 with its full content and hash, and **it must pass in every
green run**. It does not depend on `app.services.forks`.

### 2.1 Confirmation run (final scratch content), `uv run pytest`, path `backend`, exit 0

Order of events, stated plainly so G1 can judge it:

1. I wrote the scratch file (first version: 27 cases) and ran the suite: `250 passed, 1 warning in
   5.76s`, exit 0. At that point `test_forks.py` did not exist.
2. I wrote `test_forks.py` and ran the suite. The red result was the same as section 3, with
   `collected 250 items / 1 error`. sha256 of `test_forks.py` at that point:
   `6acead2761b8f8ac5e04ebd5181968ea7bc4cbea78f441a93ebb0830da3e5c43`.
3. I noticed that the two 5.4 preconditions inside `test_forks.py` had not been executed. I
   added `test_spec_pinned_forker_precondition_holds` and
   `test_spec_defended_targets_precondition_holds` to the scratch file (now 29 cases). The
   collection error in `test_forks.py` interrupts the whole session, so I temporarily replaced
   `test_forks.py` with a one-line docstring placeholder (no tests) and ran the run quoted below.
4. I wrote the frozen `test_forks.py` content back. Its `file_sha256` is again
   `6acead2761b8f8ac5e04ebd5181968ea7bc4cbea78f441a93ebb0830da3e5c43`, byte-identical to step 2.
   Then I ran the red run in section 3.

No FEN failed confirmation, and no expected value was changed at any point.

```
Project: backend (python)
== uv run pytest (exit 0) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 252 items

tests/test_api.py .......                                                [  2%]
tests/test_classify.py ..........                                        [  6%]
tests/test_classify_positions.py .............                           [ 11%]
tests/test_coach.py .................................................... [ 32%]
.........................                                                [ 42%]
tests/test_coach_api.py ................                                 [ 48%]
tests/test_engine.py ..                                                  [ 49%]
tests/test_engine_unit.py ....................                           [ 57%]
tests/test_forks_spec_positions.py .............................         [ 69%]
tests/test_game_store.py .............                                   [ 74%]
tests/test_games_api.py ....................                             [ 82%]
tests/test_moves.py ...........                                          [ 86%]
tests/test_position_analysis.py .......                                  [ 89%]
tests/test_tactics.py ...........................                        [100%]

=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 252 passed, 1 warning in 5.79s ========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpd8YfEO` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: PASS (uv run pytest exit code 0)
```

All 29 scratch cases passed, and so did the 223 pre-existing tests. The cases include:

| Spec item | Scratch case id | Result |
|---|---|---|
| 5.1 `knight-three-targets` **[verify]** | `5.1-knight-three-targets-verify` | passed |
| 5.3 `test_forks_of_one_color_are_ordered_by_forker_square_index_not_name` **[verify]** | `5.3-one-color-ordering-verify` | passed |
| 5.3 `test_forks_for_both_sides_are_ordered_by_forker_square_not_by_color` **[verify]** | `5.3-both-sides-ordering-verify` | passed |
| all other 5.1-5.6 FENs (18) | `5.1-*`, `5.3-side-to-move-black`, `5.4-*`, `5.5-*`, `5.6-*` | passed |
| 5.4 preconditions | `test_spec_pinned_forker_precondition_holds`, `test_spec_defended_targets_precondition_holds` | passed |
| 5.8/5.9 inputs | `test_spec_unparseable_fen_raises_value_error_in_python_chess[garbage/empty]`, `test_spec_illegal_position_parses_but_is_not_valid[no-kings/opposite-side-in-check]` | passed |

## 3. Red run

- Command: `uv run pytest` through `test_runner` (path `backend`, install false), run from
  `/workspace/backend`.
- Exit code: **2**.

```
Project: backend (python)
== uv run pytest (exit 2) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 252 items / 1 error

==================================== ERRORS ====================================
_____________________ ERROR collecting tests/test_forks.py _____________________
ImportError while importing test module '/workspace/backend/tests/test_forks.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/local/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_forks.py:6: in <module>
    from app.services.forks import Fork, find_forks
E   ModuleNotFoundError: No module named 'app.services.forks'
=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
ERROR tests/test_forks.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
========================= 1 warning, 1 error in 1.01s ==========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpd8YfEO` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: FAIL (uv run pytest exit code 2)
```

### 3.1 What this red proves, and what it does not

- **It proves only that the production module is missing.** `test_forks.py` fails at
  collection time with `ModuleNotFoundError: No module named 'app.services.forks'`, raised
  from its line 6 import. Spec section 7 names this as the expected red reason. The tester role
  cannot write a stub (`tdd-orchestration-pitfalls.md` #1).
- **It does not prove that each of the 32 assertions fails on its own.** None of the 32
  `test_forks.py` cases was collected or run. Whether each assertion detects a wrong
  implementation is still unproven (pending) until the green run. It is supported only
  indirectly: section 2 shows that every expected value matches python-chess's attack
  geometry.
- The error is not a typo or a fixture error in the tests. The other import on line 7
  (`app.services.tactics.TacticsError`) exists and is used by the passing `test_tactics.py`.
- The collection error interrupts the whole session, so the other 252 collected tests (223
  pre-existing and 29 scratch) were collected but **not run** in this red run. Their status
  rests on the run in section 2.1 (252 passed, exit 0), taken just before with a placeholder
  in place of `test_forks.py`, and on the baseline in section 1.2.
- Coverage: not applicable to this stage. `test_runner` runs without `--cov`.

## 4. Spec mapping (15 test functions, 32 cases in `test_forks.py`)

| Spec | Test function | Cases |
|---|---|---|
| 5.1 | `test_fork_is_reported_with_forker_and_all_targets` | 7 |
| 5.2 | `test_target_squares_are_ordered_by_square_index_not_by_name` | 1 |
| 5.3 | `test_forks_of_one_color_are_ordered_by_forker_square_index_not_name` | 1 |
| 5.3 | `test_forks_for_both_sides_are_ordered_by_forker_square_not_by_color` | 1 |
| 5.3 | `test_result_does_not_depend_on_side_to_move` | 1 |
| 5.4 | `test_slider_attacks_stop_at_the_first_piece_on_each_line` | 1 |
| 5.4 | `test_pinned_forker_is_still_reported` | 1 |
| 5.4 | `test_defended_targets_still_count` | 1 |
| 5.5 | `test_position_without_qualifying_fork_returns_no_forks` | 6 |
| 5.6 | `test_position_without_forks_returns_empty_list` | 2 |
| 5.7 | `test_fork_is_frozen_dataclass_with_documented_fields` | 1 |
| 5.7 | `test_each_call_returns_a_new_list` | 1 |
| 5.8 | `test_invalid_fen_raises_tactics_error` | 4 |
| 5.9 | `test_unparseable_fen_error_chains_the_original_value_error` | 2 |
| 5.9 | `test_illegal_position_error_has_no_chained_cause` | 2 |

Total: 7 + 1 + 3 + 3 + 6 + 2 + 2 + 4 + 2 + 2 = 32. Only the public interface is imported
(`Fork`, `find_forks` from `app.services.forks`; `TacticsError` from `app.services.tactics`),
plus `chess` for the two spec-required 5.4 preconditions. In 5.7, the frozen-assignment value is
`"e5"`; the spec does not name one.

## 5. New test files (full content and sha256)

There are two new test files under `backend/tests/`. G2 must compare both against the copies
and hashes below. Any other new file under `backend/tests/` is not listed here.

### 5.1 `backend/tests/test_forks.py`

`file_sha256` output:

```
6acead2761b8f8ac5e04ebd5181968ea7bc4cbea78f441a93ebb0830da3e5c43  backend/tests/test_forks.py
```

Full content:

```python
import dataclasses

import chess
import pytest

from app.services.forks import Fork, find_forks
from app.services.tactics import TacticsError

KNIGHT_FORK_FEN = "k7/2r5/5q2/3N4/8/8/8/7K w - - 0 1"
KNIGHT_FORK_EXPECTED = [Fork("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))]
THREE_TARGET_FEN = "k7/2r1q3/5b2/3N4/8/8/8/7K w - - 0 1"
BOTH_SIDES_FEN_WHITE_TO_MOVE = "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 w - - 0 1"
BOTH_SIDES_FEN_BLACK_TO_MOVE = "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 b - - 0 1"
BOTH_SIDES_EXPECTED = [
    Fork("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")),
    Fork("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook")),
]


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            KNIGHT_FORK_FEN,
            KNIGHT_FORK_EXPECTED,
            id="knight-forks-rook-and-queen",
        ),
        pytest.param(
            "r3k3/2N5/8/8/8/8/8/7K b - - 0 1",
            [Fork("c7", "white", "knight", ("a8", "e8"), ("rook", "king"))],
            id="knight-royal-fork",
        ),
        pytest.param(
            THREE_TARGET_FEN,
            [Fork("d5", "white", "knight", ("f6", "c7", "e7"), ("bishop", "rook", "queen"))],
            id="knight-three-targets",
        ),
        pytest.param(
            "7k/8/8/3n1b2/4P3/8/8/K7 w - - 0 1",
            [Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))],
            id="white-pawn-fork",
        ),
        pytest.param(
            "k7/8/8/3p4/2R1N3/8/8/7K w - - 0 1",
            [Fork("d5", "black", "pawn", ("c4", "e4"), ("rook", "knight"))],
            id="black-pawn-fork",
        ),
        pytest.param(
            "7k/3n4/8/8/3R2b1/8/8/K7 w - - 0 1",
            [Fork("d4", "white", "rook", ("g4", "d7"), ("bishop", "knight"))],
            id="rook-fork-file-and-rank",
        ),
        pytest.param(
            "7k/8/8/R3q3/8/8/7K/8 w - - 0 1",
            [Fork("e5", "black", "queen", ("h2", "a5"), ("king", "rook"))],
            id="queen-fork-rank-and-diagonal",
        ),
    ],
)
def test_fork_is_reported_with_forker_and_all_targets(fen, expected):
    """A fork is reported with its forker square, color, piece and every target."""
    result = find_forks(fen)

    assert result == expected


def test_target_squares_are_ordered_by_square_index_not_by_name():
    """Targets are ordered by square index (f6 before c7 before e7), not by name."""
    result = find_forks(THREE_TARGET_FEN)

    assert result[0].target_squares == ("f6", "c7", "e7")
    assert result[0].target_pieces == ("bishop", "rook", "queen")


def test_forks_of_one_color_are_ordered_by_forker_square_index_not_name():
    """Two white forks are ordered by forker index (b1 before a2), not name or first target."""
    result = find_forks("7k/8/8/8/1b6/b7/N2n4/1Nn4K w - - 0 1")

    assert result == [
        Fork("b1", "white", "knight", ("d2", "a3"), ("knight", "bishop")),
        Fork("a2", "white", "knight", ("c1", "b4"), ("knight", "bishop")),
    ]


def test_forks_for_both_sides_are_ordered_by_forker_square_not_by_color():
    """Forks for both colors are reported, ordered by forker square (black d3 before white e5)."""
    result = find_forks(BOTH_SIDES_FEN_WHITE_TO_MOVE)

    assert result == BOTH_SIDES_EXPECTED


def test_result_does_not_depend_on_side_to_move():
    """The same position with Black to move gives the same forks."""
    result = find_forks(BOTH_SIDES_FEN_BLACK_TO_MOVE)

    assert result == BOTH_SIDES_EXPECTED


def test_slider_attacks_stop_at_the_first_piece_on_each_line():
    """A rook does not attack the bishop behind the knight on its rank (no x-ray)."""
    result = find_forks("7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1")

    assert result == [Fork("a4", "white", "rook", ("d4", "a7"), ("knight", "rook"))]


def test_pinned_forker_is_still_reported():
    """A forker absolutely pinned to its own king is still reported."""
    fen = "k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1"
    assert chess.Board(fen).is_pinned(chess.WHITE, chess.E4)

    result = find_forks(fen)

    assert result == [Fork("e4", "white", "knight", ("g5", "d6"), ("bishop", "queen"))]


def test_defended_targets_still_count():
    """Targets defended by their own side still count as fork targets."""
    fen = "7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1"
    board = chess.Board(fen)
    assert board.is_attacked_by(chess.BLACK, chess.D5)
    assert board.is_attacked_by(chess.BLACK, chess.F5)

    result = find_forks(fen)

    assert result == [Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))]


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(
            "7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1",
            id="bishop-is-not-a-forker",
        ),
        pytest.param(
            "7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1",
            id="king-is-not-a-forker",
        ),
        pytest.param(
            "7k/8/3p4/8/3R2p1/8/8/K7 w - - 0 1",
            id="pawns-are-not-targets",
        ),
        pytest.param(
            "7k/8/3p4/8/3R2b1/8/8/K7 w - - 0 1",
            id="pawn-and-piece-is-one-target",
        ),
        pytest.param(
            "k7/2R5/5Q2/3N4/8/8/8/7K w - - 0 1",
            id="own-pieces-are-not-targets",
        ),
        pytest.param(
            "7k/8/8/8/4P3/3n1b2/8/K7 w - - 0 1",
            id="pawn-does-not-attack-backwards",
        ),
    ],
)
def test_position_without_qualifying_fork_returns_no_forks(fen):
    """Attack patterns that look like forks but do not qualify give no result."""
    result = find_forks(fen)

    assert result == []


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            id="start-position",
        ),
        pytest.param(
            "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
            id="bare-kings",
        ),
    ],
)
def test_position_without_forks_returns_empty_list(fen):
    """A position with no forks returns an empty list, not None."""
    result = find_forks(fen)

    assert isinstance(result, list)
    assert result == []


def test_fork_is_frozen_dataclass_with_documented_fields():
    """Fork is a frozen dataclass with the five fields in the documented order."""
    result = find_forks(KNIGHT_FORK_FEN)

    assert [f.name for f in dataclasses.fields(Fork)] == [
        "forker_square",
        "forker_color",
        "forker_piece",
        "target_squares",
        "target_pieces",
    ]
    assert result[0].forker_square == "d5"
    assert result[0].forker_color == "white"
    assert result[0].forker_piece == "knight"
    assert result[0].target_squares == ("f6", "c7")
    assert result[0].target_pieces == ("queen", "rook")
    assert isinstance(result[0].target_squares, tuple)
    assert isinstance(result[0].target_pieces, tuple)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].forker_square = "e5"


def test_each_call_returns_a_new_list():
    """Mutating a returned list does not affect the next call's result."""
    first = find_forks(KNIGHT_FORK_FEN)
    first.clear()

    second = find_forks(KNIGHT_FORK_FEN)

    assert second is not first
    assert second == [Fork("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))]


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("not a fen", id="garbage"),
        pytest.param("", id="empty"),
        pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
        pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
    ],
)
def test_invalid_fen_raises_tactics_error(fen):
    """Unparseable FENs and invalid positions raise TacticsError naming the input."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    message = str(exc_info.value)
    assert "invalid FEN" in message
    assert repr(fen) in message
    assert "expected" in message
    assert not str(exc_info.value).startswith("find forks failed")


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("not a fen", id="garbage"),
        pytest.param("", id="empty"),
    ],
)
def test_unparseable_fen_error_chains_the_original_value_error(fen):
    """A parse failure is raised from the original python-chess ValueError."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert not isinstance(exc_info.value.__cause__, TacticsError)


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
        pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
    ],
)
def test_illegal_position_error_has_no_chained_cause(fen):
    """An illegal-position error is not chained to another exception."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    assert exc_info.value.__cause__ is None
```

### 5.2 `backend/tests/test_forks_spec_positions.py` (scratch position check; must stay green)

`file_sha256` output (final content, as frozen here):

```
4274e47b73057bb1d756bb3741b599fa9213c5fb8e35f370c0a15522ec9c393c  backend/tests/test_forks_spec_positions.py
```

(The first, 27-case version hashed to
`73ffaeff17c340d26292c3ba70476852b4b27d5208542ac92b05dbffe8b7df71`. That version was superseded
before this file was written, and only the hash above is the reference.)

Full content:

```python
"""Pre-freeze confirmation of the positions in the fork-detection spec.

Scratch check required by
docs/orchestrator-runs/fork-detection-2026-11-23/spec.md section 5
("FEN verification"). It uses test-side python-chess only and does not import
app.services.forks. For every FEN in spec section 5 it asserts that the
position is valid and that, for every pawn, knight, rook and queen,
board.attacks(square) intersected with the enemy's non-pawn pieces gives
exactly the forks the spec expects (and none in the no-fork cases).
"""

import chess
import pytest

_FORKER_TYPES = (chess.PAWN, chess.KNIGHT, chess.ROOK, chess.QUEEN)
_TARGET_TYPES = (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)


def _geometric_forks(fen):
    """Return (forker, color, piece, target squares, target pieces) tuples for a valid FEN."""
    board = chess.Board(fen)
    assert board.is_valid(), f"{fen!r} is not a valid position: {board.status()!r}"
    forks = []
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is None or piece.piece_type not in _FORKER_TYPES:
            continue
        enemy_targets = chess.SquareSet()
        for target_type in _TARGET_TYPES:
            enemy_targets |= board.pieces(target_type, not piece.color)
        targets = list(board.attacks(square) & enemy_targets)
        if len(targets) >= 2:
            forks.append(
                (
                    chess.square_name(square),
                    chess.COLOR_NAMES[piece.color],
                    chess.PIECE_NAMES[piece.piece_type],
                    tuple(chess.square_name(t) for t in targets),
                    tuple(chess.PIECE_NAMES[board.piece_type_at(t)] for t in targets),
                )
            )
    return forks


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            "k7/2r5/5q2/3N4/8/8/8/7K w - - 0 1",
            [("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))],
            id="5.1-knight-forks-rook-and-queen",
        ),
        pytest.param(
            "r3k3/2N5/8/8/8/8/8/7K b - - 0 1",
            [("c7", "white", "knight", ("a8", "e8"), ("rook", "king"))],
            id="5.1-knight-royal-fork",
        ),
        pytest.param(
            "k7/2r1q3/5b2/3N4/8/8/8/7K w - - 0 1",
            [("d5", "white", "knight", ("f6", "c7", "e7"), ("bishop", "rook", "queen"))],
            id="5.1-knight-three-targets-verify",
        ),
        pytest.param(
            "7k/8/8/3n1b2/4P3/8/8/K7 w - - 0 1",
            [("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))],
            id="5.1-white-pawn-fork",
        ),
        pytest.param(
            "k7/8/8/3p4/2R1N3/8/8/7K w - - 0 1",
            [("d5", "black", "pawn", ("c4", "e4"), ("rook", "knight"))],
            id="5.1-black-pawn-fork",
        ),
        pytest.param(
            "7k/3n4/8/8/3R2b1/8/8/K7 w - - 0 1",
            [("d4", "white", "rook", ("g4", "d7"), ("bishop", "knight"))],
            id="5.1-rook-fork-file-and-rank",
        ),
        pytest.param(
            "7k/8/8/R3q3/8/8/7K/8 w - - 0 1",
            [("e5", "black", "queen", ("h2", "a5"), ("king", "rook"))],
            id="5.1-queen-fork-rank-and-diagonal",
        ),
        pytest.param(
            "7k/8/8/8/1b6/b7/N2n4/1Nn4K w - - 0 1",
            [
                ("b1", "white", "knight", ("d2", "a3"), ("knight", "bishop")),
                ("a2", "white", "knight", ("c1", "b4"), ("knight", "bishop")),
            ],
            id="5.3-one-color-ordering-verify",
        ),
        pytest.param(
            "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 w - - 0 1",
            [
                ("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")),
                ("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook")),
            ],
            id="5.3-both-sides-ordering-verify",
        ),
        pytest.param(
            "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 b - - 0 1",
            [
                ("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")),
                ("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook")),
            ],
            id="5.3-side-to-move-black",
        ),
        pytest.param(
            "7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1",
            [("a4", "white", "rook", ("d4", "a7"), ("knight", "rook"))],
            id="5.4-slider-stops-at-first-piece",
        ),
        pytest.param(
            "k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1",
            [("e4", "white", "knight", ("g5", "d6"), ("bishop", "queen"))],
            id="5.4-pinned-forker",
        ),
        pytest.param(
            "7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1",
            [("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))],
            id="5.4-defended-targets",
        ),
        pytest.param("7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1", [], id="5.5-bishop-is-not-a-forker"),
        pytest.param("7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1", [], id="5.5-king-is-not-a-forker"),
        pytest.param("7k/8/3p4/8/3R2p1/8/8/K7 w - - 0 1", [], id="5.5-pawns-are-not-targets"),
        pytest.param(
            "7k/8/3p4/8/3R2b1/8/8/K7 w - - 0 1", [], id="5.5-pawn-and-piece-is-one-target"
        ),
        pytest.param("k7/2R5/5Q2/3N4/8/8/8/7K w - - 0 1", [], id="5.5-own-pieces-are-not-targets"),
        pytest.param(
            "7k/8/8/8/4P3/3n1b2/8/K7 w - - 0 1", [], id="5.5-pawn-does-not-attack-backwards"
        ),
        pytest.param(
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            [],
            id="5.6-start-position",
        ),
        pytest.param("4k3/8/8/8/8/8/8/4K3 w - - 0 1", [], id="5.6-bare-kings"),
    ],
)
def test_spec_position_is_valid_and_has_the_expected_geometric_forks(fen, expected):
    """Each spec FEN is valid and its attack sets give exactly the spec's expected forks."""
    assert _geometric_forks(fen) == expected


def test_spec_bishop_and_king_in_no_fork_cases_do_attack_two_enemy_pieces():
    """The excluded-forker cases really do have a bishop or king attacking two enemy pieces."""
    bishop_board = chess.Board("7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1")
    king_board = chess.Board("7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1")

    assert set(bishop_board.attacks(chess.D4)) >= {chess.A7, chess.G7}
    assert set(king_board.attacks(chess.E4)) >= {chess.D5, chess.F5}


def test_spec_slider_case_has_enemy_bishop_behind_the_first_piece():
    """In the 5.4 slider case the g4 bishop sits behind d4 and is not in the rook's attacks."""
    board = chess.Board("7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1")

    assert board.piece_type_at(chess.G4) == chess.BISHOP
    assert chess.G4 not in board.attacks(chess.A4)


def test_spec_pinned_forker_precondition_holds():
    """The 5.4 pinned-forker precondition holds: the e4 knight is pinned to the e1 king."""
    board = chess.Board("k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1")

    assert board.is_pinned(chess.WHITE, chess.E4)


def test_spec_defended_targets_precondition_holds():
    """The 5.4 defended-targets precondition holds: black defends both d5 and f5."""
    board = chess.Board("7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1")

    assert board.is_attacked_by(chess.BLACK, chess.D5)
    assert board.is_attacked_by(chess.BLACK, chess.F5)


@pytest.mark.parametrize("fen", ["not a fen", ""], ids=["garbage", "empty"])
def test_spec_unparseable_fen_raises_value_error_in_python_chess(fen):
    """The 5.8 parse-failure inputs make chess.Board raise ValueError."""
    with pytest.raises(ValueError):
        chess.Board(fen)


@pytest.mark.parametrize(
    "fen",
    ["8/8/8/8/8/8/8/8 w - - 0 1", "4k3/8/8/8/8/8/8/4R1K1 w - - 0 1"],
    ids=["no-kings", "opposite-side-in-check"],
)
def test_spec_illegal_position_parses_but_is_not_valid(fen):
    """The 5.8 illegal-position inputs parse but fail board.is_valid()."""
    board = chess.Board(fen)

    assert not board.is_valid()
```

## 6. Expected green result (for the implementer and G2)

After `backend/app/services/forks.py` exists, a green run should collect 284 items: 223
pre-existing, 29 scratch and 32 in `test_forks.py`. Pytest must exit 0. G2 compares both
files above, by content and by `file_sha256`. A hash mismatch is a G2 hard failure.

## 7. Notes and deviations (reported, not hidden)

- **Two new test files instead of one.** Spec section 6 lists only `backend/tests/test_forks.py`.
  `test_forks_spec_positions.py` exists because the human required a confirmation by running the
  tests, and the spec says that check must not be a frozen assertion in `test_forks.py`. It also
  departs from "one test file per module" in the testing standards. It is listed here so
  that G2 and the reviewer count it.
- **Temporary placeholder.** For one run, `test_forks.py` was briefly a placeholder (section 2.1,
  step 3). The final bytes are identical to the version written first: both hash to `6acead...`.
- Spec section 7's "short summary" line was overridden by the human's G1 instruction (full
  verbatim output and full file copies above).
- No refused tool calls. Tools used: `file_read`, `file_write`, `git_status`, `test_runner`,
  `file_sha256`.
