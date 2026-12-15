import os
from pathlib import Path
import unittest
from unittest.mock import patch

from starlette.testclient import TestClient

import app


class VercelIngressTests(unittest.TestCase):
    def test_missing_configuration_locks_mcp(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(app, "verify_engine", return_value=True):
            with TestClient(app.make_app()) as client:
                self.assertEqual(client.get("/health").json(), {"status": "engine_verified", "mcp_locked": True})
                self.assertEqual(client.post("/mcp").status_code, 503)
                self.assertEqual(client.get("/_engine/stockfish").status_code, 404)
                self.assertEqual(client.get("/docs").status_code, 404)

    def test_wrong_binary_fails_health(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(app, "BINARY", Path("/nonexistent-fixture")):
            with TestClient(app.make_app()) as client:
                self.assertEqual(client.get("/health").status_code, 503)
                self.assertEqual(client.post("/mcp").status_code, 503)
