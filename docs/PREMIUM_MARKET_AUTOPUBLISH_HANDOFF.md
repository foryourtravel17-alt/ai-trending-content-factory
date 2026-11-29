# Premium Market Auto-Publishing — Implementation Handoff

## Product requirement

Build Bullseye Theory Premium as a separate Telegram destination and policy from Free.

- Premium target: \`PREMIUM_TELEGRAM_CHAT_ID\` only.
- Target cadence: 7–8 useful posts per trading day, not filler.
- Coverage: NIFTY 50 and BANK NIFTY daily movement, numerical original charts, market structure, verified sector/breadth context, derivatives context only when licensed, and original educational image/video explainers.
- Premium publishing is automatic only after data/licence, editorial and technical QA. No owner approval button.
- Use only original Bullseye Theory artwork: obsidian/navy, neon lime, metallic gold and the approved Bullseye logo. Do not reuse source screenshots, templates, chart watermarks or third-party logos.
- Captions must be substantive, timestamped and source-linked. Separate observed facts, calculations, interpretations and illustrative scenarios.
- Never manufacture a market move or a post to fill a quota.

## Current repository findings

1. \`.github/workflows/premium_daily_autopublish.yml\` currently sends one rotating evergreen lesson daily. \`scripts/premium_telegram.py\` is text-only; it is not the requested market-data/chart/video publisher.
2. The general market factory is in \`agents/scout.py\`, \`agents/analyst.py\`, \`agents/charts.py\`, \`agents/card.py\`, \`agents/copy.py\` and \`src/orchestrator.py\`.
3. \`agents/scout.py\` currently fetches hourly candles using \`yfinance\` for \`^NSEI\` and \`^NSEBANK\`. This is not proof of permission to redistribute derived index prices inside a paid Premium membership. Do not publish these numerical feeds to Premium until written commercial permission is confirmed.
4. The latest inspected weekday market run checked 13 instruments; NIFTY 50 and BANK NIFTY were neutral and intentionally skipped. Do not override neutral-signal guards to fill a quota.
5. The latest inspected market run had \`LLM_ENABLED=false\` and an empty LLM API key. Deep research through an LLM is not currently configured; do not assume a paid API or secret exists.
6. The existing Premium destination preflight succeeded and the current daily text publisher sent one evergreen lesson (message ID 48). Preserve exact Premium destination checking and keep it separate from Free.

## Required implementation stages

### Stage A — licensed source adapter (must precede numerical publishing)

- Find a free or zero-cost source whose licence expressly permits automated derived charts, captions and redistribution inside a paid/private Telegram membership.
- A free-to-view page, public API, workstation plan, or CC licence for an analytics dataset is not automatically a licence for underlying NSE/NFO prices.
- Store source, source URL, instrument, exchange, timeframe, observation timestamp, retrieval time, licence reference, attribution and data hash with each observation.
- Reject stale/missing timestamps, gaps, inconsistent OHLC, impossible highs/lows and unexpected session dates.
- If commercial redistribution permission cannot be demonstrated, keep numerical index posts disabled. Do not silently fall back to scraped HTML, Yahoo Finance, TradingView screenshots or broker personal-use APIs.

### Stage B — original Bullseye rendering

- Create 1080×1350 feed graphics and 1080×1920 vertical video scenes.
- Render candles, volume, OHLC, percentage change, intraday range, support/resistance context and indicator panels from validated numbers.
- Add only the approved Bullseye logo/wordmark, house theme, source timestamp and compact attribution.
- Do not copy source charts or remove watermarks; render independently from the permitted numeric payload.
- Use FFmpeg, Pillow, matplotlib and mplfinance for free local rendering. Verify dimensions, duration, audio, file size and caption/media matching.

### Stage C — deep research captions

For each post, save the research record with factual data, as-of timestamp, source references and what each supports, formulas, base/bullish/bearish interpretations, invalidation/uncertainty notes and disclaimer.

Do not claim current FII/DII flows, options OI, max pain, PCR or India VIX unless the source provides a timestamped current value with redistribution rights.

### Stage D — separate Premium auto-publisher

- Create a distinct Premium queue and publisher; do not reuse Free approval IDs or the Free channel chat ID.
- Require \`PREMIUM_TELEGRAM_AUTOPUBLISH=true\`, exact \`PREMIUM_TELEGRAM_CHAT_ID\`, destination title verification, licence preflight, data QA, editorial QA, media QA and duplicate-safe delivery.
- Persist one idempotency key and Telegram message ID per post. On ambiguous delivery, mark unknown and require reconciliation; never retry blindly.
- Schedule up to 7–8 content slots over the Indian trading day only when useful, verified material exists. The close report must wait until closing data is available.
- Use a separate concurrency group and Premium state file so Free approval/polling cannot consume Premium state.

## Explicit non-goals

- Do not disable Free owner approval.
- Do not auto-publish Free posts.
- Do not publish Premium content to the Free destination.
- Do not buy an API plan, exchange licence, AI subscription, domain or media service without explicit user approval.
- Never expose bot tokens, Supabase service-role keys, LLM keys or personal account data in source files or logs.
