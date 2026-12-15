"""JWKS caching with an in-process mock issuer, not a real OAuth provider."""
import json
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import jwt

from cee.chess_mcp_oauth import SigningKeys


class SigningKeyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
        self.jwk["kid"] = "known"

    async def check(self, response, expected):
        calls = []

        def handle(request):
            calls.append(str(request.url))
            return response

        async_client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        url = "https://issuer.example.test/jwks"
        keys = SigningKeys(url)
        with patch("cee.chess_mcp_oauth.httpx.AsyncClient", return_value=async_client):
            self.assertEqual((await keys.get("known")) is not None, expected)
            self.assertIsNone(await keys.get("unknown"))
        self.assertEqual(calls, [url])

    async def test_well_formed_rsa_and_no_fetch_on_unknown_id(self):
        await self.check(httpx.Response(200, json={"keys": [self.jwk]}), True)

    async def test_duplicate_ids_rejected(self):
        await self.check(httpx.Response(200, json={"keys": [self.jwk, self.jwk]}), False)

    async def test_issuer_unavailable_cached_briefly_fail_closed(self):
        await self.check(httpx.Response(503), False)

    async def test_overlarge_keyset_rejected(self):
        await self.check(httpx.Response(200, content=b"x" * 65537), False)
