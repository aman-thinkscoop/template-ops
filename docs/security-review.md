# TemplateOps security review

## Scope and trust boundary

The stdio client can submit arbitrary JSON and can issue both calls in a confirmation
flow. A preview ID links an operation to a server-side snapshot. The ID and the explicit
boolean show that a client confirmed the preview. They cannot prove human approval.
The client is responsible for presenting the preview and obtaining human approval.

## Reproduced independently by Agent C

A local probe used the official MCP 2.4.1 client over stdio with an isolated SDK tool
accepting a plain boolean and returning a bare dictionary. With the SDK defaults the
tool accepted the string `"true"` as true, ignored an unknown argument and returned
text with no structured content. A separate in-process probe using a typed dictionary
returned structured content. These probes identify behaviors to check in TemplateOps.
They were conducted before reviewing either implementation.

## Test coverage

| Risk | Required evidence |
|---|---|
| Confirmation by coercion or payload substitution | `test_tools.py` rejects strings, integers, mixed fields, extra arguments and missing confirmation. The tests compare the store before and after each attempt. |
| Forged approval or malformed template | Validation and tool tests cover caller-supplied status, malformed braces, sparse numbering, missing fields and input limits. |
| Cross-session use, expiry or replay | `test_safety.py` presents an ID to a different provider, advances an injected clock to the deadline and retries an applied ID. |
| Stale writes and partial failures | Safety tests interleave previews, change the target, introduce a duplicate and simulate downtime before commit. |
| Disclosure in tool errors | Tool tests search the serialized MCP result for an input marker and traceback. The stdio test checks the simulated failure response. |

## Findings from the initial submissions

### Extra field redaction

Agent A's [input validator](../src/templateops/validation.py) removes arbitrary extra
keys from error paths. A direct call with a valid draft plus `status="APPROVED"` rejected the
draft with `VALIDATION_ERROR`, issue code `EXTRA_FORBIDDEN` and field `arguments`. The same
result occurred for an unrelated untrusted key. The independent `test_invalid_field` case
in `tests/test_validation.py` originally expected the literal field `status`. The brief requires
rejection and safe errors but leaves this field label unspecified.

Following review, the revised suite preserves field-level checks for known fields and
tests forbidden keys separately. It checks `EXTRA_FORBIDDEN`, the safe paths `arguments`
and `template`, and absence of the supplied key and value in serialized errors.

### Initial schema and runtime disagreement

The original [server](../src/templateops/server.py) advertised nullable fields for all three
request shapes. Agent C checked three inputs against the original generated JSON Schema and
then called `validate_change` directly. An empty object, a valid create request with `change_id=null`,
and a confirmation containing a valid draft all passed schema validation. The runtime
rejected all three before provider dispatch. A client that filled in nullable
defaults could see a valid preview request rejected.
The [revised suite](../tests/test_tools.py) compares the discovered schema with runtime behavior for create,
update and confirmation. It also models a client applying top-level defaults and checks
that a valid preview can still be confirmed after malformed attempts. See the [decision log](engineering-log.md)
for the results.

### Safety controls checked

- Direct calls to Agent A's validator rejected the string `"true"`, the integer `1`
  and an extra parameter on confirmation. The checks in `_check_placeholders`
  iterate over the number of distinct indices. A 1,000-digit index yielded a gap error.
- Agent B's [provider](../src/templateops/provider.py) generates opaque preview IDs and
  serializes conflict checks and writes with a lock. Two thread-pool calls using the same
  ID produced one `PENDING` and one `INVALID_CHANGE_ID`. With 129 previews the first
  ID was rejected and all six stored templates remained. The 128-preview cap can invalidate
  a preview before its normal five-minute deadline.
- Agent B's `seed.py` contains only static templates. Neither submission contains
  provider network calls, credentials or a messaging operation.

## Integrated verification

Agent C used the official MCP client to check the integrated server in three stdio
subprocesses. The first used the normal server, the second used `--unavailable`, and
the third injected a test-only provider subclass that failed once during confirmation.

The nine rejected calls returned no test input markers, change IDs or tracebacks.
The captured stderr streams were empty. Failed confirmation preserved all six templates.
An explicit retry after recovery saved only the previewed change. A replay was rejected.

These observations cover the tested inputs and local transport. Users should keep real
customer data and credentials out of this simulation.
