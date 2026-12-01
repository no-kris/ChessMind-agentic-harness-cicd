---
classification: internal
project: proj-lessons
doc_type: debugging
---

# Set Up the `app` Logger Directly Instead of Trusting Uvicorn Defaults

## What happened
Early in development, our backend was logging game events at the `INFO` level, but none of those messages showed up when we ran the server with `uvicorn`. Our tests never caught this because they did not check live server logs. Uvicorn only sets up its own server logs, leaving Python's default log level at `WARNING`, which hid all our `INFO` messages. We also found that Python's `logging.basicConfig()` does not work reliably here because `pytest` sets up logging first during tests, causing `basicConfig()` to do nothing.

## What was learned
Do not assume the server or test runner will display your app's `INFO` logs automatically. Our app needs its own explicit logging setup that works the same way in both local runs and tests.

## How to apply this
Keep the `configure_logging` call in `backend/app/main.py` aimed at the `app` logger (not the global root logger), and read the level from `LOG_LEVEL`. Fail immediately at startup if someone passes an invalid log level. In new backend files, just use `logging.getLogger(__name__)` and avoid `logging.basicConfig()`.
