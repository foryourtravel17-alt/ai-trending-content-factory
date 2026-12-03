# Approval Matrix

| Workflow file | Trigger | Can publish publicly without owner approval? |
|---|---|---|
| automation_failure_watchdog.yml | Schedule; workflow completion | No — alerting only. |
| daily_automation_report.yml | Daily schedule; manual dispatch | No — private report only. |
| deployment_readiness.yml | Push; manual dispatch | No — readiness checks only. |
| educational_reel_draft.yml | Three daily schedules before noon; manual dispatch | No — queues eligible Reels for the daily approval batch; no per-Reel messages or public publishing. |
| free_daily_batch_approval.yml | Daily at 12:00 IST; manual dispatch with confirm_send=true | No — sends one combined approve-all/reject-all request for eligible Free Reels; no public publishing. |
| free_channel_daily_autopublish.yml | Daily at 08:00, 13:00 and 19:00 IST; manual dispatch with confirm_publish=true | Yes — pre-authorized evergreen educational lessons only; no live market levels, buy/sell calls or personalized recommendations. |
| free_channel_delivery_recovery.yml | Daily recovery at 09:15, 14:15 and 20:15 IST | Yes — same pre-authorized evergreen slot only when the primary delivery receipt is absent; shared duplicate-safe state and concurrency; no market cards or Reels. |
| daily_index_observation.yml | Weekdays at 08:00 IST; manual dispatch defaults to dry-run | No — daily index observations go to the private owner-approval chat; public posting still requires an authorized approval callback. |
| market_approval_poll.yml | Every 5 minutes; push; market workflow completion; manual dispatch | No — Free market-signal cards retain their existing per-signal approval. |
| market_content.yml | Four weekday schedules; manual dispatch | No — market scenarios go to private Telegram for owner approval; only an explicit approval button can publish to the Telegram channel. Manual dispatch defaults to dry-run. |
| market_content_tests.yml | Pull request/push/manual CI trigger | No — tests only. |
| market_publish_retry.yml | Manual dispatch with exact RETRY confirmation | No new approval — retries one previously approved Telegram post after freshness/duplicate preflight. |
| market_stall_watchdog.yml | Weekday schedule | No — stalled-run alert only. |
| premium_daily_autopublish.yml | Daily schedule; manual dispatch with publish_now=true | No public post — explicit exception for evergreen educational content; auto-sends one branded lesson only to the configured private Premium Telegram destination. |
| premium_official_briefs.yml | Four weekday schedules; manual dispatch defaults to dry-run | No public post — scheduled runs auto-send eligible official-source alerts only to the private Premium Telegram destination after a read-only destination check. |
| premium_telegram_education.yml | Manual dispatch | No — preview and optional read-only destination check. |
| ritu-daily.yml | Daily schedule; manual dispatch | No — generates and commits a content queue; no public publishing step in this workflow. |
| telegram-approval-recovery.yml | Manual dispatch; one-time push on workflow addition | No — sends only pending private educational Reel approval requests; it never publishes. |
| telegram_listener_diagnostics.yml | Manual dispatch | No — read-only bot identity and webhook metadata only; does not consume updates or change webhook configuration. |
| telegram_approval.yml | Manual dispatch | No — informational only. |
| telegram_publisher_quality_gate.yml | Pull request/push/manual CI trigger | No — tests only. |
| test_telegram_channel.yml | Manual dispatch with confirm_test_post=true | No — public test post is blocked unless the owner explicitly confirms the fixed video in the dispatch form. |
| weekly_report.yml | Weekly schedule; manual dispatch | No — reporting only. |
