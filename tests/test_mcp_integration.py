"""End-to-end tests use the same interpreter and package as pytest, over real stdio."""

import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

import templateops

pytestmark = pytest.mark.anyio
CHANGE = "prepare_template_change"


def stdio_client(*flags: str) -> Client:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "templateops.server", *flags],
        env={"PYTHONPATH": str(Path(templateops.__file__).resolve().parents[1])},
    )
    return Client(params, read_timeout_seconds=10)


async def success(client: Client, tool: str, **arguments) -> dict:
    result = await client.call_tool(tool, arguments)
    assert not result.is_error
    assert result.structured_content["ok"] is True
    return result.structured_content["data"]


async def test_discovery_validation_and_changes(draft):
    async with stdio_client() as client:
        tools = (await client.list_tools()).tools
        assert sorted(tool.name for tool in tools) == [
            "list_templates",
            CHANGE,
            "validate_template",
        ]
        assert (await success(client, "validate_template", **draft))["valid"] is True
        before = await success(client, "list_templates")
        assert before["count"] == 6
        preview = await success(client, CHANGE, operation="create", template=draft)
        assert preview["before"] is None and preview["dry_run"] is True
        assert preview["confirmation_required"] is True
        assert await success(client, "list_templates") == before
        commit = {"change_id": preview["change_id"], "confirm": True}
        created = await success(client, CHANGE, **commit)
        assert created["dry_run"] is False and created["template"] == preview["after"]
        replay = await client.call_tool(CHANGE, commit)
        assert replay.structured_content["error"]["code"] == "INVALID_CHANGE_ID"

        draft["body"] = "Updated {{1}}"
        target = created["template"]["id"]
        update = await success(
            client, CHANGE, operation="update", template=draft, template_id=target
        )
        assert update["before"] == created["template"]
        await success(client, CHANGE, change_id=update["change_id"], confirm=True)
        filtered = await success(
            client, "list_templates", status="PENDING", language="en_US", category="UTILITY"
        )
        assert filtered == {"count": 1, "templates": [update["after"]]}
        assert update["after"]["body"] == draft["body"]


async def test_unavailable_server_returns_structured_error():
    async with stdio_client("--unavailable") as client:
        result = await client.call_tool("list_templates")
        assert result.structured_content["ok"] is False
        assert result.structured_content["error"]["code"] == "PROVIDER_UNAVAILABLE"
        assert "Traceback" not in result.model_dump_json()
