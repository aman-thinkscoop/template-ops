# TemplateOps

Preview a WhatsApp template change, inspect the exact text, then decide whether to apply it.
TemplateOps is a local [Model Context Protocol](https://modelcontextprotocol.io/) server
with three tools and an in-memory simulated provider. It needs no credentials and cannot
send messages.

[Watch the 52-second demo](docs/templateops-demo.mp4) · Silent MP4 with animated explanations and recorded terminal output.

## Run the demo

Use Python 3.12 or newer. From the repository root on macOS or Linux, run the following.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install '.[dev]'
python scripts/demo.py
```

The [demo client](scripts/demo.py) launches the server over stdio, discovers its tools,
catches a missing placeholder and checks for a duplicate. It then previews an update
to one of the six seeded templates and verifies that the stored list is unchanged.

```text
Update preview
  Before  APPROVED  Hello {{1}}, your order {{2}} is confirmed.
  After   PENDING   Thanks {{1}}! We received order {{2}}.
Preview only. No templates changed.
```

| Command | What to expect |
|---|---|
| `python scripts/demo.py` | Preview only. No prompts or changes. |
| `python scripts/demo.py --interactive` | Review the text, then type `APPLY` to save it in memory. The client verifies the result and checks that reuse of the ID fails. Any other answer cancels. |
| `python scripts/demo.py --unavailable` | The provider returns `PROVIDER_UNAVAILABLE`. The demo checks that this is the expected error. |

Every run starts a fresh server. To use another MCP client, configure it to launch the
virtual environment's Python executable with arguments `-m templateops.server`.
The server reads protocol messages from stdin. Add `--unavailable` for a simulated outage.

## How three agents shared the work

![The owner approved the design. Three agents worked in parallel on the server, provider and tests. After review, A tightened the schema, B was accepted unchanged and C revised the tests.](docs/agent-workflow.svg)

The project owner set the scope, assigned responsibilities and decided which changes to accept.
The coordinator wrote the shared contracts, launched the three agents in separate workspaces
and reviewed their diffs. Agent C wrote tests before reading the implementations.
The owner reviewed the revisions and approved integration.

The first review led to two decisions.

- **Keep errors private.** A test expected the server to echo a forbidden field name.
  The owner kept the server's redaction and requested stronger tests. They now check
  that neither the untrusted key nor its value appears in the response.
- **Make tool discovery reliable.** The first schema advertised null defaults. A client
  applying them could turn a valid preview into an invalid request. The revised schema
  describes create, update and confirmation separately. The new tool tests reproduced
  three failures on the original server. All 21 tool tests passed on the revision
  with a provider double.

| Local pytest cases | First review | Revised in isolation | Integrated |
|---|---:|---:|---:|
| Draft validation | 29 passed, 1 failed | 31 passed | 31 passed |
| Provider and safety | 11 passed | 11 passed | 11 passed |
| MCP tool handling | 13 passed | 21 passed | 21 passed |
| End-to-end stdio | 2 pending | 2 pending | 2 passed |

The first two rounds used a provider double for tool tests. All 65 integrated cases ran
locally against the submitted code. The two stdio tests launch a separate server process.

[Agent briefs](docs/agent-briefs.md) · [Decision log](docs/engineering-log.md) · [Security review](docs/security-review.md) · [Project rules](AGENTS.md)

## How a change works

The official Python MCP SDK connects the client and server over stdio. Pydantic validates
the inputs. Only the in-memory provider owns stored templates and pending previews.

![The client asks the MCP server for a preview. The provider stages a snapshot. The client reviews it and sends just the change ID and true. The provider checks for conflicts before writing.](docs/confirmation-flow.svg)

A preview leaves the template list unchanged. The client should show the proposed change
to a person and ask for approval. The server can enforce a second, explicit call.
It cannot verify who made that decision.

## Try the three tools

These JSON objects are tool arguments. Use the same server process throughout.
Read `ok` in the structured result before using `data`. Expected failures return
`ok: false` with a stable `error.code` and a message.

### 1. Find a template with `list_templates`

```json
{"category": "UTILITY", "language": "en_US", "status": "APPROVED"}
```

This selects the seeded `order_confirmation` template, ID `tpl_001`. All filters are
optional and combine with AND. Call with `{}` to see all six initial templates, ordered by ID.

### 2. Check the new text with `validate_template`

```json
{
  "name": "order_confirmation",
  "category": "UTILITY",
  "language": "en_US",
  "body": "Thanks {{1}}! We received order {{2}}."
}
```

A valid draft returns `{"ok": true, "data": {"valid": true}}`.
Changing `{{2}}` to `{{3}}` yields a `VALIDATION_ERROR` with the issue `PLACEHOLDER_GAP`.

| Field | Simulation rule |
|---|---|
| `name` | 1–64 lowercase ASCII letters, digits or underscores. Unique with language. |
| `category` | `UTILITY`, `MARKETING` or `AUTHENTICATION` |
| `language` | Two lowercase letters, underscore, two uppercase letters |
| `body` | 1–1,024 characters with some non-whitespace text. Placeholders are optional. Use consecutive numbers from `{{1}}`. Reordering and repetition are allowed. |

### 3. Preview and confirm with `prepare_template_change`

Submit a complete draft. For an update, include the existing template ID.
Leave unused fields out. Explicit null values and extra arguments are rejected.

```json
{
  "operation": "update",
  "template_id": "tpl_001",
  "template": {
    "name": "order_confirmation",
    "category": "UTILITY",
    "language": "en_US",
    "body": "Thanks {{1}}! We received order {{2}}."
  }
}
```

The preview returns `dry_run: true`, `before`, `after`, `confirmation_required: true`
and a single-use `change_id`. Compare the two snapshots before proceeding.

| Preview | Body | Status |
|---|---|---|
| Before | Hello {{1}}, your order {{2}} is confirmed. | APPROVED |
| After | Thanks {{1}}! We received order {{2}}. | PENDING |

For a new template, use `"operation": "create"`, choose an unused name and language pair,
and omit `template_id`. The preview will have `before: null`.

**Only after approval**, call the same tool again. Replace the placeholder below with the
actual `data.change_id`. Send exactly these two fields, including a JSON boolean.

```json
{"change_id": "<ID from the preview>", "confirm": true}
```

A successful confirmation returns `dry_run: false` and the saved `template`. Look up
`tpl_001` under `PENDING` to verify the update. Reusing the ID returns `INVALID_CHANGE_ID`.

## Limits and recovery

Restarting resets all templates and preview IDs. The simulation covers the three approval
states `APPROVED`, `PENDING` and `REJECTED`. Changes enter `PENDING`. There is no automatic
approval or external review service. The validation rules are specific to this simulation.

| Error | Recovery |
|---|---|
| `VALIDATION_ERROR` | Check `error.issues` for the invalid fields or placeholder numbers. |
| `DUPLICATE_TEMPLATE` | Choose an unused name and language pair or update the existing template. |
| `TEMPLATE_NOT_FOUND` | List the templates again to find a current ID. |
| `CONFIRMATION_REQUIRED` | Review the preview and send only its ID and `confirm: true` if approved. |
| `INVALID_CHANGE_ID` | Preview again. IDs are single-use, expire after five minutes and may be evicted when more than 128 previews are outstanding. |
| `STALE_CHANGE` | The target changed after preview. Refresh the list and review a fresh proposal. |
| `PROVIDER_UNAVAILABLE` | No write occurred. If the same process recovers, an unexpired preview can be retried. |

## Development

Use `python -m pip install -e '.[dev]'` when editing the source. The
[CI workflow](.github/workflows/ci.yml) runs the following checks on Python 3.12.

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest
python scripts/demo.py
```

## License

[MIT](LICENSE) · Copyright © 2026 TemplateOps contributors.
