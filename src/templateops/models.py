"""Shared, immutable inputs and snapshots used by the server and provider."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

type Category = Literal["UTILITY", "MARKETING", "AUTHENTICATION"]
type Status = Literal["APPROVED", "PENDING", "REJECTED"]
type Operation = Literal["create", "update"]
type Language = Annotated[str, Field(pattern=r"^[a-z]{2}_[A-Z]{2}$")]


class TemplateDraft(BaseModel):
    """Field constraints shared by the tools. The validation layer checks placeholders."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    name: str = Field(pattern=r"^[a-z0-9_]+$", max_length=64)
    category: Category
    language: Language
    body: str = Field(min_length=1, max_length=1024, pattern=r"\S")


class Template(TemplateDraft):
    id: str
    status: Status


class Preview(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    operation: Operation
    change_id: str
    before: Template | None
    after: Template
    dry_run: Literal[True] = True
    confirmation_required: Literal[True] = True
