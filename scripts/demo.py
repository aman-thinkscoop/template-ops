"""Run a local TemplateOps session with the official MCP stdio client."""

import argparse
import asyncio
import sys

from mcp import Client, StdioServerParameters

LIST = "list_templates"
VALIDATE = "validate_template"
CHANGE = "prepare_template_change"


async def call(client: Client, tool: str, arguments: dict, *, expect: str | None = None) -> dict:
    """Stop the demo if a tool returns an unexpected result."""
    result = await client.call_tool(tool, arguments)
    payload = result.structured_content
    if result.is_error or not isinstance(payload, dict):
        raise RuntimeError(f"{tool} did not return a structured result")
    if expect is not None and payload.get("ok") is False:
        error = payload["error"]
        if error["code"] == expect:
            return error
    elif expect is None and payload.get("ok") is True:
        return payload["data"]
    raise RuntimeError(f"Unexpected {tool} result. Expected {expect or 'success'}.")


def approved() -> bool:
    try:
        choice = input("Type APPLY to save this simulated update, or press Enter to cancel. ")
    except EOFError:
        return False
    return choice == "APPLY"


async def show_update(client: Client, interactive: bool) -> None:
    initial = await call(client, LIST, {})
    filters = {"category": "UTILITY", "language": "en_US", "status": "APPROVED"}
    [target] = (await call(client, LIST, filters))["templates"]
    print(f"Found {initial['count']} templates. Selected {target['name']} ({target['id']}).")

    draft = {key: target[key] for key in ("name", "category", "language")}
    invalid = {**draft, "body": "Thanks {{1}}! We received order {{3}}."}
    error = await call(client, VALIDATE, invalid, expect="VALIDATION_ERROR")
    print(f"Rejected draft — {error['issues'][0]['message']}")
    draft["body"] = "Thanks {{1}}! We received order {{2}}."
    await call(client, VALIDATE, draft)
    await call(
        client, CHANGE, {"operation": "create", "template": draft}, expect="DUPLICATE_TEMPLATE"
    )
    print("The corrected draft is valid. A matching template already exists.")
    print("Update preview")

    request = {"operation": "update", "template_id": target["id"], "template": draft}
    preview = await call(client, CHANGE, request)
    if (
        not preview["dry_run"]
        or preview["before"] != target
        or await call(client, LIST, {}) != initial
    ):
        raise RuntimeError("The preview did not preserve the original templates.")
    for key in ("before", "after"):
        item = preview[key]
        print(f"  {key.title():6}  {item['status']:8}  {item['body']}")
    if not interactive or not await asyncio.to_thread(approved):
        print("Preview only. No templates changed.")
        return

    confirmation = {"change_id": preview["change_id"], "confirm": True}
    saved = await call(client, CHANGE, confirmation)
    current = await call(client, LIST, {**filters, "status": "PENDING"})
    if saved["template"] != preview["after"] or saved["template"] not in current["templates"]:
        raise RuntimeError("Saved template differs from the preview.")
    print("Saved the previewed update as PENDING in this process.")
    await call(client, CHANGE, confirmation, expect="INVALID_CHANGE_ID")
    print("Replay rejected. The change ID was single-use.")


async def demo(*, interactive: bool, unavailable: bool) -> None:
    args = ["-m", "templateops.server"]
    if unavailable:
        args.append("--unavailable")
    server = StdioServerParameters(command=sys.executable, args=args)
    async with Client(server, read_timeout_seconds=10) as client:
        tools = (await client.list_tools()).tools
        if sorted(tool.name for tool in tools) != sorted((LIST, VALIDATE, CHANGE)):
            raise RuntimeError("Unexpected MCP tools.")
        print("TemplateOps • local simulation over stdio")
        if unavailable:
            error = await call(client, LIST, {}, expect="PROVIDER_UNAVAILABLE")
            print(f"Expected outage — {error['code']}. No templates changed.")
        else:
            await show_update(client, interactive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--interactive", action="store_true", help="Offer to apply the preview")
    mode.add_argument("--unavailable", action="store_true", help="Show a provider outage")
    options = parser.parse_args()
    asyncio.run(demo(interactive=options.interactive, unavailable=options.unavailable))
