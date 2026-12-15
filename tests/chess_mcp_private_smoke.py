"""Opt-in, cloud/CI-only. Test the pre-staged private runtime, not ChatGPT."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
from urllib.request import ProxyHandler, build_opener

from cee.chess_mcp import BINARY_SHA

ROOT = Path(__file__).resolve().parents[1]
ADDRESS = "http://127.0.0.1:8765/health"
OPENER = build_opener(ProxyHandler({}))
MEMORY_KIB = 512 * 1024


def rss_kib(pid):
    children, rss = [], 0
    try:
        status = Path(f"/proc/{pid}/status").read_text()
        match = re.search(r"^VmRSS:\s+(\d+) kB", status, re.M)
        if match:
            rss = int(match[1])
        children = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
    except (FileNotFoundError, ProcessLookupError):
        pass
    return rss + sum(rss_kib(int(child)) for child in children)


def server(binary, log):
    # Test blocks the existing provisioner from downloading at runtime.
    startup = ("import sys, runpy; from unittest.mock import patch; "
               "sys.argv=['cee.chess_mcp_private',sys.argv[1]]; "
               "p=patch('cee.stockfish_provision.urlopen',side_effect=RuntimeError('download_forbidden_at_runtime')); "
               "p.start(); runpy.run_module('cee.chess_mcp_private',run_name='__main__')")
    env = {k: v for k, v in os.environ.items() if k in ("HOME", "PATH", "LANG", "LC_ALL", "TZ")}
    return subprocess.Popen([sys.executable, "-B", "-c", startup, str(binary)],
                            cwd=ROOT, env=env, stdout=log, stderr=log)


def stop(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


def read_ready():
    try:
        with OPENER.open(ADDRESS, timeout=.2) as r:
            return r.status == 200 and json.load(r) == {"status": "ready", "service": "cee-stockfish"}
    except (urllib.error.URLError, TimeoutError):
        return False


def run(binary, timing=True):
    with tempfile.TemporaryFile() as log, tempfile.TemporaryFile() as output:
        proc, client = None, None
        peak = 0
        try:
            assert not read_ready(), "Port 8765 already serves a CEE runtime"
            t0 = time.monotonic()
            proc = server(binary, log)
            while proc.poll() is None and time.monotonic() - t0 < 15:
                peak = max(peak, rss_kib(proc.pid))
                if read_ready():
                    break
                time.sleep(.015)
            else:
                assert not timing, "Health endpoint not ready"
                assert proc.wait(timeout=1) != 0 and not read_ready()
                log.seek(0)
                assert b"runtime_verification_failed" in log.read()
                return None
            assert timing, "Unverified binary reached HTTP readiness"
            ready = time.monotonic()
            client = subprocess.Popen([sys.executable, "-B", "tests/chess_mcp_transport.py"],
                                      cwd=ROOT, stdout=output, stderr=log)
            while client.poll() is None and time.monotonic() - ready < 30:
                peak = max(peak, rss_kib(proc.pid))
                time.sleep(.008)
            assert client.poll() == 0, "MCP client did not pass"
            end = time.monotonic()
            assert 0 < peak < MEMORY_KIB, "Sampled RSS exceeded target"
            output.seek(0)
            results = json.load(output)
            return {"readiness_ms": round((ready-t0)*1000),
                    "client_suite_ms": round((end-ready)*1000), "peak_tree_rss_kib_sampled": peak,
                    "mate_san": results["fen"]["positions"][0]["lines"][0]["pv_san"][0],
                    "multipv_fen": len(results["fen"]["positions"][0]["lines"]),
                    "pgn_plies": results["pgn"]["plies_read"],
                    "pgn_critical_positions": len(results["pgn"]["positions"]),
                    "protocol": results["protocol"],
                    "bounds_rejected": results["depth_above_limit_rejected"]}
        except (AssertionError, subprocess.TimeoutExpired):
            log.seek(0)
            print(log.read().decode("utf-8", errors="replace")[-12000:], file=sys.stderr)
            raise
        finally:
            stop(client)
            stop(proc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    assert sys.platform == "linux"
    binary = args.binary.resolve()
    with binary.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == BINARY_SHA
    runs = [run(binary) for _ in range(3)]
    with tempfile.TemporaryDirectory() as temp:
        invalid = Path(temp) / "fake-stockfish"
        invalid.write_bytes(b"synthetic intentionally invalid binary")
        assert run(invalid, timing=False) is None
    print(json.dumps({"runs": runs, "invalid_binary_denied_before_ready": True}, indent=2))


if __name__ == "__main__":
    main()
