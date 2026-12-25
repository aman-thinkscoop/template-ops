import pytest

from templateops.errors import TemplateError
from templateops.models import TemplateDraft
from templateops.provider import MockProvider


def assert_rejected(provider: MockProvider, change_id: str, code: str) -> None:
    before = provider.list_templates()
    with pytest.raises(TemplateError) as exc:
        provider.confirm(change_id)
    assert exc.value.code == code
    assert provider.list_templates() == before


def test_change_id_is_single_use_and_scoped_to_provider(draft):
    provider = MockProvider()
    token = provider.preview("create", TemplateDraft(**draft)).change_id
    assert_rejected(MockProvider(), token, "INVALID_CHANGE_ID")
    provider.confirm(token)
    assert_rejected(provider, token, "INVALID_CHANGE_ID")


def test_expiry_at_deadline(draft):
    now = 100
    provider = MockProvider(clock=lambda: now, ttl_seconds=10)
    token = provider.preview("create", TemplateDraft(**draft)).change_id
    now += 10
    assert_rejected(provider, token, "INVALID_CHANGE_ID")


def test_stale_update_cannot_overwrite_newer_revision(draft):
    provider = MockProvider()
    old = provider.preview("update", TemplateDraft(**draft), "tpl_001")
    draft["body"] = "Changed since preview"
    new = provider.preview("update", TemplateDraft(**draft), "tpl_001")
    provider.confirm(new.change_id)
    assert_rejected(provider, old.change_id, "STALE_CHANGE")


def test_duplicate_created_between_preview_and_confirmation(draft):
    provider = MockProvider()
    first = provider.preview("create", TemplateDraft(**draft))
    second = provider.preview("create", TemplateDraft(**draft))
    provider.confirm(first.change_id)
    assert_rejected(provider, second.change_id, "DUPLICATE_TEMPLATE")


def test_unavailable_provider_leaves_store_intact(draft):
    provider = MockProvider()
    before = provider.list_templates()
    template = TemplateDraft(**draft)
    token = provider.preview("update", template, "tpl_001").change_id
    provider.unavailable = True
    for call, args in [
        (provider.list_templates, ()),
        (provider.preview, ("create", template)),
        (provider.confirm, (token,)),
    ]:
        with pytest.raises(TemplateError) as exc:
            call(*args)
        assert exc.value.code == "PROVIDER_UNAVAILABLE"
    provider.unavailable = False
    assert provider.list_templates() == before
