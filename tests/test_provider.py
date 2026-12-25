import pytest

from templateops.errors import TemplateError
from templateops.models import TemplateDraft
from templateops.provider import MockProvider


def test_seed_and_filters():
    provider = MockProvider()
    assert [(t.id, t.name) for t in provider.list_templates()] == [
        ("tpl_001", "order_confirmation"),
        ("tpl_002", "shipping_update"),
        ("tpl_003", "welcome_offer"),
        ("tpl_004", "festival_sale"),
        ("tpl_005", "login_code"),
        ("tpl_006", "payment_reminder"),
    ]
    matches = provider.list_templates(category="UTILITY", language="en_US", status="APPROVED")
    assert [t.id for t in matches] == ["tpl_001"]
    assert provider.list_templates(language="hi_IN", status="APPROVED") == []
    assert [t.id for t in provider.list_templates(status="REJECTED")] == ["tpl_004", "tpl_006"]


@pytest.mark.parametrize(("operation", "target"), [("create", None), ("update", "tpl_001")])
def test_preview_then_confirm(draft, operation, target):
    provider = MockProvider()
    before = provider.list_templates()
    preview = provider.preview(operation, TemplateDraft(**draft), target)
    assert provider.list_templates() == before
    assert preview.before == (before[0] if target else None)
    assert preview.dry_run and preview.confirmation_required
    assert preview.after.status == "PENDING"
    assert preview.after.model_dump(exclude={"status", "id"}) == draft

    committed = provider.confirm(preview.change_id)
    assert committed == preview.after
    expected = {t.id: t for t in before}
    if target:
        assert committed.id == target
    else:
        assert committed.id not in expected
    expected[committed.id] = committed
    assert provider.list_templates() == [expected[key] for key in sorted(expected)]
    assert MockProvider().list_templates() == before


@pytest.mark.parametrize(("operation", "target"), [("create", None), ("update", "tpl_002")])
def test_unique_name_per_language(draft, operation, target):
    provider = MockProvider()
    before = provider.list_templates()
    draft["name"] = "order_confirmation"
    with pytest.raises(TemplateError) as exc:
        provider.preview(operation, TemplateDraft(**draft), target)
    assert exc.value.code == "DUPLICATE_TEMPLATE"
    assert provider.list_templates() == before
    draft["language"] = "en_GB"
    provider.preview(operation, TemplateDraft(**draft), target)


def test_missing_update_target(draft):
    with pytest.raises(TemplateError) as exc:
        MockProvider().preview("update", TemplateDraft(**draft), "missing")
    assert exc.value.code == "TEMPLATE_NOT_FOUND"
