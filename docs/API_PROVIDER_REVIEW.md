# Public API Directory Review — Bullseye Theory

Reviewed: 2026-12-03

## Decision

Use [public-apis/public-apis](https://github.com/public-apis/public-apis) as a discovery index only. Do not install it as a runtime dependency and do not treat an entry as an API guarantee. Verify each provider's official documentation, exchange coverage, free-tier limits, uptime, freshness, and redistribution rights before integration.

## Candidate found: Marketstack

The repository's Finance category lists [Marketstack](https://marketstack.com/) for real-time, intraday, and historical market data.

Official provider information reviewed:
- [Marketstack pricing and product page](https://marketstack.com/): free tier advertises 100 requests per month and free end-of-day data.
- [Marketstack API documentation](https://docs.apilayer.com/marketstack/docs/api-documentation): intraday intervals include 15 minutes and 1 hour, but intraday coverage is limited to US tickers on IEX; intraday access is not part of the free plan.

### Bullseye fit

| Requirement | Finding |
|---|---|
| NIFTY 50 / BANK NIFTY | Not verified as supported on the free tier |
| 15-minute / 1-hour intraday | Endpoint intervals exist, but free access and Indian-index coverage are not established |
| Free recurring automation | Not suitable: 100 monthly free requests are EOD-only |
| Paid-channel chart redistribution | Requires explicit provider permission; not established by a free API listing |

**Decision: do not integrate Marketstack.** It does not meet Bullseye's ₹0 budget and India intraday requirements on the documented free tier.

## Existing project safeguards

- `agents/scout.py` currently fetches hourly OHLC via `yfinance`; it rejects stale candles before creating a scenario.
- `src/market_data_contract.py` intentionally fails closed unless a provider has documented automated-access, storage, commercial-use, paid-redistribution, and derived-chart rights plus an agreement reference.
- Never bypass that contract to force a provider into Premium publishing.
- Synthetic chart fixtures remain test/education examples and must never be labelled as live market data.

## Next provider evaluation checklist

Before adding any candidate, record:
1. Official provider documentation and applicable exchange/instrument coverage.
2. Exact free-tier quota and whether intraday history is included.
3. 15m and 1h candle availability for NIFTY 50 and BANK NIFTY.
4. Timestamp timezone, candle completion semantics, volume quality, and stale-data behavior.
5. Automated access, storage, commercial use, derived-chart and paid redistribution rights.
6. A mocked adapter test and provenance validation through `src/market_data_contract.py`.

No paid plan, new secret, provider integration, or change to the current market-data source is authorized by this review.
