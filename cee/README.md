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

## OpenBB Core (05.7)
This isolated prototype runs a custom World Bank WDI `Fetcher` through a
pinned OpenBB Core 2.0.0. It uses a fixed, bounded, no-key request; no other
providers, market feeds, brokerage connections, services, or data exports
are activated. Verify the [official wheel and SHA](openbb-source.json),
install it only in a temporary Python 3.12 environment and constrain other
versions with [the observed inventory](openbb-observed-requirements.txt).
That inventory is not a transitive SBOM and does not authorize redistribution.

From the repository root, run `timeout 30s python -B -m cee.openbb_smoke`
and `python -B -m unittest discover -s tests -v` with that interpreter.
The response records World Bank WDI source, observation year, current USD,
source update date, retrieval UTC and latency; source and schema failures
return no rows. The dataset has separate terms; this code does not include
downloaded data. The prototype does not run inside GitHub Actions or through
the CEE dispatcher. GDP figures are not trading signals.

## IfcOpenShell (05.8)
The CEE test writes, reopens and checks a synthetic IFC4 solid with one storey,
one slab and metre units. Use [the pinned wheel](ifc-source.json) and
[observed dependencies](ifc-observed-requirements.txt) in a disposable Python
3.12 Linux x86-64 environment. Verify SHA-256 against the distribution before
installing; the inventory records the tested versions, not a full license
or supply-chain audit. EXPRESS rule execution required pytest 8.4.2 in this
environment; install it only as a test dependency.

Run `timeout 45s python -B -m cee.ifc_smoke --out /tmp/new-cee-ifc-run` and
`python -B -m unittest discover -s tests -v`. The output folder must not
already exist. The test compares the tessellated mesh to an analytic reference
(10 x 15 m, 150 m²) and checks rejection of a different size and millimetre
units. Regeneration checks semantic equality, not necessarily IFC header
timestamps. This is not a second IFC viewer, architectural documentation,
code compliance, structural design, or AIE integration. No binary included,
engine dispatch enabled or GitHub workflow changed.

## Blender (05.9)
Use Blender 4.3.2 in a disposable cloud Linux environment with an approved
binary. See [observed version and license sources](blender-source.json);
the observed executable is not redistributed nor claimed to be reproduced
from upstream. No desktop installation or GPU is required by this probe.

Run `python -B -m cee.blender_smoke --binary /path/to/blender --out /tmp/new-cee-blender-job`.
It builds a synthetic scene, renders a 160×120 PNG in Cycles CPU
(two threads, eight samples) and exports the two marked meshes as GLB.
Separate Blender invocation reopens the native file and imports the GLB;
the Python verifier inspects PNG dimensions and the GLB header/object inventory.
Each Blender subprocess is capped at 45 seconds. No incoming scene, user
artwork, plugin or add-on is used. This tests a narrow export path, not
interoperability with all renderers, AIE production or public dispatch.

## QuantLib (part of 05.10)
Verify the Linux x86-64 [QuantLib 1.44 wheel and license](quantlib-source.json)
and install in a temporary Python 3.12 environment. Run
`python -B -m cee.quantlib_smoke` and
`python -B -m unittest discover -s tests -v`. Compare a zero coupon, European
option values, call delta and put–call parity to separate stdlib analytic
formulas. Reject invalid synthetic inputs. No quotes, market data,
recommendations, trading, subprocess dispatch or third-party project changes.
This is one engine in 05.10, not closure of the family.
