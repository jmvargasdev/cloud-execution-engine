"""Validate a trusted release catalog; never execute anything in it."""
import json
import re
from pathlib import Path

CATALOG = Path(__file__).with_name("registry.json")
MAX_BYTES = 65536
TOK = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
VER = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
# Adding a new engine requires an explicit code change and test.
APPROVED = {"vtracer": (
    ("python", "benchmark.py"), "requirements.txt", "0.6.15", "MIT",
    "https://github.com/visioncortex/vtracer/blob/master/LICENSE",
    "https://pypi.org/project/vtracer/0.6.15/",
    ("skimage-coffee", "public", "https://scikit-image.org/docs/0.25.x/api/skimage.data.html#skimage.data.coffee"),
)}
CAP = {"timeout_seconds": 600, "max_active_jobs": 1, "artifact_retention_days": 3}

def members(value, *keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("invalid fields")

def token(value, pattern):
    if type(value) is not str or len(value) > 64 or not pattern.fullmatch(value):
        raise ValueError("invalid identifier or version")
    return value

def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON member")
        result[k] = v
    return result

def load_registry(path=CATALOG):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("catalog too large")
    return validate(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))

def validate(data):
    members(data, "schema_version", "registry_version", "engines")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported schema")
    token(data["registry_version"], VER)
    rows = data["engines"]
    if type(rows) is not list or not 1 <= len(rows) <= 32:
        raise ValueError("invalid engines list")
    seen = set()
    for obj in rows:
        members(obj, "id", "version", "license", "license_url", "source_url",
                "dependencies_file", "command", "limits", "fixtures", "status")
        key = token(obj["id"], TOK)
        if key in seen:
            raise ValueError("duplicate engine id")
        seen.add(key)
        if key not in APPROVED:
            raise ValueError("uncataloged engine")
        cmd, dep, ver, lic, lic_url, src, fixture = APPROVED[key]
        if [list(cmd), dep, ver, lic, lic_url, src] != [
            obj[k] for k in ("command", "dependencies_file", "version", "license", "license_url", "source_url")
        ]:
            raise ValueError("engine definition differs from reviewed entry")
        limits = obj["limits"]
        members(limits, *CAP)
        if any(type(limits[k]) is not int or not 1 <= limits[k] <= cap for k,cap in CAP.items()):
            raise ValueError("limits outside policy")
        if obj["status"] != "benchmark_only":
            raise ValueError("unsupported engine status")
        if obj["fixtures"] != [dict(zip(("id","kind","source_url"),fixture))]:
            raise ValueError("fixture not reviewed")
    return data

if __name__ == "__main__":
    reg = load_registry()
    print(f'Engine Registry {reg["registry_version"]}: {len(reg["engines"])} benchmark entry; no execution')
