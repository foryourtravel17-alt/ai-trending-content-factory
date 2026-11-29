# Bullseye AI Engine — Implementation Plan

## Phase 0 — Baseline and isolation
- Record main branch and current CI baseline.
- Create an isolated feature branch.
- Read repository-specific AGENTS.md instructions.
- Do not alter main directly.

## Phase 1 — Provider adapter
- Add `agents/llm_provider.py`.
- Use the OpenAI-compatible `/chat/completions` route.
- Keep provider configuration outside the analyst.
- Use finite timeout and output limits.
- Do not automatically retry potentially billable requests.
- Preserve the existing Venice default; require explicit Muapi URL and model.

## Phase 2 — Configuration and security
- Default `LLM_ENABLED` to false.
- Require explicit enablement, server-side key, and a valid model.
- Keep credentials out of source, frontend, and logs.
- Use mocked credentials in CI.

## Phase 3 — Analyst integration
- Route optional LLM commentary through the adapter.
- Preserve existing analyst input/output contract.
- Validate JSON, required fields, and output lengths.
- Use deterministic fallback for any provider or parsing failure.

## Phase 4 — Market and trading safeguards
- Keep market data and indicators in the existing scout.
- Keep QA authoritative.
- Do not alter Bullseye Levels calculations or Pine Script rules.
- Preserve source licensing and freshness restrictions.

## Phase 5 — Sandbox and regression tests
- Mock successful and failed provider responses.
- Test disabled mode and missing credentials.
- Test invalid JSON and deterministic fallback.
- Test legacy provider-default compatibility and explicit Muapi model selection.
- Run the full existing unittest suite and workflow YAML checks.
- Ensure tests cannot publish content or invoke live AI.

## Phase 6 — Documentation
- Document zero-cost setup and explicit live-activation requirements.
- Document provider configuration, safeguards, and rollback.
- Record future B/C extension points without implementing them.

## Phase 7 — Review and release
- Review the diff for unrelated changes and secrets.
- Open a reviewed PR with test evidence.
- Do not deploy or activate paid API use without separate authorization.
- Leave repository privacy changes for the owner's final step.

## Rollback
Set `LLM_ENABLED=false`; the deterministic analyst remains the active path.
Revert the isolated PR if needed. Do not alter the publishing pipeline or
trading rules as part of rollback.
