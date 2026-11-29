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
