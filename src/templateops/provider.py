"""In-memory simulated provider. Only confirmation changes the template store."""

import time
from collections import OrderedDict
from collections.abc import Callable
from secrets import token_urlsafe
from threading import Lock

from .errors import Issue, TemplateError
from .models import Category, Language, Operation, Preview, Status, Template, TemplateDraft
from .seed import SEED_TEMPLATES

_MAX_PREVIEWS = 128


class MockProvider:
    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        ttl_seconds: float = 300,
        unavailable: bool = False,
    ) -> None:
        self.unavailable = unavailable
        self._clock = clock
        self._ttl = ttl_seconds
        self._lock = Lock()
        self._templates = {item.id: item for item in SEED_TEMPLATES}
        self._pending: OrderedDict[str, tuple[float, Preview]] = OrderedDict()

    def _check_available(self) -> None:
        if self.unavailable:
            raise TemplateError("PROVIDER_UNAVAILABLE", "Simulated provider is unavailable.")

    def list_templates(
        self,
        *,
        category: Category | None = None,
        language: Language | None = None,
        status: Status | None = None,
    ) -> list[Template]:
        with self._lock:
            self._check_available()
            return [
                item.model_copy()
                for item in sorted(self._templates.values(), key=lambda t: t.id)
                if (category is None or item.category == category)
                and (language is None or item.language == language)
                and (status is None or item.status == status)
            ]

    def _check_unique(self, proposed: Template) -> None:
        key = (proposed.name, proposed.language)
        for item in self._templates.values():
            if item.id != proposed.id and (item.name, item.language) == key:
                raise TemplateError(
                    "DUPLICATE_TEMPLATE", "A template with this name and language already exists."
                )

    def preview(
        self,
        operation: Operation,
        template: TemplateDraft,
        template_id: str | None = None,
    ) -> Preview:
        """Stage an already validated draft without changing the template store."""
        with self._lock:
            self._check_available()
            if operation == "create" and template_id is None:
                before = None
                template_id = f"tpl_{token_urlsafe(16)}"
            elif operation == "update" and template_id:
                before = self._templates.get(template_id)
                if before is None:
                    raise TemplateError("TEMPLATE_NOT_FOUND", "Update target does not exist.")
            else:
                message = "Use create without a template ID or update with one."
                issue = Issue(field="template_id", code="INVALID_TARGET", message=message)
                raise TemplateError("VALIDATION_ERROR", message, [issue])

            after = Template(
                id=template_id,
                status="PENDING",
                name=template.name,
                category=template.category,
                language=template.language,
                body=template.body,
            )
            self._check_unique(after)
            preview = Preview(
                operation=operation,
                change_id=f"chg_{token_urlsafe(24)}",
                before=before,
                after=after,
            )
            expires_at = self._clock() + self._ttl
            if len(self._pending) >= _MAX_PREVIEWS:
                self._pending.popitem(last=False)
            self._pending[preview.change_id] = (expires_at, preview)
            return preview.model_copy(deep=True)

    def confirm(self, change_id: str) -> Template:
        """Consume one preview and recheck its assumptions under the same lock."""
        with self._lock:
            self._check_available()
            entry = self._pending.pop(change_id, None)
            if entry is None or self._clock() >= entry[0]:
                raise TemplateError("INVALID_CHANGE_ID", "Preview is unknown or no longer valid.")

            _, preview = entry
            after = preview.after
            # Each write replaces the immutable object. Identity catches even A -> B -> A.
            if self._templates.get(after.id) is not preview.before:
                raise TemplateError("STALE_CHANGE", "The target changed. Request a new preview.")
            self._check_unique(after)
            self._templates[after.id] = after
            return after.model_copy()
