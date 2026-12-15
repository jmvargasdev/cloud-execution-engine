# Private Stockfish MCP startup preflight

This is a loopback runtime for a trusted sidecar on the same isolated host.
It is not a public service, OAuth implementation, or evidence of a ChatGPT call.
Do not bind it directly to a public port or use a public reverse proxy without
independently enforcing authentication and authorization.

## Reproduce on Linux x86-64 with Python 3.12
1. In a temporary environment, install cee/chess-mcp-observed-requirements.txt.
   This records observed versions, not a signed lock or SBOM.
2. Create an empty staging directory. Fetch and verify the upstream archive
   and executable using the already pinned cee.stockfish_provision.provision:
   `python -c "from pathlib import Path; from cee.stockfish_provision import provision; print(provision(Path('staged')))"`
3. Start the existing MCP adapter with the staged binary:
   `python -m cee.chess_mcp_private staged/stockfish`
   It verifies the exact executable hash and chess version before listening on
   127.0.0.1:8765. GET /health means the Python listener loaded with the
   verified binary, not that a remote user is authenticated or an analysis ran.
4. With no other process listening there, run the opt-in preflight:
   `python -m tests.chess_mcp_private_smoke staged/stockfish`
   It runs three new server processes, verifies health, discovers and calls the
   real MCP tool over HTTP, screens three PGN positions, and rejects a wrong
   binary before readiness. Existing provisioning download is blocked during
   the test. The test reports application startup and sampled process-tree
   RSS on that Linux host. It does not simulate a hosting platform waking,
   networking, timeouts, CPU throttling or a strict aggregate memory cap.

Do not redistribute the staged executable in this repository. Track upstream
license and source obligations before distributing any hosting artifact.
