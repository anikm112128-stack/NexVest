# Security

NexVest handles untrusted text (company names, evidence, rumour posts) and makes
research claims about it. The design treats all of that text as data, never as
instructions.

## Controls in place

- **Origin allow-listing.** CORS and WebSocket handshakes accept only the
  configured `FRONTEND_ORIGINS`; a socket from any other origin is closed with
  code 4403.
- **Untrusted-data boundary.** Model prompts place retrieved text in a clearly
  marked data block and instruct the model to ignore commands inside it. Model
  output must match the `AgentResult` JSON schema, and cited evidence IDs are
  filtered against the IDs actually supplied to that agent.
- **Prompt-injection screening.** The manipulation firewall flags
  instruction-override and role-hijack patterns with an explainable score before
  text is relied on.
- **Input validation.** Pydantic bounds every request field (symbols, query
  lengths, quantities, severity, capital) and SQLAlchemy parameterises queries.
- **Request guards.** Mutating requests are limited to 1 MB and rate-limited per
  client (120/minute by default) with an explicit 429 and `Retry-After`.
- **Response hardening.** `Content-Security-Policy`, `X-Content-Type-Options`,
  `X-Frame-Options: DENY`, `Referrer-Policy`, `Cross-Origin-Opener-Policy`,
  `Cross-Origin-Resource-Policy`, `Permissions-Policy` and `Cache-Control:
  no-store` on API responses.
- **Secrets stay server-side.** Provider keys are read from the backend
  environment only; the browser never receives them and no key is committed.
- **No real trading.** The portfolio is a paper simulation; no brokerage
  credentials or order-routing code exists.

## Known limitations

- The market data source is an unofficial public endpoint: it is delayed, can be
  wrong or stale, and is labelled as such wherever it is shown.
- The manipulation screen is heuristic. It catches known phrasing patterns, not
  novel manipulation, and it never certifies a claim as true.
- The rate limiter is per-process and in-memory; a multi-instance deployment
  would need a shared store.
- Demo identity is not authenticated. A production deployment would add
  authentication and per-user authorisation.

## Reporting

If you find a vulnerability, please open a private report to the repository
owner rather than a public issue, and include reproduction steps and impact.
