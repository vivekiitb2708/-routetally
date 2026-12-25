# RouteTally local API · v0.3

Run `python service.py` with Python 3.10 or newer. Visit [the playground](http://127.0.0.1:8000) or use the HTTP endpoints below. No runtime dependencies. This is a single-user development service. Keep it on loopback and do not proxy it to the internet.

## Try a fallback

```sh
curl http://127.0.0.1:8000/v1/route \
  -H 'Content-Type: application/json' \
  -d '{"mode":"demo","prompt":"Count distinct letters in banana","policy":"cascade","budget":3500}'
```

The first model returns 6. The reference answer is 3, so the validator rejects the first response. Premium returns 3. With a budget of 3000 the second call is skipped.

| Endpoint | Behavior |
|---|---|
| GET /v1/info | Reports mode, available policies and exact demo prompts |
| POST /v1/route | Runs one labelled evaluation and returns its trace |

Send JSON up to 32 KiB to the numeric loopback address. The required mode must match the server. Prompt length is 1–4000 characters. Demo prompts must match the dataset. The server supplies the demo reference answer. Live mode requires an expected string of 1–1000 characters. Matching trims outer whitespace and preserves case. The reference is never appended to the provider request.

Optional policy values are economy, premium, cascade and adaptive. Adaptive is experimental and not recommended. It is still the default for compatibility, so set the policy explicitly. Budget is a nonnegative integer in nominal microdollars, default 3500. Each attempted call uses a fixed fee even on error. A blocked call is free. **The budget cannot limit the provider bill.** The reference answer decides whether to retry, so fallback results assume a perfect check.

HTTP 200 includes unsuccessful evaluations. Check `passed`, `answer` (null on failure), `nominal_micro_usd`, `trace` and `attempts`. Trace entries end in pass, reject, unavailable or budget. Elapsed milliseconds are measured per attempt. Demo latency measures local code only. Token counts are null when unavailable. HTTP 400 indicates invalid input, 403 a host or origin mismatch, 404 an unknown path, 413 invalid body size and 415 unsupported content type.

## Optional paid provider mode

Set the following in your shell or a local secret manager. Never paste keys into the page, repository or issue tracker.

| Tier | Environment variables | Interface |
|---|---|---|
| Economy | GROQ_API_KEY and GROQ_MODEL | [Groq Chat Completions](https://console.groq.com/docs/api-reference) |
| Premium | OPENAI_API_KEY and OPENAI_MODEL | [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) |

Select available text models supporting max_completion_tokens. Stop the demo server and run `python service.py --live`. Only explicit submissions make requests. A live payload example follows.

```json
{"mode":"live","prompt":"Return only the currency code of India.","expected":"INR","policy":"cascade","budget":3500}
```

Both providers may receive the prompt. Use approved, non-sensitive inputs. Each request limits completion tokens to 256 and uses a 20-second socket timeout. Non-200 responses and connection errors become unavailable attempts. Check http_status for configuration failures. Truncated responses are rejected. No response caching is shared between API requests. The service does not handle authentication, quotas or production billing.

## Static hosting

Serve only the docs directory. For GitHub Pages select main and /docs under Deploy from a branch. The static playground reads generated results locally. It cannot run paid inference or access credentials.
