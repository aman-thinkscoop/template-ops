"""Fictional, immutable templates for a fresh local provider."""

from .models import Template

SEED_TEMPLATES = (
    Template(
        id="tpl_001",
        name="order_confirmation",
        category="UTILITY",
        language="en_US",
        status="APPROVED",
        body="Hello {{1}}, your order {{2}} is confirmed.",
    ),
    Template(
        id="tpl_002",
        name="shipping_update",
        category="UTILITY",
        language="hi_IN",
        status="PENDING",
        body="आपका ऑर्डर {{1}} भेज दिया गया है।",
    ),
    Template(
        id="tpl_003",
        name="welcome_offer",
        category="MARKETING",
        language="en_US",
        status="APPROVED",
        body="Welcome {{1}}! Use code {{2}} for your first order.",
    ),
    Template(
        id="tpl_004",
        name="festival_sale",
        category="MARKETING",
        language="hi_IN",
        status="REJECTED",
        body="त्योहार की सेल में {{1}}% की छूट पाएँ।",
    ),
    Template(
        id="tpl_005",
        name="login_code",
        category="AUTHENTICATION",
        language="en_US",
        status="APPROVED",
        body="Your sign-in code is {{1}}. Never share this code.",
    ),
    Template(
        id="tpl_006",
        name="payment_reminder",
        category="UTILITY",
        language="en_GB",
        status="REJECTED",
        body="Payment for invoice {{1}} is due on {{2}}.",
    ),
)
