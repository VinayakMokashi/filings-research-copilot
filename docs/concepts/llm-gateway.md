# LLM gateway

> One place where every model call goes, so retries, fallbacks, cost tracking and testing are handled once.

**Lands in:** Phase 0 · **Code:** `src/copilot/llm/`

## What it is

A thin layer between the application and the model providers. Code asks for a **role** (`strong`, `fast` or `small`) and gets back a normalised response: the text, which model answered, how long it took, how many tokens it used and what it cost.

## Why we need it here

The copilot will call models from many places: rewriting queries, routing, writing SQL, synthesising answers, validating claims and drafting briefs. Without a gateway, every one of those call sites would pick a model, handle rate limits, retry, fall back and log usage on its own, and every test would need network access.

## How it works

```mermaid
flowchart LR
    caller["caller asks for role='fast'"] --> gateway[LLMGateway]
    gateway --> router[LiteLLM Router]
    router -->|"retry up to FRC_LLM_MAX_RETRIES"| primary["fast deployment<br/>groq/qwen/qwen3.8-27b"]
    router -.->|"if the role keeps failing"| fallbacks["fallback-1, fallback-2, ..."]
    gateway --> response["LLMResponse<br/>text · model · tokens · cost · latency"]
```

1. **Roles, not models.** `role_models()` maps each role to its model:
   - `strong`: `FRC_LLM_STRONG_MODEL` (default `groq/openai/gpt-oss-120b`), for hard reasoning such as SQL, synthesis and validation, and for routing;
   - `fast`: `FRC_LLM_FAST_MODEL` (default `groq/qwen/qwen3.8-27b`), for quick, frequent calls such as query rewriting and judging;
   - `small`: `FRC_LLM_SMALL_MODEL` (default `groq/openai/gpt-oss-20b`), for short, cheap replies such as small talk, on the cheapest capable model. It was added in Phase 5, when measuring the router showed that the `fast` model is not the cheap one: at list prices it costs $0.80 per million input tokens and $4.00 per million output tokens, against gpt-oss-20b's $0.075 and $0.30. The router itself ended up on `strong`, which routed the questions the small model missed ([ADR-0017](../decisions/0017-routing.md)).

   Disk caches key their entries by the model a role resolves to, never by the role, so changing a role's model never replays another model's answers.
2. **Router deployments.** `build_router()` registers each role as a LiteLLM deployment and attaches the API key that matches the model's provider prefix (`groq/`, `cerebras/`, `openrouter/`).
   - **Settings that go with a model.** Providers serving the same open weights choose their own defaults, so `MODEL_PARAMS` holds settings sent with every call to a model, to make it run the way it was measured. Qwen3.8 27B on Cerebras reasons at high effort unless told not to, while Groq's answers without reasoning, so `cerebras/qwen-3.8-27b` is called with `reasoning_effort: "none"` ([ADR-0024](../decisions/0024-second-provider.md)).
   - The disk caches add these settings to their keys, so a reply made under other settings is never replayed; a model without settings keeps the keys it always had. For the same reason a reply a fallback model served (`fallback_used`) is passed on but never kept: under the role model's key, a later run would replay it as that model's own. A cache line that can't be read, such as one cut short when a run was killed, is skipped with a warning (`llm.cache.unreadable`), and its call is made again.
3. **Retries, then fallbacks.** The router retries a failing deployment, then tries each model in `FRC_LLM_FALLBACK_MODELS` in order. While the capped paid fallback is on (`FRC_LLM_PAID_DAILY_USD` above 0, [ADR-0033](../decisions/0033-capped-paid-fallback.md)), that chain is left out, with a warning (`llm.fallback_chain.ignored`): it would answer a refused call before the capped fallback saw it, so a paid reply would get past the daily cap uncounted.
4. **A normalised response.** `LLMResponse` carries:
   - the text and token counts;
   - the configured id of the deployment that served the call (for example `groq/openai/gpt-oss-120b`, not the provider's own `openai/gpt-oss-120b`);
   - latency and cost (`None` when LiteLLM has no prices for the model);
   - `fallback_used`, set when a model group other than the role answered.
5. **Reasoning kept apart.** Reasoning models return their chain of thought in a separate field (`reasoning_content`, or `reasoning` for Groq's gpt-oss models) or inline inside `<think>` tags. The gateway keeps it in `LLMResponse.reasoning`. `split_reasoning()` removes inline tags, so a draft inside the reasoning is never mistaken for the answer.
6. **One error type.** When retries and fallbacks are exhausted, the gateway raises `LLMError`, with configured API keys scrubbed from the message. It is raised without the provider's exception as its cause or context, since a logged traceback prints both in full, and the provider's own error may quote a key. `rate_limited=True` means the role's own model was refused for quota reasons, and the caller can ask the user to try again later. Only that model's error sets the flag: when every fallback fails too, LiteLLM re-raises the role model's error. `invalid_reply=True` means the provider refused the model's reply because it wasn't the JSON the call asked for (Groq's `json_validate_failed`): the model's slip on one call. Batch work tries it again after a pause; an interactive client, which otherwise makes one attempt, tries it once more at once. Refused again, it is passed over by the API's optional steps, and a specialist's answer says it couldn't be written this time. Since 7 December 2026 the error also names the role's model and the class of the provider's error (`model`, `error_type`), so a batch run's public record can say which call stopped it without the message, which can quote the prompt.

## Where it lives in the code

| File | What it does |
|---|---|
| `src/copilot/llm/base.py` | `Message`, `LLMResponse`, `LLMError`, the `LLMClient` protocol, message helpers |
| `src/copilot/llm/gateway.py` | `build_router()`, `LLMGateway.complete()` and `acomplete()`, error mapping and redaction, cost lookup, `MODEL_PARAMS` |
| `src/copilot/llm/reasoning.py` | `split_reasoning()` |
| `src/copilot/llm/fake.py` | `FakeLLM`, a scripted stand-in for tests |
| `src/copilot/config.py` | Model roles, fallback chain, retries, timeout, provider keys |
| `scripts/list_models.py`, `scripts/smoke_llm.py` | Live checks against the provider |

## How we measured it

- Unit tests in `tests/test_gateway.py`, `tests/test_reasoning.py` and `tests/test_fake.py`. They cover role routing, a real router falling back to a second deployment, replies shaped like live Groq responses, both forms of reasoning, empty replies, priced and unpriced models, error mapping, key redaction and repeated failures. They use LiteLLM's `mock_response`, and a fixture refuses network access, so no call can leave the machine.
- The live smoke test (`uv run poe smoke`) runs one call per role once the Groq key is configured.

## Pitfalls we hit

- **Price map download.** LiteLLM downloads its model price map at import time unless `LITELLM_LOCAL_MODEL_COST_MAP=True`. It also loads `.env` into the environment by itself unless `LITELLM_MODE` is set. The package sets both before LiteLLM loads.
- **Inline reasoning.** LiteLLM leaves `<think>` blocks inline in the message content. Groq's gpt-oss models put reasoning in a `reasoning` field that LiteLLM passes through unchanged. The gateway handles both.
- **Provider model ids.** Live providers report their own model id, without LiteLLM's provider prefix, so comparing that id with the configured one flagged every call as a fallback. The gateway uses the router's own record of the deployment and model group instead. Only mocked responses carried the prefix, which is why the first tests didn't catch this.
- **Zero costs.** The router registers models missing from LiteLLM's price map with empty prices, and LiteLLM then reports their cost as $0. The gateway checks the price entry and returns `None` instead.
- **A JSON reply refused upstream.** Groq checks a JSON-mode reply itself and, when it doesn't parse, returns an HTTP 400 (`json_validate_failed`) instead of the reply. LiteLLM retries no 400, so on the canary's first day one empty reply from the small model failed a whole answer. The gateway now flags it (`invalid_reply`), as it reads `blocked_api_access` as a spent quota. Until 3 December 2026 an interactive run made one attempt even then, so one such refusal ended a visitor's doc, hybrid or brief answer with the raw error; the paced client now tries it once more, at once.
- **An error's cause kept the key.** The gateway raised its scrubbed `LLMError` from the provider's exception, which then stayed on as its cause and its context. A logged traceback prints both, so a provider that echoed a key in an error would have put it in the log, though the message itself was scrubbed. The error is now raised after the handler, `from None`.
- **Two fallbacks, one cap.** With `FRC_LLM_FALLBACK_MODELS` set as well as the paid fallback, LiteLLM's chain answered a refused call before the capped fallback saw it: those paid replies were never added to the day's spend, and kept coming after the cap. The deployment sets no chain, so it was never affected; the chain is now left out wherever the cap is on.
- **Threads that pause side by side.** The paced client slept after each call in the thread that made it, so the brief crew's four writers, sharing one client in a batch run, sent their calls together and then waited together: about four times the tokens a minute the pauses were meant to keep to. A client that pauses now gives one call at a time its turn, held for the call, its retries and its pause; a client that doesn't pause, as in the API, lets its calls run at once.
- **Cooldowns.** After a non-retryable error such as a bad key, the router's default cooldown answered the next calls with "no deployments available, try again in 5 seconds". Cooldowns are disabled because each role has a single deployment.
- **Type checking.** `Router` and the exception classes are not re-exported from `litellm`'s top level for type checkers. Import them from `litellm.router` and `litellm.exceptions`.
- **Same weights, different defaults.** Judged again on Cerebras, the doc agent's answers scored 0.61 correct instead of 0.65 and 0.52 faithful instead of 0.63. Cerebras's Qwen reasoned before every verdict, and 9 judge replies and 31 faithfulness replies ran out of tokens before their JSON, which counts against the answer. With reasoning off, the two providers' judges agreed on 93 of 94 verdicts. `poe compare-judges` runs that check for any judge moved to a new provider.

## Review questions

1. Why do callers ask for a role instead of a model id, and what has to change when the provider changes?
2. What is the difference between a retry and a fallback, and in which order does the router try them?
3. Why does a reply that is cut off inside `<think>` count as reasoning rather than as the answer?
4. Why would comparing the provider's reported model id with the configured id be a poor way to detect fallbacks?
5. Two providers serve the same open weights. Why can their replies to the same prompt still differ, and why must a setting that changes the replies be part of the cache key?

## References

- LiteLLM router: https://docs.litellm.ai/docs/routing
- Groq reasoning: https://console.groq.com/docs/reasoning
- Cerebras reasoning: https://inference-docs.cerebras.ai/capabilities/reasoning
