# Bullseye Theory — Optional AI Intelligence Engine

## Status

The integration is optional and disabled by default. The initial implementation
uses mocked requests and does not require an API key, paid plan, or live API
request. Muapi is supported through its OpenAI-compatible chat-completions
interface; the adapter is provider-neutral.

## Zero-investment configuration

Keep AI disabled for normal operation:

```env
LLM_ENABLED=false
```

No provider request is made in this mode. The deterministic analyst remains
available.

Only when a separately approved, funded live test is intended should a server
environment be configured with:

```env
LLM_ENABLED=true
LLM_BASE=https://api.muapi.ai/v1
LLM_API_KEY=your-server-side-secret
LLM_MODEL=your-currently-supported-model-id
LLM_TIMEOUT=20
LLM_MAX_OUTPUT_TOKENS=350
```

Do not add real credentials to source files, GitHub commits, client-side code,
screenshots, or logs. Verify current model availability, pricing, and account
limits directly with the provider before any live use. This repository does
not assume a free Muapi quota.

## Behaviour and safeguards

- The LLM is called only when `LLM_ENABLED=true` and a key/model are present.
- The default is disabled, even if a key happens to exist.
- The adapter makes one bounded request and does not automatically retry,
  avoiding duplicate billable calls.
- Provider errors and malformed model output return the existing deterministic
  analyst fallback.
- Model output is limited to explanatory copy: `view`, `hook`, and
  `caveat`.
- AI does not calculate or modify prices, entry, stop-loss, targets, risk/reward,
  market data, or Bullseye Levels rules.
- Existing QA, owner approval, Telegram-only publishing, and safety gates remain
  authoritative.
- Do not pass student personal information or private credentials to the model.

## Tests

Run locally or in CI:

```bash
python -m unittest discover -s tests -v
```

The provider tests mock HTTP. They do not call Muapi or another external LLM
provider.
