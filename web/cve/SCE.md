# Strategic Commentary Engine 1.0.0 — release candidate 1

Base: LAE RC3, commit 8372d35fd1a82af196be1a57d664aff9835c949a.
Opt-in pilot only. Stable CVE and RC2/RC3 refs are unchanged. No deployment.

## Chat integration contract
Chess Strategic Commentator generates one Spanish MCEP/CSR explanation per legal
mainline half-move, considering both sides and the changing position. Use
post-move PGN comments with the exact marker, e.g.
`1. e4 {SCE v1: Ocupa el centro.} e5 {SCE v1: Disputa las casillas centrales.} *`.
One tag per ply, at most 1200 characters per comment, no embedded braces.
Keep full PGN under the existing server MAX_INPUT limit (32768 bytes).
For long games shorten comments; never silently insert invented analysis.
Use the existing `cve_board_lae_pilot` tool explicitly when the user requests
SCE. No new connector parameters, external LLM endpoint, API key, or per-click
model call. Ordinary `cve_board` remains unchanged.
The chat-side skill release should adopt this contract only after host acceptance
and explicit owner approval. Until then, use it manually for the opt-in pilot.

Comments are returned in the PGN and bound to reconstructed exact node,
FEN and incoming UCI. User-supplied annotations are not authenticated model
evidence; the panel identifies text received via PGN. Variations without
a mainline annotation show no comment. New imports replace the index.
Pure mode hides commentary; strategic mode suppresses engine scores; hybrid
shows both independently. All text uses textContent; no network calls.
Stockfish evidence is still a bounded position sample plus the existing
manual evaluation budget. No interpolation or claimed full-game computation.
The right pane holds commentary, SAN history, evaluation and PV SAN lines.
Responsive stacking and original keyboard actions remain unchanged.
Resource URI changes to ui://cve/board-lae-v1.0.0-pilot-sce1.html.
Revert by redeploying RC3 commit, not by rewriting refs.

## Tests
- `node --test web/cve/sce.test.mjs web/cve/tool-result.test.mjs`: 7 passed.
- Build both bundles using pinned dependencies; stable hash equals RC3
  57d8eb4362bba90fd202fc99d93722df8203d5e7f0e8402a3ed05e1492406215.
  All twelve Cburnett source checksums match.
- Private 57-ply user game: exact SAN/FEN, 57 annotations, 114 forward/back
  lookups, final FEN and PGN export/reimport passed in Node. Game not in public repo.
  Existing deployed connector returned it intact with Stockfish 19 sample.
- Browser checks: `CVE_CHROMIUM=/path/to/chromium python tests/check_layout_rc3.py`
  and `python tests/check_sce_widget.py`; optional SCE_PAYLOAD points to a local
  private tool output JSON. Prepared, not passed: current executor lacks working
  Chromium binary. Real native host acceptance and keyboard/visual regression
  must pass before production promotion.
