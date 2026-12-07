---
classification: internal
project: proj-lessons
doc_type: api
---

# Keep HTTP Errors in Routes and Return Clean Error Messages

## What happened
While building the game and coach endpoints, we ran into several messy error-handling surprises. Custom `KeyError` messages came out wrapped in extra quotes. FastAPI's default 422 validation errors returned a complex list instead of a simple string, and risked repeating user input back in the response. We also noticed that `python-chess` accepts `"0000"` as a special null move instead of rejecting it as invalid, and error messages became inconsistent when both services and routes added their own prefixes.

## What was learned
Core chess logic is much easier to reuse and test when it does not know anything about HTTP or FastAPI. Keeping error formatting in one place gives the frontend and tests simple, predictable messages every time.

## How to apply this
Have service modules raise plain domain errors (like `MoveError` or `GameNotFoundError`) that only state what went wrong and what was expected. Let API routes convert those errors into HTTP status codes and add the `"<operation> failed: "` prefix (using `exc.args[0]` for `KeyError` subclasses so extra quotes do not appear). Keep the custom 422 handler in `backend/app/main.py` so validation errors always return a plain string without echoing submitted values, and always reject `"0000"` moves explicitly.
