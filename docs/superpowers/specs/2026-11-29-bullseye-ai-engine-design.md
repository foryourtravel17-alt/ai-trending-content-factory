# Bullseye Theory — AI Intelligence Engine Design

**Approved architecture:** Option A — Optional AI Intelligence Engine  
**Budget:** zero-investment sandbox first  
**Future compatibility:** Student AI Assistant (B) and Autonomous Agents (C)

## Objective

Add an optional, provider-neutral OpenAI-compatible LLM adapter, with Muapi as
the initial compatible provider. Use AI only for educational explanations and
commentary based on data already supplied by the existing Bullseye pipeline.

## Existing components to preserve

- `agents/scout.py`: market data and deterministic indicators.
- `agents/analyst.py`: trader-view commentary and deterministic fallback.
- `agents/qa.py`: signal validation and deduplication.
- `agents/copy.py`: Telegram copy.
- `src/orchestrator.py`: pipeline orchestration.
- Existing Telegram owner-approval and publishing safeguards.

## Safety boundaries

AI cannot create or modify market data, trading levels, entry, stop-loss,
targets, risk/reward, indicator rules, or broker actions. AI output is
untrusted and must be parsed, validated, length-limited, and discarded on
failure. The deterministic analyst remains the fallback.

## Cost and credentials

The initial implementation is mock-only and makes no live API requests. The
feature is disabled by default. No free Muapi quota is assumed. A live request
requires a separately authorized budget and server-side credential.

## Scope exclusions

No student-facing assistant, autonomous agent, broker integration, website
redesign, database changes, course/admin changes, publishing-policy changes,
or production deployment are included.
