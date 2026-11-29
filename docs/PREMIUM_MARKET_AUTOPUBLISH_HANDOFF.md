# Premium Market Auto-Publishing — Implementation Handoff

## Product requirement

Build Bullseye Theory Premium as a separate Telegram destination and policy from Free.

- Premium target: `PREMIUM_TELEGRAM_CHAT_ID` only.
- Target cadence: up to 7–8 useful posts per Indian trading day, never filler.
- Coverage is India-wide, not restricted to NIFTY 50/BANK NIFTY: NSE/BSE cash equities, broad and sector indices, eligible stock/index derivatives, commodities and currency markets where a source is actually available and licensed.
- Editorial coverage should include verified company announcements, financial results, corporate actions, shareholding changes, bulk/block deals, market breadth, sector context, derivatives context and macro events. Numerical OHLC charts, prices, volume, OI and index values require source-specific rights before publication.
- Premium publishing is automatic only after source-rights, editorial and technical QA. No owner approval button.
- Use only original Bullseye Theory artwork: obsidian/navy, neon lime, metallic gold and the approved Bullseye logo. Do not reuse source screenshots, templates, chart watermarks or third-party logos.
- Captions must be substantive, timestamped and source-linked. Separate observed facts, calculations, interpretations and illustrative scenarios.
- Never manufacture a market move or a post to fill a quota.

## Current repository findings

1. `.github/workflows/premium_daily_autopublish.yml` currently sends one rotating evergreen lesson daily. `scripts/premium_telegram.py` is text-only; it is not the requested market-data/chart/video publisher.
2. The general market factory is in `agents/scout.py`, `agents/analyst.py`, `agents/charts.py`, `agents/card.py`, `agents/copy.py` and `src/orchestrator.py`.
3. `agents/scout.py` currently fetches hourly candles using `yfinance` for `^NSEI` and `^NSEBANK`. This is not proof of permission to redistribute derived prices inside a paid Premium membership. Do not publish those numerical feeds to Premium until written commercial permission is confirmed.
4. The existing Premium destination preflight succeeded previously and the current daily text publisher sent one evergreen lesson (message ID 48). Preserve exact Premium destination checking and keep it separate from Free.
5. The latest inspected market run had `LLM_ENABLED=false` and an empty LLM API key. Deep research through an LLM is not currently configured; do not assume a paid API or secret exists.

## Source coverage and eligibility

- NSE: cash, indices and F&O data are available through NSE Data and authorised vendors, but commercial use/redistribution is governed by agreements. An authorised-vendor listing alone does not grant Bullseye redistribution rights.
- **SEBI 2026 price-data rule:** Circular HO/47/17/12(11)2025-MRD-POD3/I/11107/2026 (effective 1 July 2026) prescribes a 30-day lag for sharing and use of price data for educational/awareness activities, conditions that route on no monetary incentive to participants, requires an appropriate legal agreement and audit trail, and limits use of the preceding 30 days' prices by solely educational entities. A paid/private membership must not assume it qualifies; a 30-day lag alone is not approval. Written legal/compliance confirmation is required before any such feed is enabled.

- BSE: its published tariff lists equity/index products as paid for multiple display categories. The tariff contains a note that BSE commodity-derivatives data is currently free of charge, but BSE's current data portal requires registration/KYC, data-plan selection, pricing/agreement steps and payment. It is only an enquiry candidate; no free paid-Telegram redistribution route is verified.
- TejHQ: useful EOD NSE/BSE research coverage, but its current terms say personal use is free, commercial use requires Pro (₹4,999/month), raw data redistribution is prohibited, and TejHQ has no exchange data licence or written exchange clarification. Not an approved Premium source.
- Upstox: its API usage policy expressly prohibits showing its market data to users, including educational platforms. Not an approved Premium source.
- Symphony XTS: technical documentation supports NSE/BSE segments and 15-minute/60-minute OHLC, but access requires broker API registration/approval and the documentation does not establish paid Telegram redistribution rights. Not an approved Premium source.
- Public exchange/regulator company disclosures and macro releases can support event-led research posts, but use documented feeds/terms only; do not automate prohibited website scraping or infer permission from public visibility.

## Required implementation stages

### Stage A — source adapter and permission gate (must precede numerical publishing)

- Prefer one source or a set of sources with written permission for automated access, storage, commercial use, derived charts and the exact paid/private Telegram display model.
- A free-to-view page, public API, broker API, authorised vendor status, software MIT licence, or no-API-key endpoint is not by itself a data redistribution licence.
- Store provider, source URL, instrument, exchange, timeframe, observation timestamp, retrieval time, licence reference, attribution and provenance hash with each observation.
- Reject stale/missing timestamps, gaps, inconsistent OHLC, impossible highs/lows and unexpected session dates.
- If commercial redistribution permission cannot be demonstrated, keep numerical posts disabled. Do not silently fall back to scraped HTML, Yahoo Finance, TradingView screenshots or broker personal-use APIs.

### Stage B — original Bullseye rendering

- Create 1080×1350 feed graphics and 1080×1920 vertical video scenes.
- Render candles, volume, OHLC, percentage change, intraday range, support/resistance context and indicator panels only from validated, permitted numeric payloads.
- Add only the approved Bullseye logo/wordmark, house theme, source timestamp and compact attribution.
- Do not copy source charts or remove watermarks; render independently from permitted numeric data.
- Use FFmpeg, Pillow, matplotlib and mplfinance for free local rendering. Verify dimensions, duration, audio, file size and caption/media matching.

### Stage C — research-first India market content

- Build coverage across company filings/results, corporate actions, shareholding disclosures, bulk/block deals, macro releases and sector/company explainers using official source documents and documented access methods.
- Save each research record with factual claims, as-of timestamp, primary-source links, calculation method, interpretation, uncertainty and disclaimer.
- Do not claim current FII/DII flows, options OI, max pain, PCR, India VIX or price levels unless a timestamped source with the required publication rights supports them.
- Where no suitable current event exists, use an original educational explainer rather than inventing a market update.

### Stage D — separate Premium auto-publisher

- Create a distinct Premium queue and publisher; do not reuse Free approval IDs or the Free channel chat ID.
- Require `PREMIUM_TELEGRAM_AUTOPUBLISH=true`, exact `PREMIUM_TELEGRAM_CHAT_ID`, destination title verification, source-rights preflight, data QA, editorial QA, media QA and duplicate-safe delivery.
- Persist one idempotency key and Telegram message ID per post. On ambiguous delivery, mark unknown and require reconciliation; never retry blindly.
- Schedule up to 7–8 content slots over the Indian trading day only when useful, verified material exists. A closing report must wait until official closing information is available.
- Use a separate concurrency group and Premium state file so Free approval/polling cannot consume Premium state.

### Stage E — official-source research alerts (implemented in the current branch)

- Separate workflow: `.github/workflows/premium_official_briefs.yml`.
- Official RSS sources: SEBI press releases/circulars/orders and RBI press releases.
- Runs at 09:30, 12:00, 14:30 and 17:30 IST, Monday–Friday; at most two new alerts per run (up to seven per IST day only when eligible items exist).
- Uses RSS headline, official link and publication timestamp; no full article scraping, no market-price data and no fabricated price interpretation.
- Renders original 1080×1350 Bullseye cards and publishes only to `PREMIUM_TELEGRAM_CHAT_ID`.
- Separate deduplication/delivery state; ambiguous sends are marked unknown and never automatically retried.
- Existing daily evergreen lesson remains separate. Free channel approvals are unchanged.
- This provides official-source research alerts, not the requested numerical market feed or full deep-research OHLC reports.

## Explicit non-goals

- Do not disable Free owner approval.
- Do not auto-publish Free posts.
- Do not publish Premium content to the Free destination.
- Do not buy an API plan, exchange licence, AI subscription, domain or media service without explicit user approval.
- Never expose bot tokens, Supabase service-role keys, LLM keys or personal account data in source files or logs.
