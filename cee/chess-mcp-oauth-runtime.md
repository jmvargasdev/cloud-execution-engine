# OAuth ingress for the Stockfish MCP resource (draft)

Reuses the curated engine and the PR #13 staged binary. No new engine, public
deployment, authorization-server implementation, or live tenant is included.

The resource must be the exact canonical HTTPS /mcp URL advertised to ChatGPT.
Use a dedicated OAuth issuer with resource-indicator support, an explicitly
registered OAuth client, PKCE and one approved user subject. The issuer must
issue RFC 9068 RS256 access tokens for that resource with stockfish:analyze,
valid for no more than 60 minutes. Resource metadata and WWW-Authenticate come
from the MCP SDK. Auth is enforced for discovery and execution; only /health
and authorization discovery metadata may be used without an access token.
Health means readiness of this app, not that the issuer is reachable.

Configuration: CEE_OAUTH_RESOURCE, CEE_OAUTH_ISSUER, CEE_OAUTH_JWKS,
CEE_OAUTH_CLIENT_ID, CEE_OAUTH_OWNER_SUBJECT. Use environment values in the
deployment, not source control. The verifier has no signing secret or client
secret. Keep any OAuth client secret in the authorized connection UI only.
Do not use "No authentication" for an internet-facing service.

Build-stage the pinned Linux binary per chess-mcp-private-runtime.md, then run
`python -m cee.chess_mcp_oauth staged/stockfish`. Default bind is loopback.
`--behind-tls-proxy` is only for a verified managed HTTPS reverse proxy on the
approved host with app PORT set by hosting. No user-provided URL determines
issuer or keys. JWKS keys are cached at most five minutes and unavailable keys
fail closed. This pilot does not implement immediate token revocation or
proof-of-possession; use short-lived credentials and dedicated issuer settings.

Tests: the normal unit suite includes JWKS fixtures; run
`python -m tests.chess_mcp_oauth_smoke staged/stockfish` for the ASGI HTTP test
with synthetic signed claims and the real Stockfish binary.

Do not mark deployed or ready for ChatGPT based on these tests. Verify TLS,
OAuth discovery, initial authorization and refresh (without manual steps),
auth rejection with real issuer/host, scope and audience, host cold start and
timeouts, budgets, and a real tool trace from a normal independent ChatGPT chat.
No standing public hosting without separate authorization if required.
