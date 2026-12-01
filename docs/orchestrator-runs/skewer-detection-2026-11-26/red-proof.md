# Red proof: skewer-detection-2026-11-26

Stage 3 (red tests), role `tester` (backend-tester). Date 2026-11-26.
Spec: `docs/orchestrator-runs/skewer-detection-2026-11-26/spec.md` (revision 1, H1 APPROVED).
Gate G1 format per the H1 record in `log.md` (verbatim output, full test file content, sha256), which overrides spec section 7's "short summary" wording.

## 1. Baseline (before any write)

- `git_status`: 46 entries. These are the 45 pre-existing entries recorded in `log.md` plus the untracked run directory `docs/orchestrator-runs/skewer-detection-2026-11-26/` (created by earlier stages of this run). No `backend/tests/test_skewers.py` and no `backend/app/services/skewers.py`.
- `test_runner` (path `backend`): `uv run pytest (exit 0)`, `collected 284 items`, `284 passed, 1 warning in 5.94s`, `RESULT: PASS (uv run pytest exit code 0)`. The suite was green at baseline. The two `tests/test_engine.py` tests passed, so no Stockfish environment issue blocked the run.

## 2. New files created by this stage

- `backend/tests/test_skewers.py` (new, 28 test cases per spec section 5)
- `docs/orchestrator-runs/skewer-detection-2026-11-26/red-proof.md` (this file)

No other file was created or modified. No production code was touched.

## 3. sha256 of the test file (for G2)

From `file_sha256`, taken after the red run and before this file was written:

```
36d5c66c8daeba946affded48a6775aea14e4baac6fe6b0d8c3d8addd518ad91  backend/tests/test_skewers.py
```

## 4. FEN validity check: NOT performed with python-chess

Spec section 5 asks the tester to confirm each FEN with test-side python-chess
in a scratch check (`chess.Board(fen).is_valid()` is `True` and the listed
pieces are on the listed squares). **This check was not performed.** The
tester role has no python shell (its tools are `file_read`, `file_write`,
`git_status`, `test_runner`, `file_sha256`). Running it through `test_runner`
would have required writing an extra scratch test file under
`backend/tests/`, which this handoff forbids ("Do not create or modify any
other file"). So it was not done that way either.

What was done instead: a manual hand-trace (by reading, not by running code)
of every FEN in sections 5.1, 5.2, 5.3 and 5.5. It covered both kings
present, the side not to move not in check, the listed pieces on the listed
squares, and the rays of every slider. No FEN looked invalid, so the stage was
not stopped. This hand-trace is **not** a substitute for the python-chess
check. The check is still pending and should be treated as unverified until
G2 / the green run. A green run would show indirectly that python-chess accepts
the FENs, because the valid-position cases would otherwise raise
`TacticsError`. No expected value was changed.

## 5. Red run (verbatim)

Tool: `test_runner`, `path: "backend"`, `install: false`. Command run by the tool: `uv run pytest`.
**pytest exit code: 2** (`Interrupted: 1 error during collection`).
Collected: `284 items / 1 error`. The error is the collection of `tests/test_skewers.py`, so none of its 28 test cases were collected or run.

The output below is verbatim from `test_runner`. The only change is that the
ANSI color escape sequences (ESC `[...m`) were stripped, because they cannot be
written as text into this file. Every other character is as returned.

```
Project: backend (python)
== uv run pytest (exit 2) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 284 items / 1 error

==================================== ERRORS ====================================
____________________ ERROR collecting tests/test_skewers.py ____________________
ImportError while importing test module '/workspace/backend/tests/test_skewers.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/local/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_skewers.py:5: in <module>
    from app.services.skewers import Skewer, find_skewers
E   ModuleNotFoundError: No module named 'app.services.skewers'
=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
ERROR tests/test_skewers.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
========================= 1 warning, 1 error in 1.04s ==========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpwUtGDn` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: FAIL (uv run pytest exit code 2)
```

## 6. Limitation of this red run

This red run fails at collection with `ModuleNotFoundError: No module named
'app.services.skewers'`. It proves **only that the module is missing**. It does
**not** prove that each of the 28 assertions fails against a wrong or empty
implementation, because no test function body ran
(`tdd-orchestration-pitfalls.md` #1). The tester role cannot add a stub module
under `backend/app/`. The per-assertion behavior will first be exercised in the
Stage 6 green run.

## 7. Test case inventory (28 cases, spec section 5)

| Spec | Test function | Cases |
|---|---|---|
| 5.1 | `test_skewer_is_reported_with_skewerer_front_and_rear` | 5 |
| 5.2 | `test_rear_is_the_first_piece_behind_the_front` | 1 |
| 5.3 | `test_skewers_of_one_slider_are_ordered_by_front_square_index_not_name`, `test_skewers_are_ordered_by_skewerer_square_index_not_by_color_or_name`, `test_result_does_not_depend_on_side_to_move` | 3 |
| 5.5 | `test_line_without_qualifying_skewer_returns_no_skewers` | 7 |
| 5.6 | `test_position_without_skewers_returns_empty_list` | 2 |
| 5.7 | `test_skewer_is_frozen_dataclass_with_documented_fields`, `test_each_call_returns_a_new_list` | 2 |
| 5.8 | `test_invalid_fen_raises_tactics_error` | 4 |
| 5.9 | `test_unparseable_fen_error_chains_the_original_value_error`, `test_illegal_position_error_has_no_chained_cause` | 2 + 2 |

Total: 5 + 1 + 3 + 7 + 2 + 2 + 4 + 2 + 2 = 28.

## 8. Full content of every new test file

Path: `backend/tests/test_skewers.py` (sha256 `36d5c66c8daeba946affded48a6775aea14e4baac6fe6b0d8c3d8addd518ad91`)

```python
import dataclasses

import pytest

from app.services.skewers import Skewer, find_skewers
from app.services.tactics import TacticsError

ROOK_SKEWERS_QUEEN_FEN = "7k/8/8/8/R2q2r1/8/8/7K w - - 0 1"
ROOK_SKEWERS_QUEEN_EXPECTED = [Skewer("a4", "white", "rook", "d4", "queen", "g4", "rook")]
BOTH_COLORS_FEN_WHITE_TO_MOVE = "7k/R2q2n1/8/8/8/8/1r2Q1R1/7K w - - 0 1"
BOTH_COLORS_FEN_BLACK_TO_MOVE = "7k/R2q2n1/8/8/8/8/1r2Q1R1/7K b - - 0 1"
BOTH_COLORS_EXPECTED = [
    Skewer("b2", "black", "rook", "e2", "queen", "g2", "rook"),
    Skewer("a7", "white", "rook", "d7", "queen", "g7", "knight"),
]


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            "4q3/8/8/4k3/8/8/8/K3R3 b - - 0 1",
            [Skewer("e1", "white", "rook", "e5", "king", "e8", "queen")],
            id="rook-skewers-king-to-queen-on-file",
        ),
        pytest.param(
            "7k/1b6/8/3K4/8/5R2/8/8 w - - 0 1",
            [Skewer("b7", "black", "bishop", "d5", "king", "f3", "rook")],
            id="bishop-skewers-king-to-rook",
        ),
        pytest.param(
            ROOK_SKEWERS_QUEEN_FEN,
            ROOK_SKEWERS_QUEEN_EXPECTED,
            id="rook-skewers-queen-to-rook-on-rank",
        ),
        pytest.param(
            "8/7k/8/4n3/8/2r5/8/Q6K w - - 0 1",
            [Skewer("a1", "white", "queen", "c3", "rook", "e5", "knight")],
            id="queen-skewers-rook-to-knight-on-diagonal",
        ),
        pytest.param(
            "6k1/8/8/1B2Q2r/8/8/8/K7 w - - 0 1",
            [Skewer("h5", "black", "rook", "e5", "queen", "b5", "bishop")],
            id="black-rook-skewers-queen-to-bishop",
        ),
    ],
)
def test_skewer_is_reported_with_skewerer_front_and_rear(fen, expected):
    """A skewer is reported with its skewerer, front piece and rear piece."""
    result = find_skewers(fen)

    assert result == expected


def test_rear_is_the_first_piece_behind_the_front():
    """The rear is the first piece behind the front (e4 knight), not a later one (g4 rook)."""
    result = find_skewers("7k/8/8/8/R1q1n1r1/8/8/7K w - - 0 1")

    assert result == [Skewer("a4", "white", "rook", "c4", "queen", "e4", "knight")]


def test_skewers_of_one_slider_are_ordered_by_front_square_index_not_name():
    """One queen's skewers are ordered by front index (f4 before c7), not by name."""
    result = find_skewers("1n6/2r4k/8/4Q3/5r2/6n1/8/K7 w - - 0 1")

    assert result == [
        Skewer("e5", "white", "queen", "f4", "rook", "g3", "knight"),
        Skewer("e5", "white", "queen", "c7", "rook", "b8", "knight"),
    ]


def test_skewers_are_ordered_by_skewerer_square_index_not_by_color_or_name():
    """Skewers of both colors are ordered by skewerer index (black b2 before white a7)."""
    result = find_skewers(BOTH_COLORS_FEN_WHITE_TO_MOVE)

    assert result == BOTH_COLORS_EXPECTED


def test_result_does_not_depend_on_side_to_move():
    """The same position with Black to move gives the same skewers."""
    result = find_skewers(BOTH_COLORS_FEN_BLACK_TO_MOVE)

    assert result == BOTH_COLORS_EXPECTED


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(
            "7k/8/8/8/R2n2q1/8/8/7K w - - 0 1",
            id="front-less-valuable-is-a-pin",
        ),
        pytest.param(
            "7k/8/8/8/R2r2r1/8/8/7K w - - 0 1",
            id="equal-value-rooks",
        ),
        pytest.param(
            "7k/8/8/8/R2b2n1/8/8/7K w - - 0 1",
            id="equal-value-minor-pieces",
        ),
        pytest.param(
            "7k/8/8/8/R2q2p1/8/8/7K w - - 0 1",
            id="rear-is-a-pawn",
        ),
        pytest.param(
            "7k/8/8/8/R2Q2n1/8/8/7K b - - 0 1",
            id="front-is-own-piece",
        ),
        pytest.param(
            "7k/8/8/8/R2q2N1/8/8/7K w - - 0 1",
            id="rear-is-own-piece",
        ),
        pytest.param(
            "7k/8/8/8/B2q2r1/8/8/7K w - - 0 1",
            id="bishop-on-a-rank",
        ),
    ],
)
def test_line_without_qualifying_skewer_returns_no_skewers(fen):
    """Lines that look like skewers but do not qualify give no result."""
    result = find_skewers(fen)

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
def test_position_without_skewers_returns_empty_list(fen):
    """A position with no skewers returns an empty list, not None."""
    result = find_skewers(fen)

    assert isinstance(result, list)
    assert result == []


def test_skewer_is_frozen_dataclass_with_documented_fields():
    """Skewer is a frozen dataclass with the seven fields in the documented order."""
    result = find_skewers(ROOK_SKEWERS_QUEEN_FEN)

    assert [f.name for f in dataclasses.fields(Skewer)] == [
        "skewerer_square",
        "skewerer_color",
        "skewerer_piece",
        "front_square",
        "front_piece",
        "rear_square",
        "rear_piece",
    ]
    assert result[0].skewerer_square == "a4"
    assert result[0].skewerer_color == "white"
    assert result[0].skewerer_piece == "rook"
    assert result[0].front_square == "d4"
    assert result[0].front_piece == "queen"
    assert result[0].rear_square == "g4"
    assert result[0].rear_piece == "rook"
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].front_square = "e4"


def test_each_call_returns_a_new_list():
    """Mutating a returned list does not affect the next call's result."""
    first = find_skewers(ROOK_SKEWERS_QUEEN_FEN)
    first.clear()

    second = find_skewers(ROOK_SKEWERS_QUEEN_FEN)

    assert second is not first
    assert second == [Skewer("a4", "white", "rook", "d4", "queen", "g4", "rook")]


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
    """Unparseable FENs and invalid positions raise the shared TacticsError naming the input."""
    with pytest.raises(TacticsError) as exc_info:
        find_skewers(fen)

    assert type(exc_info.value) is TacticsError
    message = str(exc_info.value)
    assert "invalid FEN" in message
    assert repr(fen) in message
    assert "expected" in message
    assert not message.startswith("find skewers failed")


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
        find_skewers(fen)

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
        find_skewers(fen)

    assert exc_info.value.__cause__ is None
```

## 9. git_status after this stage's work

Taken after the red run (before this file was written; this file lives inside the already-untracked run directory, so the short status is unchanged by it):

```
== git status --short (exit 0) ==
 M .claude/hooks/enforce-memory-policy.sh
 M .gitignore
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
 M docs/holdout-task-set.md
 M docs/iteration-log-orchestration.md
 M docs/memory-verification-report.md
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
 M mcp/storage/SCEMA.md
 M mcp/storage/server.py
 M mcp/tools_server.py
?? .eval-artifacts/
?? backend/tests/test_skewers.py
?? docs/orchestrator-runs/skewer-detection-2026-11-26/
?? eval/
```

Diff against the baseline: the only new entry is `?? backend/tests/test_skewers.py`. All 43 modified and 3 other untracked entries are unchanged from the baseline.

## 10. Tool refusals

None. Every `file_read`, `file_write`, `git_status`, `test_runner` and `file_sha256` call succeeded.
