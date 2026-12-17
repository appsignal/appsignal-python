from __future__ import annotations

import json
import re
import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeVar

from opentelemetry.metrics import (
    Histogram,
    NoOpHistogram,
    NoOpUpDownCounter,
    UpDownCounter,
    _Gauge,
    _NoOpGauge,
    get_meter,
)

from . import internal_logger as logger


if TYPE_CHECKING:
    Tags = dict[str, str | int | float | bool] | None
    TagsKey = frozenset[Any] | None

_meter = get_meter("appsignal-helpers")

_NAME = re.compile(r"[a-z][a-z0-9._]{0,239}")

# The OpenTelemetry SDK raises when it creates an instrument with a name outside
# its instrument name syntax. For an instrument created before the meter
# provider is set, it raises when the provider is set.
_INSTRUMENT_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_./-]{0,254}")

_DOCS = "https://docs.appsignal.com/metrics/custom.html#metric-naming"

_logged_warnings: set[str] = set()
_logged_warnings_lock = threading.Lock()

_InstrumentT = TypeVar("_InstrumentT")


def _check_name(name: object) -> bool:
    if not isinstance(name, str):
        _warn_once(
            f"The metric name {name!r} is not a string, so AppSignal drops its values."
        )
        return False

    if _NAME.fullmatch(name) is None:
        quoted = json.dumps(name, ensure_ascii=False)
        _warn_once(
            f"The metric name {quoted} does not follow AppSignal's metric naming "
            "rules, and may not be stored. Metric names are up to 240 lowercase "
            "letters, digits, dots and underscores, starting with a letter. See "
            f"{_DOCS}"
        )

    return True


def _warn_once(message: str) -> None:
    with _logged_warnings_lock:
        if message in _logged_warnings:
            return
        _logged_warnings.add(message)

    logger.warning(message)


def _instrument(
    instruments: dict[str, _InstrumentT],
    name: str,
    create: Callable[[str], _InstrumentT],
    noop: Callable[[str], _InstrumentT],
) -> _InstrumentT:
    if name in instruments:
        return instruments[name]

    instrument = noop(name)
    if _INSTRUMENT_NAME.fullmatch(name) is not None:
        try:
            instrument = create(name)
        except Exception:
            pass

    instruments[name] = instrument
    return instrument


_counters: dict[str, UpDownCounter] = {}


def increment_counter(name: str, value: int | float, tags: Tags = None) -> None:
    if not _check_name(name):
        return

    counter = _instrument(
        _counters, name, _meter.create_up_down_counter, NoOpUpDownCounter
    )
    counter.add(value, tags)


_histograms: dict[str, Histogram] = {}


def add_distribution_value(name: str, value: int | float, tags: Tags = None) -> None:
    if not _check_name(name):
        return

    histogram = _instrument(_histograms, name, _meter.create_histogram, NoOpHistogram)
    histogram.record(value, tags)


_gauges: dict[str, _Gauge] = {}


def set_gauge(name: str, value: float, tags: Tags = None) -> None:
    if not _check_name(name):
        return

    gauge = _instrument(_gauges, name, _meter.create_gauge, _NoOpGauge)
    gauge.set(value, tags)
