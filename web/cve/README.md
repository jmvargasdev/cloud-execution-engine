# Chess Visual Engine · candidate 0.2
Native MCP Apps UI behind CEE_CVE_UI=1. No unauthenticated analysis,
no external font/image/script/CDN calls from the widget, no persistence in the
widget. The authenticated owner/scope checks and limits of the existing engine
apply to both tools and resource reads. Initial engine evidence is sampled;
board replay covers the complete accepted PGN. On-demand evaluation is matched
to exact FEN. Strategic overlays are labeled separately from engine output.

## CVE Visual Standard v1.0.0
Cburnett at a 95% piece box, Lichess brown, minimal frame. The three controls are
independent. Only the coordinate font grows on board widths up to 420 px. The
488×488 viewBox, 448×448 field and piece geometry remain unchanged.

The 12 unmodified SVG files are by Colin M. L. Burnett, GPL-2.0-or-later,
as distributed in [Lichess lila](https://github.com/lichess-org/lila/tree/53953fcd5d9881193286eec0be9c98bd02413464/public/piece/cburnett).
Their exact hashes are in pieces/SHA256SUMS. See licenses/LICHESS-COPYING.md and
the accompanying GPL texts and third-party notices. The bundled CVE front-end
uses GPL-3.0-or-later with the respective upstream notices in licenses/.
Source in this directory plus the lockfile and build command are the preferred
form for modification. esbuild is build-only. The pinned Stockfish binary is
built/downloaded by the existing CEE process and is not in this source tree.

## Rehearsal
From the repository root with the pinned Python dependencies from pyproject.toml
and the isolated runtime already provisioned:
```sh
(cd web/cve && sha256sum -c pieces/SHA256SUMS)
npm ci --prefix web/cve --ignore-scripts --no-audit --no-fund
python web/cve/bundle.py
python -m cee.build_stockfish_vercel
STOCKFISH_PATH="$PWD/_engine/stockfish" python -B -m unittest discover -s tests -v
PYTHONPATH=. python -B tests/chess_cve_native_smoke.py _engine/stockfish
# playwright and a Chromium executable are required only in the temporary test environment.
PYTHONPATH=. python -B tests/chess_cve_browser_smoke.py _engine/stockfish /path/to/chromium /path/to/evidence
```
The browser rehearsal runs an iframe in Chromium with emulated touch and DPR;
it is not an OpenAI-hosted test. Acceptance requires an independent ChatGPT
conversation and live board interactions with the authenticated server, plus
verified preservation of the existing Stockfish tool.
