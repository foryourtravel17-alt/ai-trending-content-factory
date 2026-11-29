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

The GitHub market workflow hard-codes `LLM_ENABLED=false`; adding an API key,
model configuration, or repository variable cannot turn paid inference on. The
deterministic analyst remains available.

The previous Venice provider remains the default for backward compatibility.
To select Muapi in a separately approved, funded live test, configure all of
the following server-side:

```env
LLM_ENABLED=true
LLM_BASE=https://api.muapi.ai/v1
LLM_API_KEY=your-server-side-secret
LLM_MODEL=your-currently-supported-model-id
LLM_TIMEOUT=20
LLM_MAX_OUTPUT_TOKENS=350
```

Muapi's model ID must be selected explicitly from its current text-model
catalog. No provider is contacted if the feature is disabled, the key is absent,
the selected provider has no configured model, or its URL is not HTTPS.

## Sandbox clarification

Muapi documents sandbox test keys as returning mock responses for supported
sandbox/generation workflows. Its OpenAI-compatible chat-completions API is
documented separately; the public docs do not clearly guarantee that a sandbox
test key returns mock completions on `/v1/chat/completions`. Therefore this
project's CI uses mocked HTTP responses and does not claim a live Muapi chat
sandbox test. See:
- https://muapi.ai/docs/openai-compatible
- https://muapi.ai/docs/api-reference
- https://muapi.ai/docs/authentication

Do not add real credentials to source files, client-side code, screenshots, or
logs. Verify current model availability, pricing, and account limits directly
with the provider before any live use. No top-up or paid API call is part of
this zero-investment implementation.

## Behaviour and safeguards

- The LLM is called only when `LLM_ENABLED=true`, a key is configured, and a
  model is selected.
- The default is disabled in both application configuration and the scheduled
  GitHub workflow, even if a key happens to exist.
- The adapter requires HTTPS and makes one bounded request without automatic
  retries, avoiding duplicate billable calls.
- Provider errors and malformed model output return the deterministic analyst
  fallback.
- Model output is limited to explanatory copy: `view`, `hook`, and `caveat`.
- AI does not calculate or modify prices, entry, stop-loss, targets, risk/reward,
  market data, or Bullseye Levels rules.
- Existing QA, owner approval, Telegram publishing, and safety gates remain
  authoritative.
- Do not pass student personal information or private credentials to the model.

## Tests

Run locally or in CI:

```bash
python -m unittest discover -s tests -v
```

All provider tests mock HTTP. They do not call Muapi, Venice, or another
external LLM provider.
