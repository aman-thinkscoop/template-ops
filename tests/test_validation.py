import json

import pytest

from templateops.errors import TemplateError
from templateops.models import TemplateDraft
from templateops.validation import validate_draft


@pytest.mark.parametrize(
    "body", ["No variables", "{{1}}", "{{2}} then {{1}} and {{2}}", "x" * 1024]
)
def test_valid_draft(draft, body):
    raw = {**draft, "name": "a" * 64, "body": body}
    assert validate_draft(raw) == TemplateDraft(**raw)


@pytest.mark.parametrize("field", ["name", "language", "category", "body"])
def test_missing_field(draft, field):
    del draft[field]
    with pytest.raises(TemplateError) as exc:
        validate_draft(draft)
    assert exc.value.code == "VALIDATION_ERROR"
    assert any(issue.field == field for issue in exc.value.issues)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "Bad Name"),
        ("name", "a" * 65),
        ("language", "en-us"),
        ("category", "UNKNOWN"),
        ("body", " \t\n"),
        ("body", "x" * 1025),
        ("body", 123),
    ],
)
def test_invalid_field(draft, field, value):
    with pytest.raises(TemplateError) as exc:
        validate_draft({**draft, field: value})
    assert exc.value.code == "VALIDATION_ERROR"
    assert any(issue.field == field and issue.message for issue in exc.value.issues)


@pytest.mark.parametrize(
    ("key", "value"), [("status", "APPROVED"), ("PRIVATE_KEY", "PRIVATE_VALUE")]
)
def test_extra_fields_are_redacted(draft, key, value):
    with pytest.raises(TemplateError) as exc:
        validate_draft({**draft, key: value})
    assert exc.value.code == "VALIDATION_ERROR"
    assert [(i.field, i.code) for i in exc.value.issues] == [("arguments", "EXTRA_FORBIDDEN")]
    response = json.dumps(exc.value.response())
    assert key not in response and value not in response


@pytest.mark.parametrize(
    "body",
    [
        "{{0}}",
        "{{01}}",
        "{{-1}}",
        "{{ 1 }}",
        "{{١}}",
        "{{name}}",
        "{{}}",
        "{1}",
        "{{1}",
        "{{{1}}}",
        "{{1}} trailing }",
        "{{2}}",
        "{{1}} {{3}}",
    ],
)
def test_placeholder_errors(draft, body):
    code = "PLACEHOLDER_GAP" if body in ("{{2}}", "{{1}} {{3}}") else "INVALID_PLACEHOLDER"
    with pytest.raises(TemplateError) as exc:
        validate_draft({**draft, "body": body})
    assert exc.value.code == "VALIDATION_ERROR"
    assert any(issue.field == "body" and issue.code == code for issue in exc.value.issues)
