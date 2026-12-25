"""Expected errors suitable for display to an MCP client."""

from typing import Literal

from pydantic import BaseModel

type ErrorCode = Literal[
    "VALIDATION_ERROR",
    "DUPLICATE_TEMPLATE",
    "TEMPLATE_NOT_FOUND",
    "CONFIRMATION_REQUIRED",
    "INVALID_CHANGE_ID",
    "STALE_CHANGE",
    "PROVIDER_UNAVAILABLE",
]


class Issue(BaseModel):
    field: str
    code: str
    message: str


class TemplateError(Exception):
    """Only pass safe public messages here. Never include raw inputs or exceptions."""

    def __init__(self, code: ErrorCode, message: str, issues: list[Issue] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.issues = issues or []

    def response(self) -> dict:
        error = {"code": self.code, "message": self.message}
        if self.issues:
            error["issues"] = [issue.model_dump() for issue in self.issues]
        return {"ok": False, "error": error}
