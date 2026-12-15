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
