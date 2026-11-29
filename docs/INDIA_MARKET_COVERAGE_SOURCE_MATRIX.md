# India Market Coverage — Source and Rollout Matrix

Updated: 29 November 2026

## Product coverage

Bullseye Theory Premium should be India-market-wide. Coverage is enabled per instrument/segment only when a documented source and the required use rights are available.

| Segment | Intended coverage | Data/content needed | Current position |
|---|---|---|---|
| NSE cash equities | Broad liquid universe, not just NIFTY 50 | OHLC, volume, breadth, corporate filings | Commercial redistribution needs source agreement |
| BSE cash equities | Broad listed universe | OHLC, volume, corporate filings | BSE data products are tariffed for equity display |
| Indices | NIFTY family, SENSEX and sector indices | Index OHLC, constituents, breadth | Index data has separate exchange/vendor rights |
| Equity derivatives | Stock/index futures and options | OHLC, OI, volume, expiry/contract master | Needs F&O segment rights; no broker personal-use API |
| Commodities | BSE commodity derivatives, MCX, NCDEX where available | OHLC, volume, contract metadata | BSE tariff says commodity derivatives currently free of charge; Telegram redistribution still needs written confirmation |
| Currency | Exchange-traded currency derivatives | OHLC, contract metadata | Separate segment permissions required |
| Company intelligence | Results, announcements, corporate actions, shareholding, board meetings, bulk/block deals | Primary filings and verified summaries | Can be developed as a research-first stream from official documents with permitted access methods |
| Macro context | RBI, SEBI, government releases and official statistics | Policy releases, macro series, event calendar | Use primary-source citations; distinguish macro facts from market prices |

## Candidate assessment

### 1. NSE Data / authorised vendors
NSE offers real-time, snapshot and delayed data products and publishes an authorised real-time vendor list. NSE's data policy requires a relevant agreement describing how the subscriber receives, handles, disseminates and redistributes data; commercial data is priced and redistribution is restricted to what the agreement allows. Being on the vendor list is not the same as granting Bullseye a redistribution right.

Official references:
- https://www.nse.in/static/market-data/real-time-data-subscription
- https://betanseapi.nseindia.com/static/market-data/nse-data-policy
- https://nsearchives.nseindia.com/web/sites/default/files/inline-files/List_of_Authoized_Vendors.pdf

### 1A. TrueData API — authorised vendor, but paid-channel rights not included by default

TrueData currently describes itself as an authorised NSE/BSE/MCX market-data vendor and advertises a free Workspace with 15-minute delayed data. That Workspace offer is not proof of programmatic API access or permission to republish the data in Bullseye. Its API terms state that data is for the subscriber's personal/proprietary use and must not be shared, transmitted, redistributed, displayed or made available to third parties. Public display, commercial use and redistribution require prior written approval and the relevant exchange permissions. TrueData's pricing page also says Velocity plans do not include API access; API access requires a separate application, compliance review and approval.

Decision: TrueData is a vendor to approach for a written, product-specific permission matrix and quote, not an enabled or approved Bullseye source. The written response must explicitly cover automated API access, storage, derived chart/signal display, commercial use, the website audience and paid/private Telegram distribution. A free Workspace or trial is not sufficient. Do not connect it to Premium until the agreement and any exchange approvals are received and reviewed.

Official references:
- https://www.truedata.in/products/marketdataapi
- https://www.truedata.in/market-data-apis
- https://www.truedata.in/information/pricing
- https://www.truedata.in/

### 2. BSE Information Products
BSE's February 2025 tariff sheet describes real-time, intraday snapshot/delayed, EOD and historical products. It lists equity/index display products with substantial fees, including 15-minute delayed options. The tariff sheet contains a note that commodity derivatives are currently free of charge. However, BSE's current self-service data portal requires registration/KYC, selection of data plans, pricing/agreement steps and payment before access; it does not establish a no-cost paid-Telegram redistribution route. Treat commodity data as an enquiry candidate only, not as an available free feed. Obtain written confirmation of the exact medium, audience, delay, derived-chart and attribution conditions.

Official reference:
- https://www.bseindia.com/downloads1/Information_Products_Pricing_Sheet.pdf
- https://marketdata.bseindia.com/

### 3. TejHQ
Current terms (updated 26 November 2026) say personal use is free, commercial use requires Pro at ₹4,999/month, raw data redistribution is prohibited, and TejHQ has no NSE/BSE exchange data licence or written exchange clarification. It says derived research/charts that do not allow dataset reconstruction may be published under its terms, but exchange terms still apply. Therefore it is not a qualifying free Premium feed and is not approved without further written rights confirmation.

Official reference:
- https://tejhq.dev/data-terms

### 4. Upstox API
The API usage policy says market data is for private use and prohibits showing it to users of a website/app/platform, including paid or educational platforms. Not eligible for Premium publishing.

Official reference:
- https://upstox.com/developer/api-documentation/api-usage-policy/

### 5. Symphony XTS market-data API
Technical documentation describes NSE/BSE cash and derivatives segments and 15-minute/60-minute OHLC. Access requires broker API registration, approval and credentials. The API documentation does not establish the paid Telegram redistribution permission needed by Bullseye. Treat as technically capable but rights-unverified.

Official reference:
- https://developers.symphonyfintech.in/doc/apimarketdata/

### 7. Public company/regulator information
SEBI's equity cash-market resource page links to official NSE/BSE reports for security-wise price-volume, historical highs/lows, bulk/block deals and market statistics. These are useful discovery points for primary-source research. Public visibility does not grant automated scraping or market-data redistribution rights; use only documented feeds or approved access.

Official reference:
- https://www.sebi.gov.in/curation/equity_cash_market.html

### 6. NSE official corporate RSS — research-alert source

NSE's official RSS directory lists feeds for corporate announcements, annual reports, board meetings, corporate actions, financial results, integrated filings, insider trading, shareholding patterns, circulars and other filing categories. The directory describes RSS as a syndication format for headlines and says subscribers can receive updates without repeatedly visiting the site.

Bullseye's Premium code has these categories configured as future candidates, but the workflow skips all NSE feeds by default:
- Corporate announcements: https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml
- Financial results: https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml
- Board meetings: https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml
- Corporate actions: https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml
- Circulars: https://nsearchives.nseindia.com/content/RSS/Circulars.xml
- Shareholding patterns: https://nsearchives.nseindia.com/content/RSS/Shareholding_Pattern.xml
- Annual reports: https://nsearchives.nseindia.com/content/RSS/Annual_Reports.xml

The NSE RSS directory documents syndication and automatic headline updates. However, NSE's current Terms of Use prohibit systematic or automated data collection on/in relation to its website and prohibit reproducing, transmitting, storing, disseminating or distributing website content without prior written permission. The RSS page does not override these terms or grant a paid-channel commercial licence. The workflow therefore does not fetch NSE feeds unless `NSE_RSS_PREMIUM_REUSE_APPROVED=true` is deliberately set after written permission from NSE. Do not set that flag until the permission explicitly covers automated RSS fetching, headline/link display in a paid/private Telegram channel, derived editorial commentary, retention and attribution. No full filings/PDFs should be copied.

Official RSS directory:
- https://www.nseindia.in/static/rss-feed
- https://www.nse.in/static/nse-terms-of-use

### 8. Community wrappers and broker APIs

- **0xramm/Indian-Stock-Market-API:** its own project description says the service uses Yahoo Finance. The repository's MIT licence covers the wrapper code, not Yahoo Finance's underlying data rights. No documented permission was found for automated commercial use, paid Telegram display, derived charts or raw-data redistribution. Do not connect it to Premium.
- **nsetools, nsepython and NseIndiaApi:** unofficial Python wrappers around NSE website pages/endpoints. A wrapper's open-source code licence does not grant NSE data rights. NSE Terms of Use prohibit systematic or automated data collection and restrict commercial reproduction/distribution without prior written permission. Do not schedule these wrappers or build cookie/header workarounds.
- **Upstox API:** its current API usage policy expressly limits market data to private use and prohibits display to users of paid or educational platforms. Not eligible for Premium.
- **NSE MCP:** the official page describes its access as informational and not for commercial purposes; it does not grant commercial exploitation rights.

Decision: none of these is a qualifying free paid-Telegram market-data source.

References:
- https://github.com/0xramm/Indian-Stock-Market-API
- https://github.com/vsjha18/nsetools
- https://pypi.org/project/nsepython/
- https://github.com/BennyThadikaran/NseIndiaApi
- https://www.nse.in/static/nse-terms-of-use
- https://upstox.com/developer/api-documentation/api-usage-policy/
- https://www.nseindia.com/nse-mcp

## SEBI educational price-data rule — effective 1 July 2026

SEBI Circular HO/47/17/12(11)2025-MRD-POD3/I/11107/2026 (8 May 2026) sets a 30-day lag for both sharing and using market price data for investor-education/awareness activities. The educational sharing route is conditioned on **no monetary incentive to participants**, an appropriate legal agreement between the market infrastructure institution/intermediary and the recipient, and due diligence/audit-trail provisions. A solely educational entity must not use price data from the preceding 30 days to identify/display a security in a way that indicates a future price, advice or recommendation. The narrow one-day exception is for NISM's simulation lab only.

A paid/private Telegram membership must **not** assume it qualifies for the no-monetary-incentive educational exception. A 30-day delay alone does not solve this. Obtain written legal/compliance confirmation and any required exchange agreement before using delayed exchange prices in the paid product.

Official circular:
- https://www.sebi.gov.in/sebi_data/attachdocs/may-2026/1778242522289.pdf

## Immediate implementation decision

1. Keep the provider-neutral market-data contract as the single gate for all exchanges and instruments.
2. Do not enable Yahoo Finance, NSE website scraping, broker personal-use APIs or any source whose paid-channel rights are unproven.
3. Build the Premium editorial queue around official company filings, results, corporate actions, macro releases and original educational explainers. Each post must retain primary-source links and an as-of time.
4. Build/test original chart rendering with synthetic fixtures marked DEMO only. Synthetic fixtures must never reach Telegram.
5. Keep numerical market-data publishing disabled until a provider agreement explicitly covers automated access, storage, commercial use, derived charts and the private/paid Telegram medium.
6. No vendor signup, paid plan, exchange licence or purchase without the owner's explicit approval.

## Editorial trust standard

- Every market-related claim links to its primary source.
- Every number has an as-of timestamp and a clear unit.
- Clearly label reported facts, calculations, analysis and illustrative scenarios.
- No fake live prices, unverified FII/DII flows, OI, PCR, max pain, India VIX or signals.
- No "guaranteed", "sure-shot" or easy-money claims.
- Publish fewer posts rather than padding the 7–8 post target with unsupported claims.
