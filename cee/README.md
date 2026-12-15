# CEE engine selection (05.1–05.2)
With Python 3.12, from the repository root:

```sh
python -B -m unittest discover -s tests -v
printf '%s\n' '{"engine_id":"vtracer","fixture_id":"skimage-coffee"}' | python -B -m cee.orchestrator
```

The command prints a versioned, canonical JSON plan. Exit 2 means a rejected
request; exit 3 means an unreadable or invalid release catalog. Only an
allowlisted engine/fixture pair can produce a plan; consumers must not accept
an external plan as authorization to spawn a process. This milestone does not
launch jobs, enforce runtime resources, accept custom assets, or provide an API.
The existing benchmark workflow is unchanged.

## Job Manager (05.3)
`cee.jobs.JobManager` accepts the same approved engine/fixture JSON plus a
caller-supplied request key. Backend code supplies a SQLite file path. The
versioned response is JSON-serializable and records the plan, its SHA-256,
state, output SHA-256 or fixed error code, and state history. Repeating the same
key and effective plan returns the existing record; changing the effective
plan under that key is a conflict. Reopening the same database retains history.

The transition API is for trusted worker code only. The caller is responsible
for verifying output bytes before reporting their digest. The ledger writes
state and history atomically. It does not launch processes, authenticate workers,
store artifact bytes, schedule jobs, or enforce limits across databases. Do not
assume a temporary runner's disk survives between workflow runs.

## Security Gateway (05.4)
Backend callers submit only the existing allowlisted benchmark JSON and an
opaque idempotency token, never credentials. Audit events contain fixed codes
only. Linux artifact collection accepts only the fixed report filename in an
already-open trusted job directory; rejects link and non-regular files, and
bounds reads. The operator must isolate the directory and stop writers before
verification. The digest is not a content scan. This is not HTTP auth,
multi-tenant isolation, a process sandbox, a runner, or a private data channel.

## Resource Controller (05.5)
`cee.resources.preflight` checks the parsed, complete workflow inventory
against the reviewed Linux benchmark: a public repository, standard runner
with independently confirmed no-cost usage, one shared concurrency group,
one job, at most ten minutes, three-day artifact retention, and no GitHub cron.
An unknown billing or run status is a denial. The caller must obtain current
metadata right before dispatch; the check itself does not dispatch or lock
anything. GitHub enforces concurrency, timeout and retention for the existing
workflow. No custom runner, changed triggers or new Actions workflow is
included. Future workflows require a reviewed update of this policy.
For the offline audit, run `python -B -m cee.resource_audit` with
`--repository`, `--visibility`, `--active` and, only with independent evidence,
`--standard-free-confirmed`. The audit parser uses optional PyYAML (verified
with 6.0.3); unit tests and policy evaluation need only the standard library.

## Stockfish (05.6)
This isolated benchmark uses Stockfish 19 and python-chess 1.11.2 (both GPL).
See [pinned upstream sources and digests](stockfish-source.json); no engine
binaries or dependencies are redistributed here. Fetch the cited archives on
Linux x86-64, verify the archive digests, and extract into a temporary
workspace. Put the verified chess source directory on `PYTHONPATH` (or use
its pinned package in an isolated environment). Then run from the repo root:

```sh
timeout 30s python -B -m cee.stockfish_smoke --binary "$STOCKFISH_BIN" \
  --binary-sha256 0f83d24cc46d2c66c60f16001af5444873bc112b7d028594513426894c12da19
python -B -m unittest discover -s tests -v
```

Inputs are the two fixed positions embedded in the code and a negative
missing-kings fixture. The result stores UCI identity, score from the
side-to-move perspective and legal principal variations. The exact opening
score/PV is an observation, not a portability guarantee. This version is a
cloud-run prototype, not connected to a workflow, registry dispatch, public
API or another plugin. The VTracer workflow is unchanged.

## Stockfish conversational MCP prototype
Source-only, loopback. No hosted service, OAuth, platform tunnel or plugin
binding is activated. In a disposable Linux x86-64 cloud environment, install
the Python packages from `cee/chess-mcp-observed-requirements.txt` (observed
version snapshot, not a hash lock). Run `python -B -m cee.chess_mcp`. Startup
fetches the fixed official Stockfish archive into a clean temporary directory,
checks archive and executable SHA-256, and starts a single-process MCP on
loopback. Shutdown removes the temporary executable. No user positions are
sent to the binary distributor. No credentials are included or requested.

Run `python -B tests/chess_mcp_transport.py` from a separate process in the
same cloud environment. It performs MCP initialize, tools/list and tools/call
with synthetic FEN/PGN; it is not a ChatGPT conversation.

The single `stockfish_analysis` tool accepts FEN or one standard PGN,
MultiPV 1–5, depth limit 1–20 and 1–4 PGN critical positions. PGN triage
samples at most eight positions and compares best vs played from the same
side; it does not exhaustively review every move. Depth is a cap, not a
guarantee: time/node budgets apply. Scores are from White's perspective;
mate sentinels used internally for ranking are not printed as centipawns.
The model uses verified candidates as inputs to MCEP/CSR, not as substitutes
for strategic reasoning. Failed/unavailable requests contain no scores.

To validate in ChatGPT, keep an authenticated private ingress or supported
[Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels)
on an approved no-cost cloud runtime. Check workspace association and tunnel
permissions. Do not expose this loopback prototype directly. Link the
verified server to the private plugin, then use a new normal ChatGPT chat:
ask for the FEN test and PGN multi-position test, inspect the actual
`stockfish_analysis` tool invocation, and verify that the response cites
the computed depth/lines and separates MCEP/CSR interpretations. Until that
passes, no conversational deployment or unattended availability is claimed.
