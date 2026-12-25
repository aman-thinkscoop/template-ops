# TemplateOps agent briefs

These briefs record the division of work during the two reviews. The owner subsequently
approved integration. See the [decision log](engineering-log.md) for the outcomes.

## Frozen interface for the first review

The coordinator owns the shared models, errors, packaging, CI, demo and documentation.
Work in the assigned independent directory. Use the root virtual environment and set
PYTHONPATH to the assigned directory's src for local checks. Do not install your package
into the shared environment. Return a summary, commands, results, limitations and findings.
Do not commit, publish, merge or change any other submission.

### Python contract

- See templateops.models and templateops.errors. Raise TemplateError for expected failures.
  Use Issue objects on validation errors. Keep provider inputs typed and prevalidated.
- templateops.validation.validate_draft(raw: dict) -> TemplateDraft raises TemplateError.
- templateops.provider.MockProvider(*, clock=time.monotonic, ttl_seconds=300, unavailable=False)
  starts fresh, with a writable unavailable flag for deterministic failure tests.
- provider.list_templates(*, category=None, language=None, status=None) -> list[Template]
  returns matches ordered by ID. All filters use exact AND matching.
- provider.preview(operation: Operation, template: TemplateDraft,
  template_id: str | None = None) -> Preview. The after snapshot includes the proposed ID.
- provider.confirm(change_id: str) -> Template. Recheck conflicts and freshness at commit.
  Set unavailable=True to fail provider calls with PROVIDER_UNAVAILABLE before writes.
- templateops.server.build_server(provider=None) returns an SDK server. Start stdio with
  python -m templateops.server. Allow --unavailable for a deterministic offline failure demo.

### MCP contract

Return structured JSON objects. Success has ok=true and data. Expected business failures
use TemplateError.response(). Reject extra parameters. No stack traces or echoed raw inputs.
Keep SDK protocol errors distinct from tool validation where required by the SDK.

- list_templates(category?, language?, status?) returns data with count and templates.
- validate_template(name, category, language, body) returns data with valid=true on success.
  Missing fields and invalid placeholders return VALIDATION_ERROR with field issues.
  Name is 1–64 lowercase ASCII letters, digits or underscores. Language is xx_YY.
  Body is 1–1024 characters with non-whitespace. Zero placeholders is valid. Otherwise use
  double braces around canonical positive ASCII integers, starting at 1 without gaps.
  Reuse and reordering are allowed. Reject other braces. Use PLACEHOLDER_GAP for gaps
  and INVALID_PLACEHOLDER for invalid syntax, both on field body.
- prepare_template_change(operation, template, template_id?, confirm=false) returns Preview
  as data. Create forbids a target ID. Update requires a target ID and full replacement draft.
  Only prepare_template_change(change_id, confirm=true) applies a preview and returns data
  with dry_run=false and template. Require literal boolean true. Reject mixed payloads.
  Missing confirmation or ID for an attempted commit yields CONFIRMATION_REQUIRED.
  Unknown, expired or consumed IDs yield INVALID_CHANGE_ID. A superseded update yields
  STALE_CHANGE. Duplicates use DUPLICATE_TEMPLATE and missing targets TEMPLATE_NOT_FOUND.
- Each confirmed template enters PENDING. A template is unique by (name, language).
  Preview must leave stored templates untouched. Use opaque IDs and a bounded pending
  preview store. Reject expired previews when elapsed time reaches the TTL.

### Initial fixtures

| ID | Name | Category | Language | Status |
|---|---|---|---|---|
| tpl_001 | order_confirmation | UTILITY | en_US | APPROVED |
| tpl_002 | shipping_update | UTILITY | hi_IN | PENDING |
| tpl_003 | welcome_offer | MARKETING | en_US | APPROVED |
| tpl_004 | festival_sale | MARKETING | hi_IN | REJECTED |
| tpl_005 | login_code | AUTHENTICATION | en_US | APPROVED |
| tpl_006 | payment_reminder | UTILITY | en_GB | REJECTED |

## Agent A — server and validation

Own src/templateops/server.py and validation.py. Deliver exactly three discoverable tools,
typed schemas, consistent outputs, validation and safe confirmation routing. Keep stdout
clean. Check the validation layer and SDK behavior independently with a test double if needed.
Do not implement storage, edit tests or assume the other submission is available.

## Agent B — provider

Own src/templateops/provider.py and seed.py. Deliver the six fixtures, deterministic filtering,
duplicate checks at preview and commit, atomic confirmation, expiry, stale and replay detection
and simulated failures without partial writes. Check these directly. No MCP imports or test edits.

## Agent C — tests and security

Own tests/ and docs/security-review.md. Write independent pytest unit tests and an official
SDK stdio client integration suite. Exercise happy paths, filters, invalid and oversized inputs,
placeholders, failures, duplicates, missing targets, preview safety, strict confirmation, expiry,
replay, stale state and safe errors. Report security findings with evidence. No production edits.
Separate unverified concerns from reproduced issues. Never skip tests to hide missing code.

## Second review assignments

The owner requested the following revisions in parallel and accepted B without changes.

- A owns the change tool schema and its input validation. Advertise distinct create, update
  and confirmation alternatives without null defaults. Preserve strict booleans, response
  redaction and nonblank IDs. Verify the schema through MCP discovery.
- C owns the regression tests. Check that forbidden keys and values stay out of error
  responses, that known invalid fields remain identifiable and that the discovered schema
  agrees with runtime on valid, mixed, empty and null-padded requests.
- The coordinator preserves the first review, compares incremental diffs, repeats checks
  with the submissions isolated and documents the workflow and examples in the README.
  Integration requires a separate owner decision.
