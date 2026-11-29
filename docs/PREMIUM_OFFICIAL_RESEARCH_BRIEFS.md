# Premium Official Research Brief Automation

## What is implemented

The separate workflow `.github/workflows/premium_official_briefs.yml` checks SEBI and RBI official RSS feeds four times on Indian weekdays. Seven NSE corporate RSS categories are configured as future candidates but remain disabled until written permission is recorded:

- SEBI: https://www.sebi.gov.in/sebirss.xml — press releases, circulars, orders and rulings.
- RBI: https://rbi.org.in/pressreleases_rss.xml — RBI press releases.
- NSE (disabled): corporate announcements, financial results, board meetings, corporate actions, circulars, shareholding patterns and annual reports via the RSS feeds listed in NSE's official RSS directory.

The RBI RSS landing page explicitly describes RSS as a mechanism for automatic updates and links to press releases, notifications and speeches. SEBI describes its feed as headlines, links and summaries for press releases, circulars and orders.

Each run:
1. Reads RSS entries only; it does not scrape the full exchange website or download price data.
2. Accepts HTTPS links only from official SEBI/RBI host allowlists. NSE feeds are not fetched unless `NSE_RSS_PREMIUM_REUSE_APPROVED=true` is set after written permission.
3. Requires a timezone-aware publication date within the last 72 hours.
4. Filters unrelated RBI headlines and deduplicates by a SHA-256 key. If later approved, NSE corporate feeds are prioritized by results/corporate actions/circulars.
5. Produces an original 1080×1350 Bullseye Theory card with the source and timestamp.
6. Adds a short, cautious context line based on the headline category, without claiming a price move or trading signal.
7. Sends at most two new posts per run to `PREMIUM_TELEGRAM_CHAT_ID`.
8. Stores delivery state separately in `data/premium_official_brief_state.json`. Ambiguous Telegram delivery is marked unknown and never blindly retried.

Schedule: 09:30, 12:00, 14:30 and 17:30 IST, Monday–Friday. The four slots can send at most seven official-source alerts per IST day when enough new eligible items exist. Combined with the existing daily evergreen lesson, the system can deliver up to eight useful Premium posts/day. The workflow deliberately sends nothing when there are no new qualifying items. The existing daily evergreen Premium lesson remains separate.

## What this does not do

- It is not an NIFTY/BANK NIFTY, NSE/BSE equity, F&O, commodity or currency price feed.
- It does not produce 15m/1h OHLC charts, OI, PCR, max pain, FII/DII flow or live signals.
- It does not fetch or republish full source articles or attachments. It uses the RSS headline, source URL and timestamp with original Bullseye framing.
- NSE's RSS directory documents syndication, but NSE's Terms of Use also require prior written permission for commercial reproduction/distribution and prohibit systematic automated collection on the website. Therefore NSE feeds are configured but disabled by default. Do not enable them until NSE confirms the exact automated collection and paid Telegram headline/link use in writing.
- It does not promise eight posts on quiet news days.
- It does not use an LLM key or incur an AI/API subscription.
- It does not change the Free channel approval system or use the Free chat ID.

## Operational safeguards

- Scheduled execution is the only path with auto-publish enabled. Manual dispatch defaults to dry-run.
- Before a scheduled send, `scripts/telegram_destination_check.py` checks bot identity, Premium chat resolution and posting rights. It sends no test message.
- The exact Premium destination must remain configured in `PREMIUM_TELEGRAM_CHAT_ID`.
- No token or chat ID is written to repository state or logs.
- If a Telegram timeout/network error makes delivery ambiguous, state becomes `unknown`; do not resend until the channel is manually reconciled.
- RSS source links are primary references. This workflow is an official-source alert service, not a licensed exchange price-data feed.

## Remaining blocker for numeric market charts

All numeric market-price feeds remain disabled for Premium until a provider contract explicitly covers automated access, storage, commercial use, derived charts and the private/paid Telegram medium. The provider-neutral contract in `src/market_data_contract.py` remains the gate. Synthetic chart fixtures may be used only in previews/tests and must be labelled DEMO.
