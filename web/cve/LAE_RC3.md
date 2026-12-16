# LAE RC3 — responsive history and keyboard navigation

Candidate based on RC2 commit 9c2b2e5e3ec2ea620ddbc3ff48e725bd24cc3d85.
Only opt-in `cve_board_lae_pilot`, versioned resource
`ui://cve/board-lae-v1.0.0-pilot-rc3.html`, is modified. No deployment, no
main merge, no CI dispatch, no engine calls. Existing `cve_board`, engine
callback, authentication, CSP, and CVE Visual Standard v1.0.0 are retained.

- Responsive two-column workspace from 560 CSS viewport px; board retains
  488 viewBox and max 488 CSS px; narrow viewports stack the table immediately
  below the board before advanced controls. Long games scroll inside the table.
- Four history buttons plus Left/Right/Home/End while the widget has focus.
  Navigation follows selected line including the prefix; previous/next are
  independent of the undo-redo edit stack. Direct move selection, nested
  variation navigation, highlighter and automatic table scroll are retained.
- On focused board squares, arrows retain accessible square navigation.
  Home/End can navigate the timeline; clicking the board surface focuses
  history navigation. PGN fields, selects and promotion keep native controls.
- Optional Ampliar/Volver requests native fullscreen/inline only when the
  host advertises support. It reports refusal instead of claiming a resize.
  The host controls the actual available width.

## Verification in isolated cloud runner
Build via `npm ci --prefix web/cve --ignore-scripts --no-audit --no-fund`,
`python web/cve/bundle_lae.py`, `python web/cve/bundle.py`.
Run `CVE_CHROMIUM=/path/to/chromium python tests/check_layout_rc3.py`.

Chromium 158.0.8127.0: 15 checks passed, 560/640/750/1000/1280 desktop
layouts and 320/400 touch layouts, SAN visibility, four buttons/keys,
bounds, selection and forward path, board focus, nested variation,
editable PGN exemption, table autoscroll, advertised fullscreen request,
and no JS exceptions. The test uses the actual built RC3 widget with a
synthetic MCP host and synthetic PGN; it does not call Stockfish and is
not native ChatGPT acceptance. RC2 engine logic is unchanged, but a live
host test including Stockfish evaluation/variants is still required.

- RC3 bundle SHA-256: 99a8bae5544a08f4864d88a482866cebf6d8b5c10af24ea41a854f8f57f2784f
- Stable CVE rebuilt bundle SHA-256: 57d8eb4362bba90fd202fc99d93722df8203d5e7f0e8402a3ed05e1492406215
  (matches the recorded RC2 invariant).
- All 12 original SVG checksums match.

No production deployment. Review RC3, then authorize a reversible rollout;
after deployment verify real widget in separate ChatGPT conversation and
restore RC2 if host/keyboard/engine acceptance fails.
