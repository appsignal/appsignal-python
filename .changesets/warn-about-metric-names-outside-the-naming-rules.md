---
bump: patch
type: change
---

Log a warning when a metric name does not follow AppSignal's metric naming rules: up to 240 lowercase letters, digits, dots and underscores, starting with a letter. `increment_counter`, `add_distribution_value` and `set_gauge` log it once for each such name, and still send the metric. A metric name that OpenTelemetry does not accept, such as one with a space, is now dropped instead of raising an exception from the helper, or from `appsignal.start()` when the metric was sent before AppSignal started. A metric name that is not a string is now logged and dropped, instead of raising an exception.
