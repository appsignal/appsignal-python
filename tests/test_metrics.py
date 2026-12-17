from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import call

import pytest
from opentelemetry.metrics import Histogram, UpDownCounter, _Gauge
from opentelemetry.metrics._internal import _ProxyMeter
from opentelemetry.sdk.metrics import MeterProvider

from appsignal import add_distribution_value, increment_counter, set_gauge
from appsignal.metrics import _counters, _gauges, _histograms, _meter


def test_increment_counter_creates_new_counter():
    assert _counters.get("metric_name") is None

    increment_counter("metric_name", 1)

    assert isinstance(_counters["metric_name"], UpDownCounter)


def test_increment_counter_updates_existing_counter(mocker):
    increment_counter("metric_name", 1)

    counter_spy = mocker.spy(_counters["metric_name"], "add")
    increment_counter("metric_name", 1)

    counter_spy.assert_called_once_with(1, None)


def test_increment_counter_with_tags(mocker):
    increment_counter("metric_name", 1)

    counter_spy = mocker.spy(_counters["metric_name"], "add")

    increment_counter(
        "metric_name",
        1,
        {"tag1": "value1", "int": 123, "float": 123.456, "true": True, "false": False},
    )

    counter_spy.assert_called_once_with(
        1,
        {"tag1": "value1", "int": 123, "float": 123.456, "true": True, "false": False},
    )


def test_add_distribution_value_creates_new_histogram():
    assert _histograms.get("metric_name") is None

    add_distribution_value("metric_name", 1)

    assert isinstance(_histograms["metric_name"], Histogram)


def test_add_distribution_value_updates_existing_histogram(mocker):
    add_distribution_value("metric_name", 1)

    histogram_spy = mocker.spy(_histograms["metric_name"], "record")
    add_distribution_value("metric_name", 1)

    histogram_spy.assert_called_once_with(1, None)


def test_add_distribution_value_with_tags(mocker):
    add_distribution_value("metric_name", 1)

    histogram_spy = mocker.spy(_histograms["metric_name"], "record")

    add_distribution_value(
        "metric_name",
        1,
        {"tag1": "value1", "int": 123, "float": 123.456, "true": True, "false": False},
    )

    histogram_spy.assert_called_once_with(
        1,
        {"tag1": "value1", "int": 123, "float": 123.456, "true": True, "false": False},
    )


def test_set_gauge_creates_new_gauge(mocker):
    meter_spy = mocker.spy(_meter, "create_gauge")
    assert "metric_name" not in _gauges

    set_gauge("metric_name", 10)

    # Registers the gauges internally
    assert isinstance(_gauges["metric_name"], _Gauge)

    # Check if it was registered on the meter
    meter_spy.assert_called_once_with("metric_name")


def test_set_gauge_updates_existing_gauge(mocker):
    _gauges["existing"] = _meter.create_gauge("existing")
    gauge1_spy = mocker.spy(_gauges["existing"], "set")

    set_gauge("existing", 10)
    set_gauge("existing", 11, None)  # None is also the default

    gauge1_spy.assert_has_calls([call(10, None), call(11, None)])

    _gauges["existing_with_tags"] = _meter.create_gauge("existing_with_tags")
    gauge2_spy = mocker.spy(_gauges["existing_with_tags"], "set")

    set_gauge("existing_with_tags", 10, {"tag1": "value1"})
    set_gauge("existing_with_tags", 11, {"tag1": "value1"})

    gauge2_spy.assert_has_calls(
        [call(10, {"tag1": "value1"}), call(11, {"tag1": "value1"})]
    )


def tags_key(tags: dict[str, str]) -> frozenset[Any]:
    return frozenset(tags.items())


helpers = pytest.mark.parametrize(
    "helper", [increment_counter, add_distribution_value, set_gauge]
)


def recorded_metric_names(metrics_data: Any) -> list[str]:
    if metrics_data is None:
        return []

    return [
        metric.name
        for resource_metrics in metrics_data.resource_metrics
        for scope_metrics in resource_metrics.scope_metrics
        for metric in scope_metrics.metrics
    ]


def naming_rules_warning(name: str) -> str:
    return (
        f"The metric name {name} does not follow AppSignal's metric naming rules, "
        "and may not be stored. Metric names are up to 240 lowercase letters, "
        "digits, dots and underscores, starting with a letter. See "
        "https://docs.appsignal.com/metrics/custom.html#metric-naming"
    )


@helpers
def test_metric_name_following_naming_rules_does_not_warn(
    helper: Callable[..., None], metrics: Any, mocker: Any
) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")
    name = f"{helper.__name__}.valid_name"

    helper(name, 1)

    warning.assert_not_called()
    assert name in recorded_metric_names(metrics())


def test_metric_name_up_to_240_characters_follows_naming_rules(mocker: Any) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")

    increment_counter("a" * 240, 1)
    warning.assert_not_called()

    increment_counter("a" * 241, 1)
    increment_counter("trailing_newline\n", 1)
    assert warning.call_count == 2


@helpers
def test_metric_name_outside_naming_rules_warns_once_and_is_recorded(
    helper: Callable[..., None], metrics: Any, mocker: Any
) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")
    name = f"{helper.__name__}-name"

    helper(name, 1)
    helper(name, 1)

    warning.assert_called_once_with(naming_rules_warning(f'"{name}"'))
    assert name in recorded_metric_names(metrics())


@helpers
def test_metric_name_outside_instrument_name_syntax_warns_and_does_not_raise(
    helper: Callable[..., None], metrics: Any, mocker: Any
) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")
    create_spies = [
        mocker.spy(_meter, method)
        for method in ["create_up_down_counter", "create_histogram", "create_gauge"]
    ]
    name = f"Checkout Counter {helper.__name__}"
    recorded = recorded_metric_names(metrics())

    helper(name, 1)
    helper(name, 1)

    warning.assert_called_once_with(naming_rules_warning(f'"{name}"'))
    for spy in create_spies:
        spy.assert_not_called()
    assert set(recorded_metric_names(metrics())) <= set(recorded)


@helpers
def test_metric_name_outside_instrument_name_syntax_before_the_provider_is_set(
    helper: Callable[..., None], mocker: Any
) -> None:
    mocker.patch("appsignal.internal_logger.warning")
    meter = _ProxyMeter("appsignal-helpers")
    mocker.patch("appsignal.metrics._meter", meter)

    helper(f"Early Metric {helper.__name__}", 1)

    meter.on_set_meter_provider(MeterProvider())


def test_metric_name_warning_escapes_the_name(mocker: Any) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")

    increment_counter('quoted "name"', 1)

    warning.assert_called_once_with(naming_rules_warning('"quoted \\"name\\""'))


def test_metric_name_warning_does_not_escape_non_ascii_characters(
    mocker: Any,
) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")

    increment_counter("Café", 1)

    warning.assert_called_once_with(naming_rules_warning('"Café"'))


@helpers
def test_metric_name_that_is_not_a_string_warns_once_and_is_dropped(
    helper: Callable[..., None], metrics: Any, mocker: Any
) -> None:
    warning = mocker.patch("appsignal.internal_logger.warning")
    recorded = recorded_metric_names(metrics())

    for name in [123, None, b"bytes", ["unhashable"], 123]:
        helper(name, 1)

    assert [call.args[0] for call in warning.call_args_list] == [
        "The metric name 123 is not a string, so AppSignal drops its values.",
        "The metric name None is not a string, so AppSignal drops its values.",
        "The metric name b'bytes' is not a string, so AppSignal drops its values.",
        "The metric name ['unhashable'] is not a string, so AppSignal drops its "
        "values.",
    ]
    assert set(recorded_metric_names(metrics())) <= set(recorded)


def test_metric_name_the_sdk_raises_for_does_not_raise(mocker: Any) -> None:
    create = mocker.patch.object(
        _meter, "create_histogram", side_effect=Exception("rejected")
    )

    add_distribution_value("rejected_by_sdk", 1)
    add_distribution_value("rejected_by_sdk", 1)

    create.assert_called_once_with("rejected_by_sdk")
