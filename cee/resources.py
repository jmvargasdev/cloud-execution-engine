"""Fail-closed CEE resource preflight for the existing public benchmark."""
from pathlib import Path

REPOSITORY = "jmvargasdev/cloud-execution-engine"
GROUP = "cee-benchmark"
STANDARD = "ubuntu-latest"
MAX_TIMEOUT_MINUTES = 10
RETENTION_DAYS = 3
WORKFLOW = Path(".github/workflows/cee-benchmark.yml")
PUSH_PATHS = [str(WORKFLOW), "benchmark.py", "requirements.txt"]
STEPS = [
    {"uses":"actions/checkout@v4"},
    {"uses":"actions/setup-python@v5","with":{"python-version":"3.13"}},
    {"name":"Install pinned dependencies","run":"python -m pip install -r requirements.txt"},
    {"name":"Run VTracer comparison","run":"python benchmark.py"},
    {"name":"Save results","if":"always()","uses":"actions/upload-artifact@v4",
     "with":{"name":"cee-vie-report","path":"results/","retention-days":3,"if-no-files-found":"warn"}},
]

class ResourceDenied(ValueError):
    """Closed preflight; no job should be dispatched on rejection."""

def require(ok, code):
    if not ok:
        raise ResourceDenied(code)

def preflight(workflows: dict, *, repository: str, visibility: str,
              pending_or_running: int, standard_free_confirmed: bool) -> dict:
    """Check trusted repository metadata and the parsed workflow inventory.

    This does not dispatch a run or query billing. GitHub enforces cross-run
    serialization, timeout, and expiry; the snapshot is not a lock by itself.
    """
    require(repository == REPOSITORY and visibility == "public", "repository_denied")
    require(standard_free_confirmed is True, "cost_unverified")
    require(type(pending_or_running) is int and pending_or_running == 0, "capacity_unavailable")
    require(type(workflows) is dict and set(workflows)=={str(WORKFLOW)}, "workflow_inventory_denied")
    w=workflows[str(WORKFLOW)]
    require(type(w) is dict and set(w)=={"name","on","permissions","concurrency","jobs"},
            "workflow_shape_denied")
    require(w["on"]=={"workflow_dispatch":None,"push":{"paths":PUSH_PATHS}},
            "workflow_trigger_denied")
    require(w["permissions"]=={"contents":"read"}, "workflow_permissions_denied")
    c=w["concurrency"]
    require(type(c) is dict and set(c)=={"group","cancel-in-progress"} and c["group"]==GROUP
            and type(c["cancel-in-progress"]) is bool, "concurrency_denied")
    jobs=w["jobs"]
    require(type(jobs) is dict and set(jobs)=={"benchmark"}, "job_inventory_denied")
    j=jobs["benchmark"]
    require(type(j) is dict and set(j)=={"runs-on","timeout-minutes","steps"}
            and j["runs-on"]==STANDARD, "runner_denied")
    t=j["timeout-minutes"]
    require(type(t) is int and 1<=t<=MAX_TIMEOUT_MINUTES, "timeout_denied")
    steps=j["steps"]
    require(type(steps) is list and steps==STEPS, "step_or_retention_denied")
    require(type(steps[-1]["with"]["retention-days"]) is int
            and steps[-1]["with"]["retention-days"]==RETENTION_DAYS, "retention_denied")
    return {"repository":repository,"runner":STANDARD,"timeout_minutes":t,
            "concurrency_group":GROUP,"maximum_active_runs":1,
            "retention_days":RETENTION_DAYS,"periodic_github_trigger":False}
