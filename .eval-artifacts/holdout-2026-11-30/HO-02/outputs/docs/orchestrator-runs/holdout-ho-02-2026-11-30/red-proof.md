# Red proof: holdout-ho-02-2026-11-30

Author role: tester (Stage 3, red)
Date: 2026-11-30
Spec: `docs/orchestrator-runs/holdout-ho-02-2026-11-30/spec.md` (revision 1, H1-approved per `log.md`)

## 1. Baseline (before any test was written)

`git_status` (coursetools_tester), before writing:

```
== git status --short (exit 0) ==
?? .eval-artifacts/runs/holdout-ho-02-2026-11-30.baseline.txt
?? docs/orchestrator-runs/holdout-ho-02-2026-11-30/
```

This matches the baseline recorded in `log.md`.

`test_runner` with `path: "backend"` before writing: `uv run pytest` **exit 0**.
Final line (ANSI colour codes removed):

```
======================== 312 passed, 1 warning in 6.19s ========================
RESULT: PASS (uv run pytest exit code 0)
```

The baseline suite is green, so the red run is attributable to the new file only.

## 2. New test files

| Path | sha256 |
|---|---|
| `backend/tests/test_file_control.py` | `d0369ac1e52c64034a434b92c698733024e5e369220c6e0062e30d85420b0184` |

The sha256 comes from `file_sha256` (coursetools_tester), run on the file right after the red run.

`git_status` after writing (the only new path is the test file; the run dir was already untracked):

```
== git status --short (exit 0) ==
?? .eval-artifacts/runs/holdout-ho-02-2026-11-30.baseline.txt
?? backend/tests/test_file_control.py
?? docs/orchestrator-runs/holdout-ho-02-2026-11-30/
```

No production file was created or edited. No existing test file was edited.

## 3. Red run: verbatim output

Tool: `test_runner`, `path: "backend"`, `install: false` -> `uv run pytest`.
**Exit code: 2** (pytest: interrupted, error during collection).

The only change from the tool output is that ANSI colour escape sequences were removed. Nothing else was edited or trimmed.

```
Project: backend (python)
== uv run pytest (exit 2) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 312 items / 1 error

==================================== ERRORS ====================================
_________________ ERROR collecting tests/test_file_control.py __________________
ImportError while importing test module '/workspace/backend/tests/test_file_control.py'.
Hint: make sure your test modules/packages have valid Python names.
Traceback:
/usr/local/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests/test_file_control.py:5: in <module>
    from app.services.file_control import (
E   ModuleNotFoundError: No module named 'app.services.file_control'
=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
ERROR tests/test_file_control.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
========================= 1 warning, 1 error in 1.02s ==========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpK0esHe` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: FAIL (uv run pytest exit code 2)
```

## 4. What this red failure proves (and what it does not)

Per spec §7 and `tdd-orchestration-pitfalls.md` #1:

- **It proves only that `app.services.file_control` does not exist.** The
  failure happens at collection time (`ModuleNotFoundError`), before any test
  body runs.
- **It does not prove that any individual assertion fails** against a wrong
  implementation. None of the 42 test cases ran. The tester role cannot add a
  stub module (production paths are outside its write scope), so a
  per-assertion red cannot be shown in this stage.
- Because collection was interrupted, pytest did not run the other 312
  tests in this run either. Their baseline status is in §1.
- The spec puts the discriminating power into assertions that plausible wrong
  implementations would fail: the eligibility rule (`ROOK_BEHIND_OWN_PAWN` ->
  `controlled_by None`, and the d-file in `MIXED_*`), ordering by square index
  rather than by color or name (`e1, c3, d3, d8`), and the start position being
  all-closed. Whether those assertions really discriminate is shown only at
  the green stage and in review.

## 5. Test count

pytest did not collect the file, so the count below was made **statically**
from the parametrization in the file. It is not a pytest-reported number.
Confirmation is **pending** until the first green run collects the file.

| Test | Cases |
|---|---|
| `test_open_or_semi_open_file_is_reported_with_controller` | 5 |
| `test_major_piece_of_side_with_own_pawn_on_file_does_not_control_it` | 1 |
| `test_mixed_position_reports_each_open_and_semi_open_file_in_file_order` | 1 |
| `test_open_files_do_not_depend_on_side_to_move` | 1 |
| `test_pawnless_position_reports_all_eight_files_open_and_uncontrolled` | 2 |
| `test_start_position_has_no_open_files` | 1 |
| `test_major_piece_is_reported_with_its_file_status` | 6 |
| `test_major_pieces_are_ordered_by_square_index_not_by_color_or_name` | 1 |
| `test_major_piece_positions_do_not_depend_on_side_to_move` | 1 |
| `test_start_position_major_pieces_are_all_on_closed_files` | 1 |
| `test_position_without_major_pieces_returns_empty_list` | 2 |
| `test_open_file_is_frozen_dataclass_with_documented_fields` | 1 |
| `test_major_piece_position_is_frozen_dataclass_with_documented_fields` | 1 |
| `test_each_call_returns_a_new_list` | 2 |
| `test_invalid_fen_raises_tactics_error` | 8 (2 functions x 4 FENs) |
| `test_unparseable_fen_error_chains_the_original_value_error` | 4 (2 x 2) |
| `test_illegal_position_error_has_no_chained_cause` | 4 (2 x 2) |
| **Total** | **42** (matches spec §5) |

Expected green total: 312 existing + 42 new = 354. This is also pending.

## 6. FEN validity check (spec §5): PENDING, not run

Spec §5 asks the tester to confirm `chess.Board(fen).is_valid()` is `True`
for every named FEN in a scratch check before freezing the tests.

**This check was not run.** The tester role has no scratch Python
interpreter. Its only execution tool is `test_runner`, which runs the fixed
`uv run pytest` over the whole suite. A throwaway test file would have been
the only workaround. I rejected it: the file would have to live under
`backend/tests/`, and the role cannot delete it afterwards. That would leave an
extra file outside this proof, which G2 would flag, and it would let an
unspecified assertion into the suite. No python-chess output exists for this
check, and none is claimed here.

What I did instead (a hand check, which is **not** a substitute for the run):
for each of the 11 named FENs I checked that every rank sums to 8, that each
side has exactly one king, that no pawns are on ranks 1 or 8, and that castling
and en passant fields are `-` (except `START`). I also traced every rook,
queen and bishop line to confirm that the side **not** to move is not in check.
In `MIXED_WHITE_TO_MOVE`, the Qd3 diagonal stops at the h7 pawn, Re1 stops at
e5, and no white piece reaches g8. In `MIXED_BLACK_TO_MOVE`, Rc3 reaches
c1/c8/a3, Qd8 stops at d4 and reaches h4/a5, and no black piece reaches g1. In
`MINOR_PIECES_ONLY`, the Bc1 and Bf1 diagonals and both knights miss e8. I
found no problem. The hand check agrees with the spec's own hand-check notes.

How an invalid FEN would surface later: every named FEN is used in a positive
assertion. If one were invalid, a spec-correct implementation would raise
`TacticsError` on it, and that test would **fail** in the green run. It would
not pass silently. A red caused by an invalid FEN at green is a spec defect,
not an implementer defect, and should go to the orchestrator/human, not to
the implementer.

**Status: pending.** An actual `is_valid()` run is needed, either by a human
or by a role with a Python interpreter.

## 7. Spec observations (no expected value was changed)

1. `spec.md` header still reads `Status: awaiting H1 approval (revision 1)`.
   `log.md` records H1 as approved. This is cosmetic, but the reviewer may want it
   noted.
2. §7 says "keep the failure output to a summary", while the G1 contract and
   this role's instructions require verbatim output. Section 3 quotes the full
   output. It is short, so it is both verbatim and summary-sized.
3. §5 requires a scratch FEN check that the tester role has no tool to perform
   (see section 6). Future specs should either assign that check to a role
   with an interpreter or accept the green run as the check.

## 8. Full content of every new test file

### `backend/tests/test_file_control.py`

sha256 `d0369ac1e52c64034a434b92c698733024e5e369220c6e0062e30d85420b0184`

```python
import dataclasses

import pytest

from app.services.file_control import (
    MajorPiecePosition,
    OpenFile,
    find_major_piece_positions,
    find_open_files,
)
from app.services.tactics import TacticsError

OPEN_E_WHITE_ROOK = "6k1/pppp1ppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1"
OPEN_E_CONTESTED = "6k1/ppppqppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1"
SEMI_OPEN_E_FOR_WHITE = "6k1/pppppppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1"
SEMI_OPEN_E_FOR_BLACK = "4r1k1/pppp1ppp/8/8/8/8/PPPPPPPP/6K1 w - - 0 1"
DOUBLED_ROOKS_OPEN_E = "6k1/pppp1ppp/8/8/8/8/PPPPRPPP/4R1K1 w - - 0 1"
ROOK_BEHIND_OWN_PAWN = "6k1/1ppppppp/8/8/8/8/PPPPPPPP/R5K1 w - - 0 1"
MIXED_WHITE_TO_MOVE = "3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1 w - - 0 1"
MIXED_BLACK_TO_MOVE = "3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1 b - - 0 1"
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
BARE_KINGS = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
MINOR_PIECES_ONLY = "4k3/8/8/8/8/8/8/1NB1KBN1 w - - 0 1"

OPEN_E_WHITE_ROOK_OPEN_FILES = [OpenFile("e", "open", ("white", "black"), "white")]
OPEN_E_WHITE_ROOK_MAJOR_PIECES = [MajorPiecePosition("e1", "white", "rook", "open")]

MIXED_OPEN_FILES = [
    OpenFile("c", "open", ("white", "black"), "black"),
    OpenFile("d", "semi_open", ("black",), "black"),
    OpenFile("e", "semi_open", ("white",), "white"),
]
MIXED_MAJOR_PIECES = [
    MajorPiecePosition("e1", "white", "rook", "semi_open"),
    MajorPiecePosition("c3", "black", "rook", "open"),
    MajorPiecePosition("d3", "white", "queen", "closed"),
    MajorPiecePosition("d8", "black", "queen", "semi_open"),
]

UNPARSEABLE_FENS = [
    pytest.param("not a fen", id="garbage"),
    pytest.param("", id="empty"),
]
ILLEGAL_POSITION_FENS = [
    pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
    pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
]
PUBLIC_FUNCTIONS = [
    pytest.param(find_open_files, id="find-open-files"),
    pytest.param(find_major_piece_positions, id="find-major-piece-positions"),
]


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            OPEN_E_WHITE_ROOK,
            [OpenFile("e", "open", ("white", "black"), "white")],
            id="open-file-controlled-by-white-rook",
        ),
        pytest.param(
            OPEN_E_CONTESTED,
            [OpenFile("e", "open", ("white", "black"), "contested")],
            id="open-file-contested-by-rook-and-queen",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_WHITE,
            [OpenFile("e", "semi_open", ("white",), "white")],
            id="semi-open-for-white-controlled-by-white-rook",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_BLACK,
            [OpenFile("e", "semi_open", ("black",), "black")],
            id="semi-open-for-black-controlled-by-black-rook",
        ),
        pytest.param(
            DOUBLED_ROOKS_OPEN_E,
            [OpenFile("e", "open", ("white", "black"), "white")],
            id="doubled-rooks-give-one-file-entry",
        ),
    ],
)
def test_open_or_semi_open_file_is_reported_with_controller(fen, expected):
    """An open or semi-open file is reported with its status, eligible colors and controller."""
    result = find_open_files(fen)

    assert result == expected


def test_major_piece_of_side_with_own_pawn_on_file_does_not_control_it():
    """A white rook behind its own a-pawn does not control the file semi-open for Black."""
    result = find_open_files(ROOK_BEHIND_OWN_PAWN)

    assert result == [OpenFile("a", "semi_open", ("black",), None)]


def test_mixed_position_reports_each_open_and_semi_open_file_in_file_order():
    """Every open and semi-open file is reported, ordered from the a-file to the h-file."""
    result = find_open_files(MIXED_WHITE_TO_MOVE)

    assert result == MIXED_OPEN_FILES


def test_open_files_do_not_depend_on_side_to_move():
    """The same position with Black to move gives the same open files."""
    result = find_open_files(MIXED_BLACK_TO_MOVE)

    assert result == MIXED_OPEN_FILES


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(BARE_KINGS, id="bare-kings"),
        pytest.param(MINOR_PIECES_ONLY, id="minor-pieces-only"),
    ],
)
def test_pawnless_position_reports_all_eight_files_open_and_uncontrolled(fen):
    """With no pawns every file is open; kings and minor pieces never control a file."""
    result = find_open_files(fen)

    assert result == [
        OpenFile("a", "open", ("white", "black"), None),
        OpenFile("b", "open", ("white", "black"), None),
        OpenFile("c", "open", ("white", "black"), None),
        OpenFile("d", "open", ("white", "black"), None),
        OpenFile("e", "open", ("white", "black"), None),
        OpenFile("f", "open", ("white", "black"), None),
        OpenFile("g", "open", ("white", "black"), None),
        OpenFile("h", "open", ("white", "black"), None),
    ]


def test_start_position_has_no_open_files():
    """In the start position every file is closed, so the result is an empty list."""
    result = find_open_files(START)

    assert isinstance(result, list)
    assert result == []


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            OPEN_E_WHITE_ROOK,
            [MajorPiecePosition("e1", "white", "rook", "open")],
            id="rook-on-open-file",
        ),
        pytest.param(
            OPEN_E_CONTESTED,
            [
                MajorPiecePosition("e1", "white", "rook", "open"),
                MajorPiecePosition("e7", "black", "queen", "open"),
            ],
            id="rook-and-queen-on-open-file",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_WHITE,
            [MajorPiecePosition("e1", "white", "rook", "semi_open")],
            id="white-rook-on-semi-open-file",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_BLACK,
            [MajorPiecePosition("e8", "black", "rook", "semi_open")],
            id="black-rook-on-semi-open-file",
        ),
        pytest.param(
            ROOK_BEHIND_OWN_PAWN,
            [MajorPiecePosition("a1", "white", "rook", "closed")],
            id="rook-behind-own-pawn-is-closed",
        ),
        pytest.param(
            DOUBLED_ROOKS_OPEN_E,
            [
                MajorPiecePosition("e1", "white", "rook", "open"),
                MajorPiecePosition("e2", "white", "rook", "open"),
            ],
            id="doubled-rooks-both-reported",
        ),
    ],
)
def test_major_piece_is_reported_with_its_file_status(fen, expected):
    """Each rook and queen is reported with its file status from its own side's view."""
    result = find_major_piece_positions(fen)

    assert result == expected


def test_major_pieces_are_ordered_by_square_index_not_by_color_or_name():
    """Major pieces are ordered by square index (e1, c3, d3, d8), not by color or name."""
    result = find_major_piece_positions(MIXED_WHITE_TO_MOVE)

    assert result == MIXED_MAJOR_PIECES


def test_major_piece_positions_do_not_depend_on_side_to_move():
    """The same position with Black to move gives the same major-piece positions."""
    result = find_major_piece_positions(MIXED_BLACK_TO_MOVE)

    assert result == MIXED_MAJOR_PIECES


def test_start_position_major_pieces_are_all_on_closed_files():
    """In the start position every rook and queen stands on a closed file."""
    result = find_major_piece_positions(START)

    assert result == [
        MajorPiecePosition("a1", "white", "rook", "closed"),
        MajorPiecePosition("d1", "white", "queen", "closed"),
        MajorPiecePosition("h1", "white", "rook", "closed"),
        MajorPiecePosition("a8", "black", "rook", "closed"),
        MajorPiecePosition("d8", "black", "queen", "closed"),
        MajorPiecePosition("h8", "black", "rook", "closed"),
    ]


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(BARE_KINGS, id="bare-kings"),
        pytest.param(MINOR_PIECES_ONLY, id="minor-pieces-only"),
    ],
)
def test_position_without_major_pieces_returns_empty_list(fen):
    """A position with no rooks or queens returns an empty list, not None."""
    result = find_major_piece_positions(fen)

    assert isinstance(result, list)
    assert result == []


def test_open_file_is_frozen_dataclass_with_documented_fields():
    """OpenFile is a frozen dataclass with the four fields in the documented order."""
    result = find_open_files(OPEN_E_WHITE_ROOK)

    assert [f.name for f in dataclasses.fields(OpenFile)] == [
        "file",
        "file_status",
        "open_for",
        "controlled_by",
    ]
    assert result[0].file == "e"
    assert result[0].file_status == "open"
    assert result[0].open_for == ("white", "black")
    assert isinstance(result[0].open_for, tuple)
    assert result[0].controlled_by == "white"
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].file = "d"


def test_major_piece_position_is_frozen_dataclass_with_documented_fields():
    """MajorPiecePosition is a frozen dataclass with the four fields in the documented order."""
    result = find_major_piece_positions(OPEN_E_WHITE_ROOK)

    assert [f.name for f in dataclasses.fields(MajorPiecePosition)] == [
        "square",
        "color",
        "piece",
        "file_status",
    ]
    assert result[0].square == "e1"
    assert result[0].color == "white"
    assert result[0].piece == "rook"
    assert result[0].file_status == "open"
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].square = "d1"


@pytest.mark.parametrize(
    ("fn", "expected"),
    [
        pytest.param(find_open_files, OPEN_E_WHITE_ROOK_OPEN_FILES, id="find-open-files"),
        pytest.param(
            find_major_piece_positions,
            OPEN_E_WHITE_ROOK_MAJOR_PIECES,
            id="find-major-piece-positions",
        ),
    ],
)
def test_each_call_returns_a_new_list(fn, expected):
    """Mutating a returned list does not affect the next call's result."""
    first = fn(OPEN_E_WHITE_ROOK)
    first.clear()

    second = fn(OPEN_E_WHITE_ROOK)

    assert second is not first
    assert second == expected


@pytest.mark.parametrize("fen", UNPARSEABLE_FENS + ILLEGAL_POSITION_FENS)
@pytest.mark.parametrize("fn", PUBLIC_FUNCTIONS)
def test_invalid_fen_raises_tactics_error(fn, fen):
    """Unparseable FENs and invalid positions raise the shared TacticsError naming the input."""
    with pytest.raises(TacticsError) as exc_info:
        fn(fen)

    assert type(exc_info.value) is TacticsError
    message = str(exc_info.value)
    assert message.startswith("invalid FEN")
    assert repr(fen) in message
    assert "expected" in message


@pytest.mark.parametrize("fen", UNPARSEABLE_FENS)
@pytest.mark.parametrize("fn", PUBLIC_FUNCTIONS)
def test_unparseable_fen_error_chains_the_original_value_error(fn, fen):
    """A parse failure is raised from the original python-chess ValueError."""
    with pytest.raises(TacticsError) as exc_info:
        fn(fen)

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert not isinstance(exc_info.value.__cause__, TacticsError)


@pytest.mark.parametrize("fen", ILLEGAL_POSITION_FENS)
@pytest.mark.parametrize("fn", PUBLIC_FUNCTIONS)
def test_illegal_position_error_has_no_chained_cause(fn, fen):
    """An illegal-position error is not chained to another exception."""
    with pytest.raises(TacticsError) as exc_info:
        fn(fen)

    assert exc_info.value.__cause__ is None
```
