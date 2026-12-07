from __future__ import annotations

import os
import select
import socket
from typing import Any, cast
from uuid import UUID

import pytest
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.trace import TracerProvider

from appsignal.__about__ import __version__
from appsignal.config import Config, Options


# The system source detects configuration from these environment variables, so
# a value that happens to be set where the tests run changes what it detects.
DETECTED_ENVIRONMENT_VARIABLES = [
    "APP_REVISION",
    "CONTAINER_VERSION",
    "DOKKU_ROOT",
    "DYNO",
    "HEROKU_BUILD_COMMIT",
    "HEROKU_SLUG_COMMIT",
    "HOSTNAME",
    "KAMAL_VERSION",
    "RENDER_GIT_COMMIT",
]


@pytest.fixture(autouse=True)
def clear_detected_environment_variables():
    for variable in DETECTED_ENVIRONMENT_VARIABLES:
        os.environ.pop(variable, None)


def test_option():
    config = Config(Options(active=False, enable_host_metrics=True))

    assert config.option("active") is False
    assert config.option("enable_host_metrics") is True
    assert config.option("nonsense") is None


def test_source_order():
    # Read only from default
    config = Config()
    assert config.sources["default"]["enable_host_metrics"] is True
    assert config.option("enable_host_metrics") is True

    # Read from environment
    os.environ["APPSIGNAL_ENABLE_HOST_METRICS"] = "false"
    config = Config()
    assert config.sources["default"]["enable_host_metrics"] is True
    assert config.sources["environment"]["enable_host_metrics"] is False
    assert config.option("enable_host_metrics") is False

    # Read from config initializer last
    os.environ["APPSIGNAL_HOSTNAME"] = "env name"
    config = Config(Options(hostname="initial name"))
    assert config.sources["environment"]["hostname"] == "env name"
    assert config.sources["initial"]["hostname"] == "initial name"
    assert config.option("hostname") == "initial name"


def test_system_source():
    config = Config()

    assert list(config.sources["system"].keys()) == ["app_path", "hostname"]
    assert "app_path" in list(config.options.keys())
    assert "hostname" in list(config.options.keys())


def test_system_source_hostname():
    config = Config()

    assert config.option("hostname") == socket.gethostname()


def test_system_source_hostname_from_hostname_variable():
    os.environ["HOSTNAME"] = "from-hostname"
    config = Config()

    assert config.option("hostname") == "from-hostname"


def test_system_source_hostname_prefers_the_dyno_name():
    os.environ["DYNO"] = "web.1"
    os.environ["HOSTNAME"] = "from-hostname"
    config = Config()

    assert config.option("hostname") == "web.1"


def test_initial_options_none_does_not_override_detected_values():
    os.environ["RENDER_GIT_COMMIT"] = "abc123"
    config = Config(Options(hostname=None, revision=None))

    assert config.option("hostname") == socket.gethostname()
    assert config.option("revision") == "abc123"


def test_initial_options_none_still_overrides_defaults():
    config = Config(Options(request_headers=None))

    assert config.option("request_headers") is None


def test_system_source_platform():
    config = Config()

    assert "platform" not in config.sources["system"]


def test_system_source_platform_dokku():
    os.environ["DOKKU_ROOT"] = "~dokku"
    config = Config()

    assert config.option("platform") == "dokku"


def test_system_source_platform_heroku():
    os.environ["DYNO"] = "web.1"
    config = Config()

    assert config.option("platform") == "heroku"


def test_system_source_platform_prefers_dokku():
    os.environ["DOKKU_ROOT"] = "~dokku"
    os.environ["DYNO"] = "web.1"
    config = Config()

    assert config.option("platform") == "dokku"


def test_system_source_revision():
    config = Config()

    assert "revision" not in config.sources["system"]


def test_system_source_revision_from_platform():
    for variable in [
        "HEROKU_BUILD_COMMIT",
        "HEROKU_SLUG_COMMIT",
        "RENDER_GIT_COMMIT",
        "KAMAL_VERSION",
        "CONTAINER_VERSION",
    ]:
        os.environ[variable] = "abc123"
        config = Config()

        assert config.sources["system"]["revision"] == "abc123"
        assert config.option("revision") == "abc123"

        del os.environ[variable]


def test_system_source_revision_reads_variables_in_order():
    os.environ["RENDER_GIT_COMMIT"] = "from-render"
    os.environ["KAMAL_VERSION"] = "from-kamal"
    config = Config()

    assert config.option("revision") == "from-render"


def test_system_source_revision_ignores_empty_variables():
    os.environ["HEROKU_BUILD_COMMIT"] = ""
    os.environ["RENDER_GIT_COMMIT"] = "from-render"
    config = Config()

    assert config.option("revision") == "from-render"


def test_system_source_revision_is_overridden_by_app_revision():
    os.environ["RENDER_GIT_COMMIT"] = "from-render"
    os.environ["APP_REVISION"] = "from-app-revision"
    config = Config()

    assert config.option("revision") == "from-app-revision"


def test_environ_source():
    os.environ["APPSIGNAL_ACTIVE"] = "true"
    os.environ["APPSIGNAL_APP_ENV"] = "development"
    os.environ["APPSIGNAL_APP_NAME"] = "MyApp"
    os.environ["APPSIGNAL_BIND_ADDRESS"] = "0.0.0.0"
    os.environ["APPSIGNAL_CA_FILE_PATH"] = "/path/to/cacert.pem"
    os.environ["APPSIGNAL_CPU_COUNT"] = "1.5"
    os.environ["APPSIGNAL_DNS_SERVERS"] = "8.8.8.8,8.8.4.4"
    os.environ["APPSIGNAL_ENABLE_HOST_METRICS"] = "true"
    os.environ["APPSIGNAL_ENABLE_NGINX_METRICS"] = "false"
    os.environ["APPSIGNAL_ENABLE_STATSD"] = "false"
    os.environ["APPSIGNAL_FILES_WORLD_ACCESSIBLE"] = "true"
    os.environ["APPSIGNAL_FILTER_PARAMETERS"] = "password,secret"
    os.environ["APPSIGNAL_FILTER_SESSION_DATA"] = "key1,key2"
    os.environ["APPSIGNAL_HOSTNAME"] = "Test hostname"
    os.environ["APPSIGNAL_HOST_ROLE"] = "a role"
    os.environ["APPSIGNAL_HTTP_PROXY"] = "http://proxy.local:9999"
    os.environ["APPSIGNAL_IGNORE_ACTIONS"] = "action1,action2"
    os.environ["APPSIGNAL_IGNORE_ERRORS"] = "error1,error2"
    os.environ["APPSIGNAL_IGNORE_LOGS"] = "^log1,^log2"
    os.environ["APPSIGNAL_IGNORE_NAMESPACES"] = "namespace1,namespace2"
    os.environ["APPSIGNAL_LOG_LEVEL"] = "trace"
    os.environ["APPSIGNAL_LOG_PATH"] = "/path/to/log_dir"
    os.environ["APPSIGNAL_NGINX_PORT"] = "8080"
    os.environ["APPSIGNAL_OPENTELEMETRY_PORT"] = "9002"
    os.environ["APPSIGNAL_PUSH_API_KEY"] = "some-api-key"
    os.environ["APPSIGNAL_PUSH_API_ENDPOINT"] = "https://push.appsignal.com"
    os.environ["APPSIGNAL_REQUEST_HEADERS"] = "accept,x-custom-header"
    os.environ["APPSIGNAL_RUNNING_IN_CONTAINER"] = "true"
    os.environ["APPSIGNAL_SEND_ENVIRONMENT_METADATA"] = "true"
    os.environ["APPSIGNAL_SEND_PARAMS"] = "true"
    os.environ["APPSIGNAL_SEND_SESSION_DATA"] = "true"
    os.environ["APPSIGNAL_STATSD_PORT"] = "9001"
    os.environ["APPSIGNAL_WORKING_DIRECTORY_PATH"] = "/path/to/working/dir"
    os.environ["APP_REVISION"] = "abc123"

    config = Config()

    env_options = Options(
        active=True,
        bind_address="0.0.0.0",
        ca_file_path="/path/to/cacert.pem",
        cpu_count=1.5,
        dns_servers=["8.8.8.8", "8.8.4.4"],
        enable_host_metrics=True,
        enable_nginx_metrics=False,
        enable_statsd=False,
        endpoint="https://push.appsignal.com",
        environment="development",
        files_world_accessible=True,
        filter_parameters=["password", "secret"],
        filter_session_data=["key1", "key2"],
        hostname="Test hostname",
        host_role="a role",
        http_proxy="http://proxy.local:9999",
        ignore_actions=["action1", "action2"],
        ignore_errors=["error1", "error2"],
        ignore_logs=["^log1", "^log2"],
        ignore_namespaces=["namespace1", "namespace2"],
        log_level="trace",
        log_path="/path/to/log_dir",
        nginx_port="8080",
        opentelemetry_port="9002",
        name="MyApp",
        push_api_key="some-api-key",
        revision="abc123",
        request_headers=["accept", "x-custom-header"],
        running_in_container=True,
        send_environment_metadata=True,
        send_params=True,
        send_session_data=True,
        statsd_port="9001",
        working_directory_path="/path/to/working/dir",
    )
    assert config.sources["environment"] == env_options
    final_options = Options()
    final_options.update(config.sources["default"])
    final_options.update(config.sources["derived"])
    final_options.update(config.sources["system"])
    final_options.update(env_options)
    assert config.options == final_options


def test_environ_source_bool_is_unset():
    config = Config()

    assert config.sources["environment"].get("active") is None
    assert config.option("active") is None


def test_environ_source_bool_is_empty_string():
    os.environ["APPSIGNAL_ACTIVE"] = ""

    config = Config()

    assert config.sources["environment"].get("active") is None
    assert config.option("active") is None


def test_environ_source_bool_is_invalid():
    os.environ["APPSIGNAL_ACTIVE"] = "invalid"

    config = Config()

    assert config.sources["environment"].get("active") is None
    assert config.option("active") is None


def test_environ_source_disable_default_instrumentations_list():
    os.environ["APPSIGNAL_DISABLE_DEFAULT_INSTRUMENTATIONS"] = ",".join(
        ["celery", "not a real default instrumentation name"]
    )

    config = Config()

    assert config.sources["environment"]["disable_default_instrumentations"] == [
        "celery"
    ]
    assert config.options["disable_default_instrumentations"] == ["celery"]


def test_environ_source_disable_default_instrumentations_bool():
    for value, expected in [
        ("True", True),
        ("true", True),
        ("False", False),
        ("false", False),
    ]:
        os.environ["APPSIGNAL_DISABLE_DEFAULT_INSTRUMENTATIONS"] = value
        config = Config()
        assert config.options["disable_default_instrumentations"] is expected


def test_environment_source_reads_an_empty_variable_as_an_empty_list():
    os.environ["APPSIGNAL_RESPONSE_HEADERS"] = ""

    config = Config()

    assert config.option("response_headers") == []


def test_a_replacement_defaults_to_what_its_option_derives_to():
    # Deriving never runs for an option left at its default, so a replacement
    # has to default to what deriving from that default would give. Otherwise
    # an application reports one thing while its own default says another.
    defaults = cast(dict, Config.DEFAULT_CONFIG)

    for option, replacements in Config.DEPRECATED_COLLECTOR_OPTIONS.items():
        for replacement in replacements:
            assert defaults[replacement] == defaults[option]


def test_derived_source_is_empty_when_nothing_is_configured():
    config = Config()

    assert config.sources["derived"] == {}


def test_derived_source_is_empty_when_an_option_is_set_to_its_default():
    config = Config(Options(send_params=True))

    assert config.sources["derived"] == {}


def test_derives_the_filter_options_from_filter_parameters():
    config = Config(Options(filter_parameters=["password", "secret"]))

    assert config.sources["derived"] == Options(
        filter_request_payload=["password", "secret"],
        filter_function_parameters=["password", "secret"],
        filter_request_query_parameters=["password", "secret"],
    )
    assert config.option("filter_request_payload") == ["password", "secret"]
    assert config.option("filter_function_parameters") == ["password", "secret"]
    assert config.option("filter_request_query_parameters") == ["password", "secret"]


def test_derives_the_send_options_from_send_params():
    os.environ["APPSIGNAL_SEND_PARAMS"] = "false"

    config = Config()

    assert config.sources["derived"] == Options(
        send_request_payload=False,
        send_request_query_parameters=False,
        send_function_parameters=False,
    )
    assert config.option("send_request_payload") is False
    assert config.option("send_request_query_parameters") is False
    assert config.option("send_function_parameters") is False


def test_does_not_derive_an_option_the_initial_source_sets():
    config = Config(
        Options(
            filter_parameters=["password"],
            filter_request_payload=["token"],
        )
    )

    assert "filter_request_payload" not in config.sources["derived"]
    assert config.option("filter_request_payload") == ["token"]
    assert config.option("filter_function_parameters") == ["password"]


def test_does_not_derive_an_option_the_environment_source_sets():
    os.environ["APPSIGNAL_FILTER_PARAMETERS"] = "password"
    os.environ["APPSIGNAL_FILTER_FUNCTION_PARAMETERS"] = "token"

    config = Config()

    assert "filter_function_parameters" not in config.sources["derived"]
    assert config.option("filter_function_parameters") == ["token"]
    assert config.option("filter_request_payload") == ["password"]


def test_derives_an_option_set_to_an_empty_list():
    config = Config(Options(send_params=False, filter_request_payload=[]))

    assert config.option("filter_request_payload") == []
    assert config.option("send_request_payload") is False


def test_set_private_environ():
    cwdir = os.getcwd()
    config = Config(
        Options(
            active=True,
            app_path="/path/to/app",
            bind_address="0.0.0.0",
            ca_file_path="/path/to/cacert.pem",
            cpu_count=1.5,
            dns_servers=["8.8.8.8", "8.8.4.4"],
            enable_host_metrics=True,
            enable_nginx_metrics=False,
            enable_statsd=False,
            endpoint="https://push.appsignal.com",
            environment="development",
            files_world_accessible=True,
            filter_parameters=["password", "secret"],
            filter_session_data=["key1", "key2"],
            hostname="Test hostname",
            host_role="a role",
            http_proxy="http://proxy.local:9999",
            ignore_actions=["action1", "action2"],
            ignore_errors=["error1", "error2"],
            ignore_namespaces=["namespace1", "namespace2"],
            log_level="trace",
            log_path=cwdir,
            nginx_port=8080,
            opentelemetry_port=9002,
            name="MyApp",
            platform="heroku",
            push_api_key="some-api-key",
            revision="abc123",
            running_in_container=True,
            send_environment_metadata=True,
            send_params=True,
            send_session_data=True,
            statsd_port=9001,
            working_directory_path="/path/to/working/dir",
        )
    )

    config.set_private_environ()

    assert os.environ["_APPSIGNAL_ACTIVE"] == "true"
    assert os.environ["_APPSIGNAL_APP_ENV"] == "development"
    assert os.environ["_APPSIGNAL_APP_NAME"] == "MyApp"
    assert os.environ["_APPSIGNAL_APP_PATH"] == "/path/to/app"
    assert os.environ["_APPSIGNAL_BIND_ADDRESS"] == "0.0.0.0"
    assert os.environ["_APPSIGNAL_CA_FILE_PATH"] == "/path/to/cacert.pem"
    assert os.environ["_APPSIGNAL_CPU_COUNT"] == "1.5"
    assert os.environ["_APPSIGNAL_DNS_SERVERS"] == "8.8.8.8,8.8.4.4"
    assert os.environ["_APPSIGNAL_ENABLE_HOST_METRICS"] == "true"
    assert os.environ["_APPSIGNAL_ENABLE_NGINX_METRICS"] == "false"
    assert os.environ["_APPSIGNAL_ENABLE_STATSD"] == "false"
    assert os.environ["_APPSIGNAL_FILES_WORLD_ACCESSIBLE"] == "true"
    assert os.environ["_APPSIGNAL_FILTER_PARAMETERS"] == "password,secret"
    assert os.environ["_APPSIGNAL_FILTER_SESSION_DATA"] == "key1,key2"
    assert os.environ["_APPSIGNAL_HOSTNAME"] == "Test hostname"
    assert os.environ["_APPSIGNAL_PLATFORM"] == "heroku"
    assert os.environ["_APPSIGNAL_HOST_ROLE"] == "a role"
    assert os.environ["_APPSIGNAL_HTTP_PROXY"] == "http://proxy.local:9999"
    assert os.environ["_APPSIGNAL_IGNORE_ACTIONS"] == "action1,action2"
    assert os.environ["_APPSIGNAL_IGNORE_ERRORS"] == "error1,error2"
    assert os.environ["_APPSIGNAL_IGNORE_NAMESPACES"] == "namespace1,namespace2"
    assert os.environ["_APPSIGNAL_LOG_LEVEL"] == "trace"
    assert os.environ["_APPSIGNAL_LOG_FILE_PATH"] == f"{cwdir}/appsignal.log"
    assert os.environ["_APPSIGNAL_NGINX_PORT"] == "8080"
    assert os.environ["_APPSIGNAL_OPENTELEMETRY_PORT"] == "9002"
    assert os.environ["_APPSIGNAL_PUSH_API_KEY"] == "some-api-key"
    assert os.environ["_APPSIGNAL_PUSH_API_ENDPOINT"] == "https://push.appsignal.com"
    assert (
        os.environ["_APPSIGNAL_LANGUAGE_INTEGRATION_VERSION"] == f"python-{__version__}"
    )
    assert os.environ["_APPSIGNAL_RUNNING_IN_CONTAINER"] == "true"
    assert os.environ["_APPSIGNAL_SEND_ENVIRONMENT_METADATA"] == "true"
    assert os.environ["_APPSIGNAL_SEND_PARAMS"] == "true"
    assert os.environ["_APPSIGNAL_SEND_SESSION_DATA"] == "true"
    assert os.environ["_APPSIGNAL_STATSD_PORT"] == "9001"
    assert os.environ["_APPSIGNAL_WORKING_DIRECTORY_PATH"] == "/path/to/working/dir"
    assert os.environ["_APP_REVISION"] == "abc123"


def test_opentelemetry_resource_identifies_the_process():
    from appsignal.opentelemetry import _resource

    resource = _resource(Config())

    instance_id = str(resource.attributes["service.instance.id"])

    assert UUID(instance_id).version == 4
    assert resource.attributes["process.pid"] == os.getpid()


# Every provider re-runs the resource detectors after a fork, so a forked
# worker reports under an identity of its own rather than the one its parent
# started with.
#
# Forking is what this asserts, so the warning Python raises about forking a
# process that has threads is expected here.
@pytest.mark.filterwarnings("ignore:This process .* is multi-threaded")
def test_opentelemetry_resource_identifies_a_forked_process():
    from appsignal.opentelemetry import _resource

    resource = _resource(Config())
    providers = [
        TracerProvider(resource=resource),
        MeterProvider(resource=resource),
        LoggerProvider(resource=resource),
    ]

    # The meter provider keeps its resource on its config rather than on
    # itself, unlike the other two.
    def identity(provider: Any) -> str:
        sdk_config = getattr(provider, "_sdk_config", None)
        attributes = (
            sdk_config.resource if sdk_config else provider.resource
        ).attributes
        return f"{attributes['service.instance.id']} {attributes['process.pid']}"

    def identities() -> list[str]:
        return [identity(provider) for provider in providers]

    parent = identities()
    read, write = os.pipe()

    if os.fork() == 0:  # pragma: no cover
        os.close(read)
        os.write(write, "\n".join(identities()).encode())
        os._exit(0)

    os.close(write)
    # Read with a timeout. A child that forked while another thread held a
    # lock can deadlock, and waiting for it forever would hang the test run
    # rather than fail it.
    readable, _, _ = select.select([read], [], [], 30)
    assert readable, "the forked process wrote nothing"
    with os.fdopen(read) as pipe:
        child = pipe.read().split("\n")
    os.wait()

    # Every provider reports the same identity, and the child's is its own.
    assert len(set(parent)) == 1
    assert len(set(child)) == 1
    assert child[0] != parent[0]

    child_instance_id, child_pid = child[0].split(" ")

    assert UUID(child_instance_id).version == 4
    assert child_pid != str(os.getpid())


def test_opentelemetry_resource():

    from appsignal.opentelemetry import _resource

    config = Config(
        Options(
            name="TestApp",
            environment="test",
            push_api_key="test-key",
            revision="abc123",
            app_path="/path/to/app",
            platform="heroku",
            service_name="test-service",
            hostname="test-host",
            filter_attributes=["password", "secret"],
            filter_function_parameters=["param1"],
            filter_request_query_parameters=["query1"],
            filter_request_payload=["payload1"],
            filter_session_data=["session1"],
            ignore_actions=["action1", "action2"],
            ignore_errors=["error1"],
            ignore_logs=["^log1"],
            ignore_namespaces=["namespace1"],
            response_headers=["x-response"],
            request_headers=["x-request"],
            send_function_parameters=True,
            send_request_query_parameters=True,
            send_request_payload=True,
            send_session_data=True,
        )
    )

    resource = _resource(config)

    # Test required attributes
    assert resource.attributes["appsignal.config.name"] == "TestApp"
    assert resource.attributes["appsignal.config.environment"] == "test"
    assert resource.attributes["appsignal.config.push_api_key"] == "test-key"
    assert resource.attributes["appsignal.config.revision"] == "abc123"
    assert resource.attributes["appsignal.config.app_path"] == "/path/to/app"
    assert resource.attributes["appsignal.config.platform"] == "heroku"
    assert (
        resource.attributes["appsignal.config.language_integration"]
        == f"python-{__version__}"
    )
    assert resource.attributes["service.name"] == "test-service"
    assert resource.attributes["host.name"] == "test-host"

    # Test filter attributes
    assert resource.attributes["appsignal.config.filter_attributes"] == (
        "password",
        "secret",
    )
    assert resource.attributes["appsignal.config.filter_function_parameters"] == (
        "param1",
    )
    assert resource.attributes["appsignal.config.filter_request_query_parameters"] == (
        "query1",
    )
    assert resource.attributes["appsignal.config.filter_request_payload"] == (
        "payload1",
    )
    assert resource.attributes["appsignal.config.filter_request_session_data"] == (
        "session1",
    )

    # Test ignore attributes
    assert resource.attributes["appsignal.config.ignore_actions"] == (
        "action1",
        "action2",
    )
    assert resource.attributes["appsignal.config.ignore_errors"] == ("error1",)
    assert resource.attributes["appsignal.config.ignore_logs"] == ("^log1",)
    assert resource.attributes["appsignal.config.ignore_namespaces"] == ("namespace1",)

    # Test header attributes
    assert resource.attributes["appsignal.config.response_headers"] == ("x-response",)
    assert resource.attributes["appsignal.config.request_headers"] == ("x-request",)

    # Test send attributes
    assert resource.attributes["appsignal.config.send_function_parameters"] is True
    assert resource.attributes["appsignal.config.send_request_query_parameters"] is True
    assert resource.attributes["appsignal.config.send_request_payload"] is True
    assert resource.attributes["appsignal.config.send_request_session_data"] is True


def test_opentelemetry_resource_with_defaults():
    from appsignal.opentelemetry import _resource

    # Test with minimal config to check default values
    config = Config(Options())
    resource = _resource(config)

    # Test default values
    assert resource.attributes["appsignal.config.revision"] == "unknown"
    assert resource.attributes["service.name"] == "app"
    assert (
        resource.attributes["appsignal.config.language_integration"]
        == f"python-{__version__}"
    )

    # Test that None values are excluded
    assert "appsignal.config.name" not in resource.attributes
    assert "appsignal.config.push_api_key" not in resource.attributes


def test_opentelemetry_resource_with_none_values():
    from appsignal.opentelemetry import _resource

    config = Config(Options(revision=None, service_name=None, hostname=None))
    resource = _resource(config)

    assert resource.attributes["appsignal.config.revision"] == "unknown"
    assert resource.attributes["service.name"] == "app"
    assert resource.attributes["host.name"] == socket.gethostname()


def test_set_private_environ_valid_log_path():
    cwdir = os.getcwd()
    config = Config(Options(log_path=cwdir))
    config.set_private_environ()

    assert os.environ["_APPSIGNAL_LOG_FILE_PATH"] == f"{cwdir}/appsignal.log"


def test_set_private_environ_remove_filename_from_log_path():
    cwdir = os.getcwd()
    log_path = os.path.join(cwdir, "test.log")
    config = Config(Options(log_path=log_path))
    config.set_private_environ()

    assert os.environ["_APPSIGNAL_LOG_FILE_PATH"] == f"{cwdir}/appsignal.log"


def test_set_private_environ_invalid_log_path():
    config = Config(Options(log_path="/i_dont_exist"))
    config.set_private_environ()

    assert os.environ["_APPSIGNAL_LOG_FILE_PATH"] == "/tmp/appsignal.log"


def test_set_private_environ_str_is_none():
    config = Config(Options(statsd_port=None, host_role=None))

    config.set_private_environ()

    assert os.environ.get("_APPSIGNAL_STATSD_PORT") is None
    assert os.environ.get("_APPSIGNAL_HOST_ROLE") is None


def test_set_private_environ_http_proxy_from_the_proxy_variable(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://variable.example:3128")
    config = Config()

    config.set_private_environ()

    assert os.environ["_APPSIGNAL_HTTP_PROXY"] == "http://variable.example:3128"


def test_set_private_environ_http_proxy_from_the_option_over_the_variable(
    monkeypatch,
):
    monkeypatch.setenv("HTTPS_PROXY", "http://variable.example:3128")
    config = Config(Options(http_proxy="http://option.example:3128"))

    config.set_private_environ()

    assert os.environ["_APPSIGNAL_HTTP_PROXY"] == "http://option.example:3128"


def test_set_private_environ_http_proxy_without_a_proxy():
    config = Config()

    config.set_private_environ()

    assert os.environ.get("_APPSIGNAL_HTTP_PROXY") is None


def test_set_private_environ_bool_is_none():
    config = Config(Options(active=None))

    config.set_private_environ()

    assert os.environ.get("_APPSIGNAL_ACTIVE") is None


def test_set_private_environ_list_is_none():
    config = Config(Options(dns_servers=None))

    config.set_private_environ()

    assert os.environ.get("_APPSIGNAL_DNS_SERVERS") is None


def test_is_active_valid_push_api_key():
    config = Config(Options(active=False, push_api_key="abc"))
    assert config.is_active() is False

    config = Config(Options(active=True, push_api_key="abc"))
    assert config.is_active() is True


def test_is_active_invalid_push_api_key():
    config = Config(Options(active=True, push_api_key=None))
    assert config.is_active() is False

    config = Config(Options(active=True, push_api_key=""))
    assert config.is_active() is False

    config = Config(Options(active=True, push_api_key="  "))
    assert config.is_active() is False


def test_warn_no_warnings_when_using_default_values(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    # Using collector with default values should not emit warnings
    config = Config(Options(collector_endpoint="http://localhost:4318"))
    config.warn()

    assert mock_warning.call_count == 0

    # Using agent with default values should not emit warnings
    config = Config(Options())
    config.warn()

    assert mock_warning.call_count == 0


def test_warn_no_warnings_for_options_the_agent_still_uses(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    # The agent runs when a collector is used too, so the options that
    # configure the rest of what it does still apply.
    config = Config(
        Options(
            collector_endpoint="http://localhost:4318",
            bind_address="0.0.0.0",
            cpu_count=2.0,
            dns_servers=["8.8.8.8"],
            enable_host_metrics=False,
            enable_nginx_metrics=True,
            enable_statsd=True,
            files_world_accessible=False,
            host_role="web",
            nginx_port="8080",
            running_in_container=True,
            send_environment_metadata=False,
            working_directory_path="/app",
            statsd_port="8125",
        )
    )
    config.warn()

    assert mock_warning.call_count == 0


def test_warn_all_agent_exclusive_options(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")
    mock_info = mocker.patch("appsignal.internal_logger.info")

    def config_builder() -> Config:
        return Config(
            Options(
                collector_endpoint="http://localhost:4318",
                opentelemetry_port="9999",
            )
        )

    initial_config = config_builder()
    # Build a config object where all the given options
    # come from the environment
    environment_config = config_builder()
    environment_config.sources["environment"] = environment_config.sources["initial"]
    environment_config.sources["initial"] = {}

    for config in [initial_config, environment_config]:
        mock_warning.reset_mock()
        mock_info.reset_mock()

        config.warn()

        warning_messages = [call.args[0] for call in mock_warning.call_args_list]

        agent_exclusive_options = [
            "opentelemetry_port",
        ]

        for option in agent_exclusive_options:
            assert any(
                f"'{option}' configuration option is only used by the agent"
                " for trace data" in msg
                for msg in warning_messages
            ), f"Expected warning for '{option}' not found"

        # Info log about using the agent should only be emitted once
        mock_info.assert_called_once_with(
            "To use the agent for trace data, unset the 'collector_endpoint'"
            " configuration option."
        )


def test_warn_all_collector_exclusive_options(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")
    mock_info = mocker.patch("appsignal.internal_logger.info")

    def config_builder() -> Config:
        return Config(
            Options(
                filter_attributes=["attr1"],
                filter_function_parameters=["param1"],
                filter_request_payload=["payload1"],
                filter_request_query_parameters=["query1"],
                ignore_logs=["^log1"],
                response_headers=["x-response"],
                send_function_parameters=False,
                send_request_payload=False,
                send_request_query_parameters=False,
                service_name="my-service",
            )
        )

    initial_config = config_builder()
    # Build a config object where all the given options
    # come from the environment
    environment_config = config_builder()
    environment_config.sources["environment"] = environment_config.sources["initial"]
    environment_config.sources["initial"] = {}

    for config in [initial_config, environment_config]:
        mock_warning.reset_mock()
        mock_info.reset_mock()

        config.warn()

        warning_messages = [call.args[0] for call in mock_warning.call_args_list]

        collector_exclusive_options = [
            "filter_attributes",
            "filter_function_parameters",
            "filter_request_payload",
            "filter_request_query_parameters",
            "ignore_logs",
            "response_headers",
            "send_function_parameters",
            "send_request_payload",
            "send_request_query_parameters",
            "service_name",
        ]

        for option in collector_exclusive_options:
            assert any(
                f"'{option}' configuration option is only used by the collector" in msg
                for msg in warning_messages
            ), f"Expected warning for '{option}' not found"

        # Info log about using the collector should only be emitted once
        mock_info.assert_called_once_with(
            "To use the collector, set the 'collector_endpoint' configuration option."
        )


def test_warn_filter_parameters_is_deprecated(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(
        Options(
            collector_endpoint="http://localhost:4318",
            filter_parameters=["password"],
        )
    )

    config.warn()

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert warning_messages == [
        "The collector is in use. The 'filter_parameters' configuration option"
        " is deprecated in collector mode. It is replaced by"
        " 'filter_request_payload', 'filter_function_parameters' and"
        " 'filter_request_query_parameters'. Set these options to keep"
        " reporting what this application reports now:"
        "\n  filter_request_payload: ['password']"
        "\n  filter_function_parameters: ['password']"
        "\n  filter_request_query_parameters: ['password']"
    ]


def test_warn_send_params_is_deprecated(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(
        Options(
            collector_endpoint="http://localhost:4318",
            send_params=False,
        )
    )

    config.warn()

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert warning_messages == [
        "The collector is in use. The 'send_params' configuration option is"
        " deprecated in collector mode. It is replaced by"
        " 'send_request_payload', 'send_request_query_parameters' and"
        " 'send_function_parameters'. Set these options to keep reporting what"
        " this application reports now:"
        "\n  send_request_payload: False"
        "\n  send_request_query_parameters: False"
        "\n  send_function_parameters: False"
    ]


def test_warn_deprecated_option_without_derived_values(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(
        Options(
            collector_endpoint="http://localhost:4318",
            send_params=False,
            send_request_payload=True,
            send_request_query_parameters=True,
            send_function_parameters=True,
        )
    )

    config.warn()

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert warning_messages == [
        "The collector is in use. The 'send_params' configuration option is"
        " deprecated in collector mode. It is replaced by"
        " 'send_request_payload', 'send_request_query_parameters' and"
        " 'send_function_parameters'."
    ]


def test_warn_opentelemetry_port_emits_specific_advice(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(
        Options(
            collector_endpoint="http://localhost:4318",
            opentelemetry_port="9999",
        )
    )

    config.warn()

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert any(
        "Set the collector's OpenTelemetry port as part of the"
        " 'collector_endpoint' configuration option." in msg
        for msg in warning_messages
    ), "Expected specific advice for 'opentelemetry_port' not found"


def test_warn_no_warnings_for_options_appsignal_derived(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(Options(filter_parameters=["password"], send_params=False))
    config.warn()

    assert mock_warning.call_count == 0


def test_warn_collector_filter_options_emit_use_filter_parameters_advice(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(
        Options(
            filter_attributes=["attr1"],
            filter_function_parameters=["param1"],
            filter_request_payload=["payload1"],
            filter_request_query_parameters=["query1"],
        )
    )

    config.warn()

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert warning_messages.count("Use the 'filter_parameters' option instead.") == 3


def test_warn_collector_send_options_emit_use_send_params_advice(mocker):
    mock_warning = mocker.patch("appsignal.internal_logger.warning")

    config = Config(
        Options(
            send_function_parameters=False,
            send_request_payload=False,
            send_request_query_parameters=False,
        )
    )

    config.warn()

    warning_messages = [call.args[0] for call in mock_warning.call_args_list]

    assert warning_messages.count("Use the 'send_params' option instead.") == 3


def test_proxy_for_without_a_proxy():
    assert Config().proxy_for("https://push.appsignal.com") is None


def test_proxy_for_with_the_option(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://variable.example:3128")
    config = Config(Options(http_proxy="http://option.example:3128"))

    assert config.proxy_for("https://push.appsignal.com") == (
        "http://option.example:3128"
    )


def test_proxy_for_with_the_variable_for_the_scheme(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://http.example:3128")
    monkeypatch.setenv("HTTPS_PROXY", "http://https.example:3128")
    config = Config()

    assert config.proxy_for("http://collector.example") == "http://http.example:3128"
    assert config.proxy_for("https://push.appsignal.com") == (
        "http://https.example:3128"
    )


def test_proxy_for_with_a_variable_for_another_scheme(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://http.example:3128")

    assert Config().proxy_for("https://push.appsignal.com") is None


def test_proxy_for_with_a_lowercase_variable(monkeypatch):
    monkeypatch.setenv("https_proxy", "http://https.example:3128")

    assert Config().proxy_for("https://push.appsignal.com") == (
        "http://https.example:3128"
    )


def test_proxy_for_ignores_no_proxy(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://https.example:3128")
    monkeypatch.setenv("NO_PROXY", "push.appsignal.com")

    assert Config().proxy_for("https://push.appsignal.com") == (
        "http://https.example:3128"
    )
