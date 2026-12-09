---
classification: internal
project: proj-lessons
doc_type: design
---

# Prevent Race Conditions on Concurrent Chess Moves Without Using a Lock

## What happened
At first, we checked whether a chess move matched the current board inside the API route instead of inside `GameStore`. A code review caught two race-condition risks. First, if the route paused on an `await` between checking the board and saving the move, two chess moves arriving at the same time could both slip through and record conflicting moves. Second, `Game.history` was a normal Python list, so outside code could edit it directly and bypass our checks. Keeping `GameStore` methods plain and synchronous without `await` prevents race conditions without needing a lock.

## What was learned
Our in-memory game store stays safe from race conditions without using a lock only when checking the board and saving a move happen together in one synchronous call with no `await`. Keeping the move list editable from outside the store makes it too easy to break game history.

## How to apply this
Keep all `GameStore` methods plain and synchronous—never put `await` inside them. Do the board-position check and the save together inside `GameStore.append_move`, and run any slow async work (like calling Stockfish) in the route handler before calling the store. Expose `Game.history` as a read-only tuple, run `uvicorn` with a single worker, and reset the in-memory store between tests in `backend/tests/conftest.py`.
