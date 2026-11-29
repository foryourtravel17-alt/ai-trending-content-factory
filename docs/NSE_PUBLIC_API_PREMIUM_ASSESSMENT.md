# NSE Public API Candidate Assessment — Bullseye Theory Premium

**Assessment date:** 29 November 2026  
**Candidate supplied:** `https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%2050`  
**Decision:** Do not integrate this endpoint into an automated Premium publisher unless NSE provides written permission / an applicable data licence.

## 1. Technical assessment

The URL is an NSE website API route, not a documented public commercial redistribution API contract. A browser-accessible or unauthenticated endpoint does not itself grant an API service level, permission for scheduled extraction, permission to retain data, or permission to redistribute values and derived charts to Telegram subscribers.

The supplied example is also incomplete as a production integration:
- It does not establish a supported API contract, authentication/session lifecycle, rate limits, uptime, schema versioning, or change-notice policy.
- It does not establish a historical OHLC candle endpoint suitable for reproducible 15m/1h chart rendering.
- The sample assumes every item has a `symbol` and `price` field and does not validate timestamps, missing constituents, session status, stale data, or partial responses.
- The shell pipe shown does not call Telegram's Bot API correctly; `telegram-send` would require a separately installed/configured tool and should not receive unvalidated raw API output.

**Do not probe or scrape the endpoint as a scheduled job while its website terms prohibit automated collection.** This assessment is based on published terms and policy, not on a live scrape or a test request.

## 2. Published restrictions checked

### NSE website Terms of Use
NSE's Terms of Use prohibit systematic or automated data collection (including scraping, data mining, extraction and harvesting) on or in relation to its website. They also restrict copying, storing, publishing, displaying, distributing, selling or otherwise using website content without prior written permission.

Source: https://www.nse.in/static/nse-terms-of-use

### NSE Data Sharing & Usage Policy
NSE's data policy says commercial market data is provided under a relevant agreement at a Board-approved price and that subscribers may not redistribute market data except as agreed in that agreement.

Source: https://www.nseindia.in/static/market-data/nse-data-policy

### SEBI educational-data circular effective 1 July 2026
SEBI Circular HO/47/17/12(11)2025-MRD-POD3/I/11107/2026 (8 May 2026) sets a 30-day lag for price data shared and used for investor education/awareness, requires an appropriate legal agreement and audit trail, and conditions the educational sharing route on there being no monetary incentive to participants. Its clarification also restricts a solely educational entity from using preceding-30-day price data to name/display securities in a way indicating future price, advice or recommendation.

Source: https://www.sebi.gov.in/sebi_data/attachdocs/may-2026/1778242522289.pdf

A paid/private Premium membership should **not** assume it qualifies for this no-monetary-incentive educational route. Obtain written legal/compliance confirmation before using any such exception.

## 2A. Community wrapper proposed by the owner: 0xramm/Indian-Stock-Market-API

The repository describes itself as a free REST wrapper using Yahoo Finance. Its MIT licence applies to the wrapper code only; it does not grant rights in Yahoo Finance data or any upstream exchange data. The public README does not establish commercial/paid-channel redistribution permission, a supported 15m/1h OHLC contract for the intended instruments, or rights to create and publish derived charts to Premium members.

Decision: do not connect this wrapper to scheduled Premium publishing. “No API key”, “free”, or “MIT” does not establish data redistribution rights. The same rule applies to unofficial wrappers such as nsetools, nsepython and NseIndiaApi.

## 3. Bullseye implementation decision

- Do not add the NSE website endpoint to GitHub Actions, cron jobs, Render, Cloudflare Workers, or Telegram publishing.
- Do not build a cookie/header workaround to bypass access controls or anti-bot protections.
- Do not fall back to Yahoo Finance, TradingView screenshots, broker personal-use APIs, or scraped third-party charts for paid redistribution.
- Do not publish numeric NIFTY 50 / BANK NIFTY prices, OHLC, derived levels, or charts to Premium from this candidate.
- Keep the existing Free approval flow and Premium destination separation unchanged.
- Keep the existing evergreen Premium educational lesson workflow separate; it is not a market-data feed.

## 4. What is safe to build now

The downstream pipeline can be developed and tested independently of a live feed, using synthetic fixtures or a dataset whose redistribution rights are documented:
1. A provider-neutral data adapter interface with explicit source, instrument, exchange, interval, observation timestamp, retrieval timestamp, licence reference and provenance hash.
2. Strict OHLC validation: timestamp/session checks, missing candles, duplicate bars, OHLC bounds, volume sanity and staleness rejection.
3. Original Bullseye renderers (navy/obsidian, neon lime, metallic gold; no source screenshots or third-party watermarks).
4. Caption/research records that separate observed facts, calculations, interpretation and uncertainty.
5. A Premium queue with destination verification, QA gates, idempotency and fail-closed publishing.

Synthetic test data must be visibly marked as synthetic and must never be published as current market data.

## 5. Acceptance criteria before a real provider is enabled

A provider is eligible only after all of the following are documented:
- Written licence / terms explicitly allow automated access for the intended application.
- Written permission covers storage, chart rendering, derived outputs and redistribution to a paid/private Telegram membership, including the intended audience and territories.
- Permitted instruments, exchanges, data types, latency, historical depth, rate limits, attribution and retention are clear.
- Provider gives a stable API contract and a support/contact route.
- Compliance review confirms the proposed content and membership model are permitted.

No paid plan, data licence, vendor signup, or purchase is authorised by this assessment. Ask the user before any paid commitment.

## 6. Useful follow-up research request for Venice AI

Ask Venice AI to identify only sources that can provide written evidence of **zero-cost or genuinely free-tier commercial redistribution rights** for Indian exchange data inside a paid/private Telegram membership. Require the exact licence/terms clause, permitted data fields, latency, retention, derived-chart rights, redistribution rights, rate limits and API documentation. Reject any answer that relies only on “free”, “no API key”, GitHub MIT licence for wrapper code, public webpage access, or personal-use broker API terms.

If no source meets every condition, Venice must say “no qualifying free source found” rather than inventing a workaround.
