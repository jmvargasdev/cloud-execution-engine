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
