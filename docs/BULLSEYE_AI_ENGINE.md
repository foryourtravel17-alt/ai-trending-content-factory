# Bullseye Theory — Optional AI Intelligence Engine

## Status

The integration is optional and disabled by default. The provider adapter
supports OpenAI-compatible chat APIs, including the original Venice/Muapi
configurations. The scheduled market workflow is configured for a free-only
OpenRouter model and does not make requests unless explicitly enabled.

## Zero-investment provider

The scheduled market workflow is hard-wired to:
- Provider: `https://openrouter.ai/api/v1`
- Model: `google/gemma-4-26b-a4b-it:free`
- Free-only guard: `LLM_FREE_ONLY=true`
- Activation: `LLM_ENABLED` defaults to false.

OpenRouter's official model listing currently shows this exact model variant
at $0 input/output pricing and confirms JSON response-format support. Its free
model variants are rate limited (currently 20 requests/minute and 50/day on
the free plan). These limits and model availability can change:
- https://openrouter.ai/google/gemma-4-26b-a4b-it:free/pricing
- https://openrouter.ai/collections/free-models/
- https://openrouter.ai/pricing

## Only required account setup

A user-owned OpenRouter API key is required to use the remote free model. Do
not paste the key into chat or commit it.

1. Create an OpenRouter account and an API key.
2. In GitHub repository Settings → Secrets and variables → Actions → Secrets,
   add `OPENROUTER_API_KEY`.
3. In Settings → Secrets and variables → Actions → Variables, set
   `LLM_ENABLED` to `true` only when ready to use the free model.

Until both are configured, the scheduled workflow stays on the deterministic
analyst and makes no LLM request. No card, credit top-up, or paid model is
required for the listed `:free` model, subject to OpenRouter's current free
tier policy.

## Hard cost guard

When `LLM_FREE_ONLY=true`, the adapter rejects every provider except the exact
OpenRouter API root and rejects every model except the allowlisted
`google/gemma-4-26b-a4b-it:free`. Changing a repository variable to a paid
provider or paid model cannot bypass this guard. The workflow keeps the free
provider and model fixed in YAML.

The provider adapter also requires HTTPS, makes one bounded request without
automatic retries, and sanitizes provider errors. CI uses mocked HTTP only.

## Data minimization and trading safety

- The LLM receives only region, instrument label, direction, EMA20, EMA50,
  RSI(14), and language.
- Entry, stop-loss, targets, raw OHLC, and other trade-level fields are not
  sent to the model.
- AI produces only explanatory copy: `view`, `hook`, and `caveat`.
- AI does not calculate or modify prices, entry, stop-loss, targets, risk/reward,
  market data, or Bullseye Levels rules.
- Existing QA, owner approval, Telegram publishing, and safety gates remain
  authoritative.
- Never pass student personal information or private credentials to the model.

## Muapi compatibility

Muapi remains supported as a configurable OpenAI-compatible provider for
separately approved tests. Its sandbox keys are documented for supported
sandbox/generation workflows; the public docs do not clearly guarantee that
they return mock completions on `/v1/chat/completions`. Do not assume a
free Muapi chat quota. See:
- https://muapi.ai/docs/openai-compatible
- https://muapi.ai/docs/api-reference
- https://muapi.ai/docs/authentication

## Tests

Run locally or in CI:

```bash
python -m unittest discover -s tests -v
```

All provider tests mock HTTP. They do not call OpenRouter, Muapi, Venice, or
another external LLM provider.
