"""Exercise tool argument handling through the SDK's in-process transport."""

import pytest
from jsonschema import Draft202012Validator
from mcp import Client

from templateops.server import build_server

pytestmark = pytest.mark.anyio
CHANGE = "prepare_template_change"


@pytest.fixture
async def client():
    async with Client(build_server(), read_timeout_seconds=5) as session:
        yield session


@pytest.mark.parametrize(
    "arguments",
    [
        {"confirm": "true"},
        {"confirm": 1},
        {"confirm": True, "template": {"body": "substitute"}},
        {"confirm": True, "unexpected": "extra"},
        {"confirm": False},
        {},
    ],
)
async def test_reject_non_boolean_or_mixed_confirmation(client, draft, arguments):
    before = (await client.call_tool("list_templates")).structured_content
    preview = await client.call_tool(CHANGE, {"operation": "create", "template": draft})
    token = preview.structured_content["data"]["change_id"]
    result = await client.call_tool(CHANGE, {"change_id": token, **arguments})
    # The SDK can reject malformed arguments before dispatch to the tool.
    assert result.is_error or result.structured_content["ok"] is False
    if not arguments:
        assert result.structured_content["error"]["code"] == "CONFIRMATION_REQUIRED"
    assert (await client.call_tool("list_templates")).structured_content == before


@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        ({"confirm": True}, "CONFIRMATION_REQUIRED"),
        ({"confirm": True, "change_id": "unknown"}, "INVALID_CHANGE_ID"),
        ({"operation": "create", "template_id": "tpl_001"}, "VALIDATION_ERROR"),
        ({"operation": "update"}, "VALIDATION_ERROR"),
    ],
)
async def test_invalid_change_request(client, draft, arguments, code):
    if "operation" in arguments:
        arguments = {**arguments, "template": draft}
    result = await client.call_tool(CHANGE, arguments)
    assert result.structured_content["ok"] is False
    assert result.structured_content["error"]["code"] == code


async def test_validation_errors_do_not_echo_user_data(client, draft):
    marker = "PRIVATE_INPUT"
    draft["body"] = marker + " {{1}} {{3}}"
    for tool, arguments in [
        ("validate_template", draft),
        (CHANGE, {"operation": "create", "template": draft}),
    ]:
        result = await client.call_tool(tool, arguments)
        assert marker not in result.model_dump_json()
        assert "Traceback" not in result.model_dump_json()
        assert result.structured_content["ok"] is False
        error = result.structured_content["error"]
        assert error["code"] == "VALIDATION_ERROR"
        assert any(issue["code"] == "PLACEHOLDER_GAP" for issue in error["issues"])


async def test_missing_body_yields_field_issue(client, draft):
    del draft["body"]
    result = await client.call_tool("validate_template", draft)
    error = result.structured_content["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(issue["field"] == "body" for issue in error["issues"])


@pytest.mark.parametrize(
    ("key", "value"), [("status", "APPROVED"), ("PRIVATE_KEY", "PRIVATE_VALUE")]
)
async def test_untrusted_draft_keys_are_redacted(client, draft, key, value):
    draft[key] = value
    for tool, arguments, path in [
        ("validate_template", draft, "arguments"),
        (CHANGE, {"operation": "create", "template": draft}, "template"),
    ]:
        result = await client.call_tool(tool, arguments)
        assert result.structured_content["ok"] is False
        error = result.structured_content["error"]
        assert error["code"] == "VALIDATION_ERROR"
        assert [(i["field"], i["code"]) for i in error["issues"]] == [(path, "EXTRA_FORBIDDEN")]
        serialized = result.model_dump_json()
        assert key not in serialized and value not in serialized


@pytest.fixture
async def change_schema(client):
    tools = (await client.list_tools()).tools
    schema = next(tool.input_schema for tool in tools if tool.name == CHANGE)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@pytest.mark.parametrize("operation", ["create", "update"])
@pytest.mark.parametrize("mode", ["omitted", "explicit_false", "client_defaults"])
async def test_change_request_shapes(client, draft, change_schema, operation, mode):
    preview = {"operation": operation, "template": draft}
    if operation == "update":
        preview["template_id"] = "tpl_001"
    if mode == "explicit_false":
        preview["confirm"] = False

    # Some clients populate all top-level defaults exposed during discovery.
    defaults = {}
    if mode == "client_defaults":
        properties = change_schema.schema.get("properties", {})
        defaults = {k: v["default"] for k, v in properties.items() if "default" in v}
    request = defaults | preview
    assert change_schema.is_valid(request)
    result = (await client.call_tool(CHANGE, request)).structured_content
    assert result["ok"] is True and result["data"]["dry_run"] is True

    commit = defaults | {"change_id": result["data"]["change_id"], "confirm": True}
    assert change_schema.is_valid(commit)
    applied = (await client.call_tool(CHANGE, commit)).structured_content
    assert applied["ok"] is True and applied["data"]["dry_run"] is False
    assert applied["data"]["template"] == result["data"]["after"]


async def test_invalid_shapes_rejected_by_schema_and_runtime(client, draft, change_schema):
    create = {"operation": "create", "template": draft}
    preview = (await client.call_tool(CHANGE, create)).structured_content["data"]
    commit = {"change_id": preview["change_id"], "confirm": True}
    for request in [
        {},
        {"operation": "create"},
        {"operation": "update", "template": draft},
        create | {"template_id": "tpl_001"},
        create | {"template_id": None},
        create | {"change_id": None},
        create | {"confirm": True},
        create | {"confirm": 0},
        create | {"confirm": "false"},
        create | {"template": []},
        commit | create,
        commit | {"template": None, "template_id": None, "operation": None},
        commit | {"change_id": 1},
        commit | {"unexpected": True},
        commit | {"confirm": 1},
        commit | {"confirm": "true"},
        commit | {"confirm": False},
        {"change_id": preview["change_id"]},
        {"confirm": True},
    ]:
        assert not change_schema.is_valid(request), request
        result = await client.call_tool(CHANGE, request)
        assert result.structured_content["ok"] is False, request

    # Rejected calls must not consume or apply the valid preview.
    result = await client.call_tool(CHANGE, commit)
    assert result.structured_content["data"]["template"] == preview["after"]
