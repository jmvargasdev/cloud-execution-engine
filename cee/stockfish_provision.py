"""Provision a pinned Linux runner binary; no request data or credentials."""
import hashlib
import json
import os
import platform
import tarfile
import time
from pathlib import Path
from urllib.request import Request, urlopen

MAX_ARCHIVE = 85_000_000
MAX_BINARY = 160_000_000
MEMBER = "stockfish/stockfish-linux-x86-64-universal"

def provision(directory: Path) -> Path:
    if platform.system()!="Linux" or platform.machine()!="x86_64":
        raise RuntimeError("unsupported_runtime")
    spec=json.loads(Path(__file__).with_name("stockfish-source.json").read_text())
    archive=directory/"stockfish.tar.gz"
    sha=hashlib.sha256()
    started=time.monotonic()
    size=0
    with urlopen(Request(spec["archive_url"],headers={"User-Agent":"CEE-Stockfish-MCP/1"}),timeout=12) as remote:
        with archive.open("xb") as out:
            while chunk:=remote.read(256*1024):
                size+=len(chunk)
                if size>MAX_ARCHIVE or time.monotonic()-started>75:
                    raise RuntimeError("provision_limit")
                out.write(chunk)
                sha.update(chunk)
    if sha.hexdigest()!=spec["archive_sha256"]:
        raise RuntimeError("archive_digest_mismatch")
    binary=directory/"stockfish"
    with tarfile.open(archive,"r:gz") as a:
        member=a.getmember(MEMBER)
        if not member.isfile() or not 0<member.size<=MAX_BINARY:
            raise RuntimeError("bad_binary_member")
        src=a.extractfile(member)
        if src is None:
            raise RuntimeError("missing_binary")
        with src, binary.open("xb") as dst:
            sha=hashlib.sha256()
            while chunk:=src.read(256*1024):
                sha.update(chunk)
                dst.write(chunk)
            if sha.hexdigest()!=spec["binary_sha256"]:
                raise RuntimeError("binary_digest_mismatch")
    os.chmod(binary,0o500)
    archive.unlink()
    return binary
