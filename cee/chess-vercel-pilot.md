# Personal Vercel Hobby candidate

This adapter selects the pinned Stockfish binary from the private function
bundle. With no OAuth configuration the MCP route returns 503; it cannot call
the engine. /health executes one bounded UCI handshake per function instance
and returns only whether the bundled engine ran, not its scores or input.
No artifact placed under public/. The executable is fetched from upstream by
the build after its published pins are checked; it is not committed.

For an opt-in free personal deployment, verify Hobby, no billing method and
no additional services. Start with the five OAuth environment variables
unset. Deploy only this revision. Check /health HTTP 200 and no-store,
unauthenticated POST /mcp HTTP 503, and binary route HTTP 404. Then configure
the exact HTTPS URL and owner-only OAuth settings described in
chess-mcp-oauth-runtime.md, and verify initial and refreshed authorization,
an actual call in another ChatGPT conversation, and a request after cold.
A successful Linux ASGI test is not evidence of Vercel compatibility.
No keepalive cron or change to the CEE benchmark workflow is required.
