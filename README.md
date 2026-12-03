# Bullseye Theory — Telegram-only Content Factory

This repository runs the Bullseye Theory social-content pipeline with free GitHub Actions workflows. Telegram is the only social publishing destination. Facebook and Instagram are disconnected: no Meta Graph API calls, Instagram credentials, Instagram publishing, Facebook publishing, or Instagram health checks are part of this automation.

Before adding real customer or private operational data, restrict this repository to private visibility. No paid social scheduler, TradingView Pro plan, or paid image host is required.

## Publishing policy

**Free-channel daily learning posts are a separate, pre-authorized educational stream:** three evergreen lessons publish automatically each day to `@bullseye_theory` at 08:00, 13:00 and 19:00 IST. These posts contain no live market levels, buy/sell calls or personalized recommendations. Free market-signal cards and generated educational Reels remain behind the existing owner-approval process; automated checks do not count as owner approval. Premium chart lessons publish separately to the private Premium channel.

1. GitHub Actions generates market cards or educational Reels.
2. Free market cards are sent as private Telegram photo drafts with per-signal APPROVE / REJECT buttons.
3. Three original educational Reels are generated before noon, uploaded to the existing Supabase `REELS` media bucket and registered as pending.
4. At 12:00 PM IST, one Telegram message lists eligible Reels with preview links and one APPROVE ALL / REJECT ALL decision.
5. The Telegram approval poller checks callbacks every five minutes and applies one batch decision to the exact Reel IDs.
6. Only Reels in the persisted, authorized, approved batch can be sent to the `@bullseye_theory` Telegram channel. The separate evergreen Free learning workflow posts three short lessons daily without using the market-signal or Reel approval queues.
7. Telegram message IDs and batch manifests block duplicates or ambiguous delivery outcomes.

Rejected, stale, unapproved, failed-safety, or ambiguous items are not automatically published. No workflow is allowed to bypass the Telegram owner approval step.

## Schedules (India time)

| Workflow | Schedule | Output |
|---|---|---|
| Daily NIFTY / BANK NIFTY SMA20 + volume observation | Monday–Friday, 08:00 | Previous completed daily candle → private Telegram approval |
| Autonomous Market Content Factory | Monday–Friday, 09:15, 11:15, 13:30, 15:45 | Intraday market cards → private Telegram approval |
| Bullseye Daily Educational Reel Draft | Daily, 07:15, 09:00, 10:30 | Render and queue three Reel drafts; no per-Reel approval messages |
| Bullseye Free Channel — 3 Daily Lessons | Daily, 08:00, 13:00, 19:00 | Three evergreen educational lessons to `@bullseye_theory` |
| Bullseye Free Channel Delivery Recovery | Daily, 09:15, 14:15, 20:15 | Duplicate-safe recovery only when a scheduled slot has no delivery receipt |
| Bullseye Daily Free Reel Batch Approval | Daily, 12:00 | One combined private Telegram approval for eligible daily Reels |
| Market Signal Approval Poller | Every 5 minutes | Process authorized Telegram APPROVE / REJECT callbacks |
| Weekly P&L and Telegram report | Friday, 22:00 | Private Telegram scenario report |
| Daily automation report / watchdogs | Existing configured schedules | Private Telegram status and failure notices |

Market workflow manual dispatch defaults to `dry_run=true`. A dry run generates and validates content but sends no approval request and makes no public post.

## Required GitHub Actions secrets

Open **Repository → Settings → Secrets and variables → Actions**.

Required:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID` — the owner's private Telegram chat for approvals and reports
- Free-channel destination is the public username `@bullseye_theory`; no extra channel-ID secret is required
- `TELEGRAM_APPROVER_USER_IDS` — owner Telegram numeric user ID, recommended for an explicit allowlist
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`

Supabase is used only as durable media storage for educational Reel MP4s. The existing `REELS` bucket must stay public-read so Telegram can fetch the approved video URL; uploads use the service-role key inside GitHub Actions. Market-card photos are uploaded directly from the workflow runner to Telegram.

### Telegram setup

1. Start a private chat with the approval bot and send `/start`.
2. Add the same bot as an administrator to `@bullseye_theory` with permission to post messages.
3. Ensure `TELEGRAM_CHAT_ID` points to the owner's private approval chat (not the public channel).
4. Set `TELEGRAM_APPROVER_USER_IDS` to the numeric Telegram user ID allowed to approve/reject. Do not put bot tokens or secret values in chat or source code.

## Safe manual test

1. Open **Actions → Autonomous Market Content Factory → Run workflow**.
2. Keep `dry_run=true` for a no-publish generation test.
3. For an intentional approval-queue test, dispatch with `dry_run=false`. This sends draft cards to the private approval chat; it does not publish to the channel.
4. Review each draft and press APPROVE or REJECT. After APPROVE, the five-minute poller triggers Telegram channel delivery. The separate daily Free learning posts are scheduled automatically and do not bypass the approval requirement for market cards or Reels.
5. Never use a public test-post workflow as a substitute for the private approval flow.

Educational Reel drafts can also be generated manually from **Actions → Bullseye Daily Educational Reel Draft**. The batch is sent at 12:00 PM IST; a manual batch send is available from **Actions → Bullseye Daily Free Reel Batch Approval** with explicit confirmation.

## Data and safety notes

- Market analysis uses public hourly OHLC data and may skip stale, missing-volume, or neutral setups; it never invents a signal to fill a posting quota.
- Market cards are scenarios, not personalized investment advice or guaranteed outcomes.
- Educational content uses the existing deterministic topic/script pipeline and automated safety/format checks. The checks do not independently prove factual correctness; owner review remains required.
- Approved educational Reels have a 48-hour publishing window and a three-post daily cap.
- Telegram message IDs and state markers are persisted so successful or ambiguous sends are not duplicated. Free daily lessons use a per-date/per-slot duplicate guard and a read-only bot-admin permission preflight.
- The project does not connect to a broker or execute trades.

## Repository architecture

- `agents/scout.py`, `agents/analyst.py`, `agents/charts.py`, `agents/card.py`, `agents/copy.py`, `agents/qa.py`: intraday market research, card rendering, Telegram copy, and QA.
- `scripts/daily_index_observation.py`: NIFTY / BANK NIFTY daily SMA20, volume-spike, ATR-based levels and approval drafts.
- `agents/publisher.py`: Telegram-only market draft/approval/channel delivery.
- `src/orchestrator.py`: scheduled market-content generation and approved Telegram publishing.
- `scripts/send_daily_educational_batch.py`: selects today's eligible Reels and sends one duplicate-safe approve-all/reject-all request.
- `src/telegram_process.py`: authorized callback polling, all-or-none batch decisions and durable approval-state updates.
- `src/telegram_reel_publish.py`: Telegram-only approved Reel delivery with media-integrity and duplicate checks.
- `scripts/publish_approved_educational_reels.py`: exact approved Reel IDs handed from the callback poller to the Telegram publisher.
- `scripts/upload_educational_reel.py`: uploads and verifies Reel MP4s in Supabase Storage.
- `docs/APPROVAL_MATRIX.md`: workflow-level publishing policy.

Instagram/Facebook-related GitHub secrets, if they already exist, are unused by this Telegram-only version. They can be deleted separately from GitHub Settings, but their presence does not enable any publishing integration.


## Daily NIFTY / BANK NIFTY observation

The 08:00 IST weekday workflow fetches the last 50 completed Yahoo Finance daily candles for `^NSEI` and `^NSEBANK`. It requires Close above SMA20 and current volume at least 1.5x the previous 20-session average; it labels a 20-session high close as Breakout or an SMA20 reclaim as Reversal. ATR(14) defines illustrative 1R stop, 1R/2R/3R targets. Missing or zero index volume means no signal. The workflow sends drafts only to the private owner-approval chat; public channel delivery still requires the existing authorized Telegram approval callback. Manual runs default to dry-run. Daily signals are valid for up to 96 hours to account for weekends and market holidays.
