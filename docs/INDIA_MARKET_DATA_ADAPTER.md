# Bullseye Theory — India Market Data Adapter

Status: adapter contract implemented; no Indian live-data provider enabled.

## Pilot universe

The initial pilot registry is `config/india-watchlist.json`. It contains ten NSE cash-equity symbols for engineering validation only. It is not the full Indian market universe, does not guarantee exchange coverage, and does not activate a data feed.

## Supported product intervals

The Bullseye Levels contract remains limited to completed **15m** and **1h** candles. The Indian adapter must normalize provider timestamps and intervals to this contract before calling the indicator engine.

## Provider contract

Every provider integration must supply:
- provider name and a stable licence reference;
- explicit rights for automated access, storage, derived chart generation, commercial use and redistribution;
- explicit permission for the intended destination (including paid/private Telegram where applicable);
- permitted exchange and segment lists;
- source timestamp, retrieval timestamp, instrument identity and interval;
- a stable documented API contract and support route.

`lib/market-data.mjs` implements the fail-closed rights and candle-quality boundary. It rejects missing rights, unlicensed channels/exchanges/segments, malformed OHLC, duplicate or unordered timestamps, interval gaps, stale data and future timestamps.

## Rollout sequence

1. Keep the provider disabled until the owner approves a documented licence and any cost.
2. Implement the provider adapter without changing the shared Bullseye Levels rules.
3. Normalize data to chronological completed candles and preserve provenance.
4. Run fixed-fixture tests plus 15m/1h parity tests against the same candles.
5. Validate one symbol (RELIANCE) before enabling the ten-symbol pilot.
6. Expand to the full eligible NSE/BSE cash universe and derivatives only after segment-specific rights are documented.
7. Enable numerical Telegram publishing only after compliance and destination checks pass.

## Fail-closed behavior

No provider configured or no sufficient rights means **DATA_SOURCE_NOT_CONFIGURED** / **NO_TRADE**. Synthetic fixtures are test-only and must never enter a live chart or Telegram publisher. A free endpoint, public webpage, MIT wrapper licence or personal-use broker API is not proof of paid redistribution rights.

No vendor signup, licence purchase or paid subscription is authorized by this implementation.

## Provider research (29 Nov 2026)

- **NSE Data & Analytics** is the official source route for NSE market-data products. NSE lists real-time, historical, snapshot and delayed products, and points customers to authorized vendors for live feeds. Commercial use and redistribution are governed by the subscriber agreement; do not assume a public webpage or delayed file is free for republication.
- **TrueData** is a practical authorized-vendor candidate for an API integration: its API page lists Node.js, REST/WebSocket connectivity and NSE EQ, NSE indices, NSE F&O, BSE and MCX segments. Its API intake explicitly asks applicants to contact sales for public display or redistribution use cases. A free sandbox/trial is not proof of production redistribution permission.
- **Upstox broker API is not an acceptable data source for this product's end users**: its published policy prohibits third-party redistribution and educational/paper-trading platform display of its market data.

### Decision

TrueData is the first vendor to request a written quote and a written permission matrix from, while retaining NSE Data as the direct-source fallback. No account was created, no credentials were requested, no subscription was purchased, and no vendor was integrated. The product owner must approve any cost and the exact public website / paid Telegram / derived-signal use in writing before enabling the provider.

### Server and Telegram safety

- Binance is explicitly restricted to `config/crypto-watchlist.json`; NSE/BSE symbols are rejected by the Binance adapter.
- `GET /api/indicator/:symbol/:timeframe` is read-only and never sends Telegram messages.
- Publishing requires `POST /internal/publish/indicator`, a private `BULLSEYE_PUBLISH_TOKEN`, and `BULLSEYE_TELEGRAM_PUBLISH_ENABLED=true` plus Telegram credentials. The endpoint uses a constant-time bearer-token comparison and a 4 KB request-body cap.
- Historical signals whose candle closed before the current process started are suppressed, preventing a routine server restart from replaying the last historical alert. In-process duplicate sends are suppressed. For exactly-once delivery across process restarts, add a durable idempotency store before production use.
- Do not enable Telegram publishing until the data source and delivery rights for the intended audience are documented.

## Parity test limitation

The Node.js CI suite verifies the shared deterministic calculations and static Pine contract, but it does not execute the TradingView Pine runtime. Live chart bar availability can differ by one forming candle during market hours. Final parity sign-off therefore requires exporting the same 500 completed candles and comparing the Node.js and Pine outputs on those exact candles in TradingView.
