# Engineering decisions

## Gate 1 — approved

The project owner approved the proposed architecture and three parallel agents, and asked
for a review before integration. Publication requires separate explicit authorization.

We chose the official Python SDK over stdio, immutable Pydantic snapshots and an in-memory
provider. A preview binds an opaque ID to the proposed state so a client cannot replace the
content during confirmation. Preview state is local to the process. A client confirmation
does not prove that a person reviewed the change.

The coordinator defined the [interfaces and acceptance criteria](agent-briefs.md) before
launching three concurrent agents in separate local copies of the same foundation.

| Agent | Assignment | Review responsibility |
|---|---|---|
| A | MCP tools and draft validation | Schemas, strict inputs and safe tool results |
| B | In-memory provider and seed data | Conflict checks, atomic writes, failures and expiry |
| C | Independent pytest suite and security review | Contract behavior, misuse cases and stdio |

The coordinator owns shared models, errors, packaging, CI and review. Python 3.12.3
and the official mcp 2.4.1 package are installed locally. No remote was configured.

## Gate 2 — first review

A delivered the server and validator. After observing that the SDK's default decorator
could discard extra arguments, A used strict models at dispatch and returned explicit
structured content. C independently reproduced the SDK behavior. The coordinator's
stdio check with a provider double rejected 17 invalid preview or confirmation requests.

B delivered seed data and a locked in-memory provider with a five-minute lifetime and
128-preview limit. The coordinator's eight-way replay and duplicate-create checks each
allowed exactly one write. C delivered the tests and a read-only security review.

The coordinator ran C's tests against separate submissions. There were 29 passes and
one failure in validation, 11 passes for provider and safety, and 13 tool passes using
a provider double. Two stdio integration cases were collected only. Ruff lint and
format checks passed locally. Hosted CI was deferred until publication.

| Finding | Proposed resolution | Owner decision |
|---|---|---|
| Extra fields are rejected, but C expected the caller's key in the error path. | Preserve redaction and test the generic field path, error code and absence of untrusted data. | Approved |
| The change request schema admits mixed fields and null defaults that runtime rejects. | Align create, update and confirmation schemas with runtime and test them through discovery. | Approved |

## Gate 2 — revised submissions

The owner accepted B unchanged and requested parallel revisions from A and C. The owner
also requested a visual README and a second review before integration. The coordinator
archived the original files and verified that B's submission stayed byte-for-byte identical.

A replaced nullable change arguments with a strict typed dictionary and three mutually
exclusive schema alternatives. Create and update previews can omit confirmation.
Confirmation requires a nonblank change ID and literal true. The server still rejects
extra fields and returns a generic error path for untrusted keys.

C separated forbidden fields from ordinary invalid values and added discovery tests
against the running tool. The coordinator declared jsonschema as a development dependency.
With the same provider double, three revised tool tests failed against the archived server
and passed against the revision. The original schema accepted an empty request and broke
create and update when a client supplied advertised defaults.

The rerun passed 31 validation cases, 11 provider and safety cases and 21 tool cases with
a provider double. Ruff lint and formatting passed. A separate stdio check found agreement
on all 16 request shapes tested. The coordinator checked the README examples against the
discovered schemas and exercised the illustrated update on B in isolation.

The two end-to-end tests were collected only at this stage. After reviewing the revised
results, the owner approved local integration and requested a final review before any push
or publication.

## Gate 3 — publication approved

The coordinator applied the three approved submissions and checked the integrated
Python files against the original patches. All 65 tests passed, including creation,
confirmation, replay, update and provider outage through the SDK's stdio client.
Ruff lint and formatting passed. Agent C also verified [error handling and stderr](security-review.md)
during ordinary use, a simulated outage and a failed confirmation followed by a retry.

The [demo](../scripts/demo.py) starts a fresh process and stops at preview by default.
Interactive mode requires the exact word `APPLY` after the client shows both snapshots.
The coordinator verified preview, cancellation, confirmation, replay rejection and outage
handling. The CI workflow also includes the default demo.

A fresh Python 3.12.3 virtual environment on macOS installed the source archive with
local dependency wheels and no package index access. The package loaded from the
environment's site-packages directory. Dependency checks, the complete test suite,
Ruff and the demo passed. The installed metadata included the README and MIT license.

The project owner approved public release under `aman-thinkscoop/template-ops` after
reviewing the integrated project. The release checks cover the files selected for
publication, commit attribution and the [GitHub Actions workflow](https://github.com/aman-thinkscoop/template-ops/actions/workflows/ci.yml).
