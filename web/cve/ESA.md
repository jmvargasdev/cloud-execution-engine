# CVE Evaluation Synchronization Audit (ESA v1.0.0)

The native CVE pilot rendered and explored an alternative in ChatGPT but
failed to show the new evaluation. The server logged a call; that alone
is not proof of successful decoding. The original decoder prioritizes any
truthy structuredContent and considers JSON text only for one block. The
Chromium regression reproduces the exact UI error by delivering the verified
Stockfish JSON after an empty structured block and a separate metadata block.
This is a reproducible failure mode, not an assertion about the unobserved
original ChatGPT response envelope.

## Wire contract, state and trace
`cve_evaluate`, widget-only, is an additive read-only tool under the exact
owner check and scope of the standalone engine. It calls the same pinned
Stockfish 19 and emits a typed structured result plus MCP text fallback.
The request carries a widget-local request_id, exact six-field FEN, depth
and MultiPV. The result echoes all of them alongside the verified engine
evidence, white perspective, actual depths and legal UCI principal variations.
The client checks exact request correlation, pinned engine binary SHA-256,
expected engine parameters and legal replay before caching a value. The
initial sample and on-demand values are shown only for their matching FEN.
No interpolation, guessed score or inheritance. A changed game invalidates
outstanding callbacks; navigation during a request never displays its result
against the wrong current position. The engine trace retains only request
identifier, outcome, elapsed time, limits and line count, not FEN, PGN,
token or numeric evaluations. No engine or graphical asset changes.

## Reproduction
See README.md to build. Run from repository root using isolated dependencies:
```sh
PYTHONPATH=. python -B tests/chess_cve_native_smoke.py _engine/stockfish /tmp/esa-verified-evidence.json
(cd web/cve && ESA_EVIDENCE=/tmp/esa-verified-evidence.json node --test tool-result.test.mjs esa.test.mjs)
PYTHONPATH=. python -B tests/chess_cve_browser_smoke.py _engine/stockfish /path/to/chromium /path/to/evidence
```
The two mobile harness runs wrap a real engine response to reproduce the
malformed delivery envelope; no evaluation is injected. Each of the three
viewports checks two actual requests, a positive update and intentionally
delayed return after navigation. Before acceptance, rerun a normal independent
ChatGPT conversation with Vercel trace correlation and roll back the test
deployment pending explicit approval. Local harness is not host acceptance.
