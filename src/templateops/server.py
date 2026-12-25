"""TemplateOps MCP server. The only runtime transport is stdio."""

import argparse
import json
from typing import Any

from mcp import MCPError, types
from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from .errors import TemplateError
from .provider import MockProvider
from .validation import (
    CHANGE_INPUT,
    DRAFT_INPUT,
    FILTER_INPUT,
    parse_input,
    validate_change,
    validate_draft,
)

_OUTPUT = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "data": {"type": "object"},
        "error": {"type": "object"},
    },
    "required": ["ok"],
    "oneOf": [{"required": ["data"]}, {"required": ["error"]}],
}


class TemplateServer(MCPServer):
    """Validate raw arguments before the SDK can coerce values or drop unknown keys."""

    def __init__(self, provider: MockProvider):
        super().__init__("TemplateOps", log_level="WARNING")
        self.provider = provider

    async def list_tools(self) -> list[types.Tool]:
        return [
            types.Tool(
                name="list_templates",
                description="List simulated templates matching every supplied filter.",
                input_schema=FILTER_INPUT.json_schema(),
                output_schema=_OUTPUT,
            ),
            types.Tool(
                name="validate_template",
                description="Check the fields and numbered placeholders without saving.",
                input_schema=DRAFT_INPUT.json_schema(),
                output_schema=_OUTPUT,
            ),
            types.Tool(
                name="prepare_template_change",
                description=(
                    "Preview a create or update with operation and template. An update also "
                    "requires template_id. After explicit approval, submit only the preview's "
                    "change_id and confirm=true to apply that exact change."
                ),
                input_schema=CHANGE_INPUT.json_schema(),
                output_schema=_OUTPUT,
            ),
        ]

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Context | None = None
    ) -> types.CallToolResult:
        try:
            payload = {"ok": True, "data": self._dispatch(name, arguments)}
        except TemplateError as exc:
            payload = exc.response()
        except MCPError:
            raise
        except Exception:
            # Unexpected faults must never send exception details to a client.
            raise MCPError(code=types.INTERNAL_ERROR, message="Internal tool failure.") from None
        return types.CallToolResult(
            content=[types.TextContent(text=json.dumps(payload, ensure_ascii=False))],
            structured_content=payload,
        )

    def _dispatch(self, name: str, arguments: dict) -> dict:
        if name == "list_templates":
            filters = parse_input(FILTER_INPUT, arguments)
            templates = self.provider.list_templates(**filters.model_dump())
            return {"count": len(templates), "templates": [t.model_dump() for t in templates]}

        if name == "validate_template":
            validate_draft(arguments)
            return {"valid": True}

        if name == "prepare_template_change":
            request = validate_change(arguments)
            if request.get("confirm"):
                template = self.provider.confirm(request["change_id"])
                return {"dry_run": False, "template": template.model_dump()}
            return self.provider.preview(
                request["operation"], request["template"], request.get("template_id")
            ).model_dump()

        raise MCPError(code=types.INVALID_PARAMS, message="Unknown tool.")


def build_server(provider: MockProvider | None = None) -> TemplateServer:
    return TemplateServer(provider if provider is not None else MockProvider())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unavailable", action="store_true", help="Simulate provider failures")
    args = parser.parse_args()
    build_server(MockProvider(unavailable=args.unavailable)).run(transport="stdio")


if __name__ == "__main__":
    main()
