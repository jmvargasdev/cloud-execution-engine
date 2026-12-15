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
