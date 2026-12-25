"""Strict tool inputs and bounded checks for numbered template placeholders."""

import re
from typing import Annotated, TypedDict

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, with_config

from .errors import Issue, TemplateError
from .models import Category, Language, Operation, Status, TemplateDraft

_PLACEHOLDER = re.compile(r"\{\{([1-9][0-9]*)\}\}")


class Filters(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    category: Category | None = None
    language: Language | None = None
    status: Status | None = None


type Identifier = Annotated[str, Field(max_length=128, pattern=r"\S")]

# A false property schema forbids the key entirely. Previews may omit confirm.
_PREVIEW = {"confirm": {"const": False}, "change_id": False}
_CHANGE_FORMS = [
    {
        "required": ["operation", "template"],
        "properties": {**_PREVIEW, "operation": {"const": "create"}, "template_id": False},
    },
    {
        "required": ["operation", "template", "template_id"],
        "properties": {**_PREVIEW, "operation": {"const": "update"}},
    },
    {
        "required": ["change_id", "confirm"],
        "properties": {
            "confirm": {"const": True},
            "operation": False,
            "template": False,
            "template_id": False,
        },
    },
]


@with_config(ConfigDict(strict=True, extra="forbid", json_schema_extra={"oneOf": _CHANGE_FORMS}))
class ChangeRequest(TypedDict, total=False):
    """Omitted fields have no defaults and explicit nulls are invalid."""

    operation: Operation
    template: TemplateDraft
    template_id: Identifier
    change_id: Identifier
    confirm: bool


FILTER_INPUT = TypeAdapter(Filters)
DRAFT_INPUT = TypeAdapter(TemplateDraft)
CHANGE_INPUT = TypeAdapter(ChangeRequest)


def _invalid(issues: list[Issue]) -> TemplateError:
    return TemplateError("VALIDATION_ERROR", "Template validation failed.", issues)


def _field_error(field: str, message: str, code: str = "INVALID_FIELD") -> TemplateError:
    return _invalid([Issue(field=field, code=code, message=message)])


def parse_input[T](schema: TypeAdapter[T], raw: dict) -> T:
    """Report schema issues without echoing rejected values or arbitrary argument names."""
    try:
        return schema.validate_python(raw)
    except ValidationError as exc:
        issues = []
        for error in exc.errors(include_input=False):
            path = error["loc"]
            if error["type"] == "extra_forbidden":
                path = path[:-1]
            field = ".".join(map(str, path)) or "arguments"
            issues.append(Issue(field=field, code=error["type"].upper(), message=error["msg"]))
        raise _invalid(issues) from None


def _check_placeholders(body: str) -> None:
    text = _PLACEHOLDER.sub("", body)
    if "{" in text or "}" in text:
        raise _field_error("body", "Use numbered placeholders like {{1}}.", "INVALID_PLACEHOLDER")

    # Never allocate a range based on a user-supplied number, even for a very long index.
    numbers = set(_PLACEHOLDER.findall(body))
    for index in range(1, len(numbers) + 1):
        if str(index) not in numbers:
            message = "Missing placeholder {{" + str(index) + "}}."
            raise _field_error("body", message, "PLACEHOLDER_GAP")


def validate_draft(raw: dict) -> TemplateDraft:
    draft = parse_input(DRAFT_INPUT, raw)
    _check_placeholders(draft.body)
    return draft


def validate_change(raw: dict) -> ChangeRequest:
    request = parse_input(CHANGE_INPUT, raw)
    if request.get("confirm") or "change_id" in request:
        if not request.get("confirm") or "change_id" not in request:
            raise TemplateError("CONFIRMATION_REQUIRED", "Supply change_id and confirm=true.")
        if set(request) != {"change_id", "confirm"}:
            raise _field_error("arguments", "Confirmation cannot include preview fields.")
        return request

    if "operation" not in request:
        raise _field_error("operation", "Specify create or update.")
    if "template" not in request:
        raise _field_error("template", "Supply a complete template.")
    if request["operation"] == "create" and "template_id" in request:
        raise _field_error("template_id", "Creation cannot include a target ID.")
    if request["operation"] == "update" and "template_id" not in request:
        raise _field_error("template_id", "Updates require a target ID.")
    _check_placeholders(request["template"].body)
    return request
