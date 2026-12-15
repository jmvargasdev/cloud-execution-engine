"""CEE-05.2: resolve an allowlisted benchmark; never spawn a process."""
import json
import sys
from dataclasses import asdict, dataclass

from .registry import TOK, load_registry, unique_pairs

REQUEST_LIMIT = 2048

class RejectedRequest(ValueError):
    """Stable public error without input details."""

@dataclass(frozen=True)
class ExecutionPlan:
    schema_version: int
    registry_version: str
    engine_id: str
    engine_version: str
    fixture_id: str
    command: tuple[str, ...]
    dependencies_file: str
    timeout_seconds: int
    max_active_jobs: int
    artifact_retention_days: int
    mode: str

def resolve(raw: bytes) -> ExecutionPlan:
    """Strict JSON in; immutable plan out. No client-supplied command or paths."""
    if type(raw) is not bytes or not 1 <= len(raw) <= REQUEST_LIMIT:
        raise RejectedRequest("invalid_request")
    try:
        request = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs)
    except (ValueError, RecursionError):
        raise RejectedRequest("invalid_request") from None
    if type(request) is not dict or set(request) != {"engine_id", "fixture_id"}:
        raise RejectedRequest("invalid_request")
    for value in request.values():
        if type(value) is not str or len(value) > 64 or not TOK.fullmatch(value):
            raise RejectedRequest("invalid_identifier")
    catalog = load_registry()
    entry = next((e for e in catalog["engines"] if e["id"] == request["engine_id"]), None)
    if entry is None:
        raise RejectedRequest("engine_not_allowed")
    if not any(f["id"] == request["fixture_id"] for f in entry["fixtures"]):
        raise RejectedRequest("fixture_not_allowed")
    return ExecutionPlan(
        schema_version=1, registry_version=catalog["registry_version"],
        engine_id=entry["id"], engine_version=entry["version"],
        fixture_id=request["fixture_id"], command=tuple(entry["command"]),
        dependencies_file=entry["dependencies_file"], mode=entry["status"],
        **entry["limits"],
    )

def main() -> int:
    try:
        plan = resolve(sys.stdin.buffer.read(REQUEST_LIMIT + 1))
    except RejectedRequest as err:
        print(err, file=sys.stderr)
        return 2
    except (ValueError, OSError, RecursionError):
        print("catalog_unavailable", file=sys.stderr)
        return 3
    print(json.dumps(asdict(plan), sort_keys=True, separators=(",", ":")))
    return 0

if __name__ == "__main__":
    sys.exit(main())
