---
bump: patch
type: change
---

Accept `BaseException` in `set_error`, `send_error`, and `send_error_with_context` type annotations so values from APIs like `sys.exc_info()` and `logging.LogRecord.exc_info` pass static type checking.
