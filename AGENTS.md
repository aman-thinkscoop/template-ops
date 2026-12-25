# TemplateOps project rules

TemplateOps demonstrates a local MCP workflow. It manages simulated templates only.

- Use Python 3.12+, the official MCP Python SDK (stdio), Pydantic v2 and pytest.
- Keep runtime offline. No real messaging, credentials, external provider calls or telemetry.
- Keep stdout exclusive to MCP in the server process. Keep errors safe and actionable.
- Use small, typed functions and explicit state. Keep validation, protocol and storage separate.
- Validation and preview must leave the template store unchanged. Only explicit confirmation
  of the exact current, unexpired preview can apply a change. Never infer consent.
- Keep tests deterministic with fresh state, injected time and simulated failures.
- Use Ruff for formatting and lint. Run the relevant checks and report exact outcomes and gaps.
- Follow the contracts and ownership in docs/agent-briefs.md. Report interface conflicts
  to the coordinator. Do not silently change another owner's files or tests.
- Preserve independent submissions until the human reviewer approves integration. Record
  actual decisions and results. Never publish, push or contact third parties without approval.
