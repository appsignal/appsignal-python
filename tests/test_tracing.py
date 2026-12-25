from __future__ import annotations

import sys

import pytest
from opentelemetry import trace
from opentelemetry.trace import StatusCode

from appsignal import (
    send_error,
    send_error_with_context,
    set_body,
    set_category,
    set_custom_data,
    set_error,
    set_function_parameters,
    set_header,
    set_name,
    set_namespace,
    set_params,
    set_request_payload,
    set_request_query_parameters,
    set_root_name,
    set_session_data,
    set_sql_body,
    set_tag,
)
from appsignal.client import Client


tracer = trace.get_tracer("appsignal/tests")


class FooError(Exception):
    pass


class FooBaseError(BaseException):
    pass


def raised_error():
    try:
        raise FooError("Whoops!")
    except FooError as error:
        return error


def test_set_attributes(spans):
    with tracer.start_as_current_span("span"):
        set_body("Span body")
        set_sql_body("SELECT * FROM users")
        set_category("some.query")
        set_name("Some query")
        set_custom_data({"chunky": "bacon"})
        set_params({"id": 123})
        set_session_data({"admin": True})
        set_header("content-type", "application/json")
        set_tag("something", True)
        set_namespace("web")
        set_root_name("Root name")

    assert dict(spans()[0].attributes) == {
        "appsignal.body": "Span body",
        "appsignal.sql_body": "SELECT * FROM users",
        "appsignal.category": "some.query",
        "appsignal.name": "Some query",
        "appsignal.custom_data": '{"chunky": "bacon"}',
        "appsignal.request.parameters": '{"id": 123}',
        "appsignal.request.session_data": '{"admin": true}',
        "appsignal.request.headers.content-type": "application/json",
        "appsignal.tag.something": True,
        "appsignal.namespace": "web",
        "appsignal.root_name": "Root name",
    }


def test_set_root_name_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_root_name("Root name")

    attributes = dict(spans()[0].attributes)
    assert attributes["appsignal.action_name"] == "Root name"
    assert "appsignal.root_name" not in attributes


def test_set_name_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_name("New name")

    span = spans()[0]
    assert span.name == "New name"
    assert "appsignal.name" not in dict(span.attributes)


def test_set_params_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_params({"id": 123})

    attributes = dict(spans()[0].attributes)
    assert attributes["appsignal.request.payload"] == '{"id": 123}'
    assert "appsignal.request.parameters" not in attributes


def test_set_each_kind_of_params_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_request_payload({"id": 123})
        set_request_query_parameters({"page": 2})
        set_function_parameters({"job": "argument"})

    attributes = dict(spans()[0].attributes)
    assert attributes["appsignal.request.payload"] == '{"id": 123}'
    assert attributes["appsignal.request.query_parameters"] == '{"page": 2}'
    assert attributes["appsignal.function.parameters"] == '{"job": "argument"}'
    assert "appsignal.request.parameters" not in attributes


def test_set_each_kind_of_params_agent_mode(spans):
    with tracer.start_as_current_span("span"):
        set_request_payload({"id": 123})

    assert dict(spans()[0].attributes) == {
        "appsignal.request.parameters": '{"id": 123}'
    }

    with tracer.start_as_current_span("span"):
        set_request_query_parameters({"page": 2})

    assert dict(spans()[0].attributes) == {
        "appsignal.request.parameters": '{"page": 2}'
    }

    with tracer.start_as_current_span("span"):
        set_function_parameters({"job": "argument"})

    assert dict(spans()[0].attributes) == {
        "appsignal.request.parameters": '{"job": "argument"}'
    }


def test_set_params_warns_in_collector_mode(spans, mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_params({"id": 123})
        set_params({"id": 456})

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert len(warning_messages) == 1
    assert "`set_params` is deprecated when a collector is used" in (
        warning_messages[0]
    )


def test_set_params_does_not_warn_in_agent_mode(spans, mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    with tracer.start_as_current_span("span"):
        set_params({"id": 123})

    assert mock_warning.call_count == 0


def test_set_header_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_header("content-type", "application/json")

    attributes = dict(spans()[0].attributes)
    assert attributes["http.request.header.content-type"] == "application/json"
    assert "appsignal.request.headers.content-type" not in attributes


def test_set_header_normalizes_the_name_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_header("Content_Type", "application/json")

    attributes = dict(spans()[0].attributes)
    assert attributes["http.request.header.content-type"] == "application/json"


def test_set_header_agent_mode_keeps_the_name(spans):
    with tracer.start_as_current_span("span"):
        set_header("Content_Type", "application/json")

    attributes = dict(spans()[0].attributes)
    assert attributes["appsignal.request.headers.Content_Type"] == "application/json"


def test_set_sql_body_collector_mode(spans):
    Client(
        active=True,
        name="MyApp",
        push_api_key="0000-0000-0000-0000",
        collector_endpoint="https://custom-endpoint.appsignal.com",
    )

    with tracer.start_as_current_span("span"):
        set_sql_body("SELECT * FROM users")

    attributes = dict(spans()[0].attributes)
    assert attributes["db.system.name"] == "other_sql"
    assert attributes["db.query.text"] == "SELECT * FROM users"
    assert "appsignal.sql_body" not in attributes


def test_set_attributes_on_span(spans):
    with tracer.start_as_current_span("parent span") as span:
        with tracer.start_as_current_span("child span"):
            set_body("Span body", span)
            set_sql_body("SELECT * FROM users", span)
            set_category("some.query", span)
            set_name("Some query", span)
            set_custom_data({"chunky": "bacon"}, span)
            set_params({"id": 123}, span)
            set_session_data({"admin": True}, span)
            set_header("content-type", "application/json", span)
            set_tag("something", True, span)
            set_namespace("web", span)
            set_root_name("Root name", span)

    spans = spans()
    assert len(spans) == 2

    parent_span = next(span for span in spans if span.name == "parent span")
    assert dict(parent_span.attributes) == {
        "appsignal.body": "Span body",
        "appsignal.sql_body": "SELECT * FROM users",
        "appsignal.category": "some.query",
        "appsignal.name": "Some query",
        "appsignal.custom_data": '{"chunky": "bacon"}',
        "appsignal.request.parameters": '{"id": 123}',
        "appsignal.request.session_data": '{"admin": true}',
        "appsignal.request.headers.content-type": "application/json",
        "appsignal.tag.something": True,
        "appsignal.namespace": "web",
        "appsignal.root_name": "Root name",
    }

    child_span = next(span for span in spans if span.name == "child span")
    assert dict(child_span.attributes) == {}


def test_set_error(spans):
    with tracer.start_as_current_span("current span name"):
        set_error(raised_error())

    span = spans()[0]
    assert span.status.status_code == StatusCode.ERROR
    event = span.events[0]
    assert event.name == "exception"
    assert event.attributes["exception.type"] == "tests.test_tracing.FooError"
    assert event.attributes["exception.message"] == "Whoops!"


def test_set_error_on_span(spans):
    with tracer.start_as_current_span("parent span") as span:
        with tracer.start_as_current_span("child span"):
            set_error(raised_error(), span)

    spans = spans()
    assert len(spans) == 2

    parent_span = next(span for span in spans if span.name == "parent span")
    assert parent_span.status.status_code == StatusCode.ERROR

    event = parent_span.events[0]
    assert event.name == "exception"
    assert event.attributes["exception.type"] == "tests.test_tracing.FooError"
    assert event.attributes["exception.message"] == "Whoops!"

    child_span = next(span for span in spans if span.name == "child span")
    assert len(child_span.events) == 0


def test_send_error(spans):
    send_error(raised_error())

    span = spans()[0]
    assert span.name == "FooError"
    assert span.status.status_code == StatusCode.ERROR

    event = span.events[0]
    assert event.name == "exception"
    assert event.attributes["exception.type"] == "tests.test_tracing.FooError"
    assert event.attributes["exception.message"] == "Whoops!"


def test_send_error_with_current_span(spans):
    with tracer.start_as_current_span("current span"):
        send_error(raised_error())

    spans = spans()
    assert len(spans) == 2

    current_span = next(span for span in spans if span.name == "current span")
    assert current_span.status.status_code != StatusCode.ERROR
    assert len(current_span.events) == 0

    error_span = next(span for span in spans if span.name == "FooError")
    assert error_span.status.status_code == StatusCode.ERROR

    event = error_span.events[0]
    assert event.name == "exception"
    assert event.attributes["exception.type"] == "tests.test_tracing.FooError"
    assert event.attributes["exception.message"] == "Whoops!"

    assert current_span.parent is None
    assert (
        current_span.get_span_context().trace_id
        != error_span.get_span_context().trace_id
    )


def test_send_error_with_context(spans):
    # Using implicit current span
    with send_error_with_context(raised_error()):
        set_params({"foo": "bar"})

    # Using explicit `with` block span
    with send_error_with_context(raised_error()) as current_span:
        set_params({"foo": "bar"}, current_span)

    spans = spans()
    assert len(spans) == 2

    for span in spans:
        assert span.name == "FooError"
        assert span.status.status_code == StatusCode.ERROR
        assert dict(span.attributes) == {
            "appsignal.request.parameters": '{"foo": "bar"}'
        }

        event = span.events[0]
        assert event.name == "exception"
        assert event.attributes["exception.type"] == "tests.test_tracing.FooError"
        assert event.attributes["exception.message"] == "Whoops!"


def test_send_error_with_context_closes_span_when_block_raises(spans):
    # An error raised inside the `with` block bubbles out to the caller, but the
    # error span is still ended and exported.
    with pytest.raises(RuntimeError, match="Kaboom!"):
        with send_error_with_context(raised_error()):
            raise RuntimeError("Kaboom!")

    span = spans()[0]
    assert span.name == "FooError"
    assert span.status.status_code == StatusCode.ERROR

    event = span.events[0]
    assert event.name == "exception"
    assert event.attributes["exception.type"] == "tests.test_tracing.FooError"
    assert event.attributes["exception.message"] == "Whoops!"


def test_error_helpers_accept_base_exception(spans):
    try:
        raise FooBaseError("Base whoops!")
    except FooBaseError:
        exc = sys.exc_info()[1]

    assert exc is not None

    with tracer.start_as_current_span("base_error_span"):
        set_error(exc)

    send_error(exc)

    with send_error_with_context(exc):
        set_params({"source": "base"})

    recorded = spans()
    assert len(recorded) == 3

    for span in recorded:
        assert span.status.status_code == StatusCode.ERROR
        event = span.events[0]
        assert event.name == "exception"
        assert event.attributes["exception.type"] == "tests.test_tracing.FooBaseError"
        assert event.attributes["exception.message"] == "Base whoops!"
