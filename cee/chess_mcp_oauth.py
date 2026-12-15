"""OAuth-protected Stockfish MCP resource server; does not issue tokens."""
import argparse
import asyncio
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
import httpx
import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse
import uvicorn

from cee.chess_mcp import build

SCOPE = "stockfish:analyze"
MAX_TOKEN = 8192
JWKS_TTL = 300


def https_parts(value: str):
    u = urlsplit(value)
    if (u.scheme != "https" or not u.hostname or u.username or u.password or
            u.query or u.fragment or u.netloc != u.hostname):
        raise ValueError("require canonical HTTPS URL without explicit port or credentials")
    return u


@dataclass(frozen=True)
class OAuthConfig:
    resource: str
    issuer: str
    jwks: str
    client_id: str
    owner_subject: str

    def __post_init__(self):
        if https_parts(self.resource).path != "/mcp":
            raise ValueError("resource must identify the exact /mcp URL")
        if https_parts(self.issuer).netloc != https_parts(self.jwks).netloc:
            raise ValueError("keys must be on the configured issuer host")
        if any(not v or v.strip() != v for v in (self.client_id, self.owner_subject)):
            raise ValueError("OAuth client and owner subject are required")


class SigningKeys:
    """Bounded HTTPS fetch, no redirects, and no re-fetch on unknown token kid."""
    def __init__(self, url: str):
        self.url = url
        self.until = 0.0
        self.keys = {}
        self.lock = asyncio.Lock()

    async def get(self, kid: str):
        if time.monotonic() >= self.until:
            async with self.lock:
                if time.monotonic() >= self.until:
                    self.keys = {}
                    try:
                        self.keys = await asyncio.wait_for(self._fetch(), timeout=3)
                    except (httpx.HTTPError, ValueError, TimeoutError, TypeError, jwt.PyJWTError):
                        pass
                    self.until = time.monotonic() + (JWKS_TTL if self.keys else 15)
        return self.keys.get(kid)

    async def _fetch(self):
        async with httpx.AsyncClient(timeout=2, follow_redirects=False, trust_env=False) as client:
            async with client.stream("GET", self.url, headers={"Accept": "application/json"}) as response:
                response.raise_for_status()
                blob = bytearray()
                async for part in response.aiter_bytes(chunk_size=4096):
                    blob.extend(part)
                    if len(blob) > 65536:
                        raise ValueError("key response too large")
        doc = json.loads(blob)
        entries = doc.get("keys") if isinstance(doc, dict) else None
        if not isinstance(entries, list) or not 0 < len(entries) <= 32:
            raise ValueError("invalid signing key set")
        result = {}
        for entry in entries:
            if not isinstance(entry, dict) or entry.get("kty") != "RSA":
                continue
            kid = entry.get("kid")
            if (not isinstance(kid, str) or not 0 < len(kid) <= 128 or
                    entry.get("use", "sig") != "sig" or entry.get("alg", "RS256") != "RS256"):
                continue
            if kid in result:
                raise ValueError("duplicate signing key ID")
            key = jwt.PyJWK.from_dict(entry, algorithm="RS256").key
            if not isinstance(key, RSAPublicKey) or key.key_size < 2048:
                raise ValueError("invalid public key")
            result[kid] = key
        return result


class OwnerVerifier:
    def __init__(self, config: OAuthConfig, keys=None):
        self.config = config
        self.keys = keys if keys is not None else SigningKeys(config.jwks)

    async def verify_token(self, token: str):
        if len(token) > MAX_TOKEN or not token.isascii():
            return None
        try:
            headers = jwt.get_unverified_header(token)
            kid = headers.get("kid")
            if (headers.get("alg") != "RS256" or
                    headers.get("typ") not in ("at+jwt", "application/at+jwt") or
                    not isinstance(kid, str) or not 0 < len(kid) <= 128 or
                    any(k in headers for k in ("jku", "jwk", "x5u", "crit"))):
                return None
            key = await self.keys.get(kid)
            if key is None:
                return None
            c = jwt.decode(token, key, algorithms=["RS256"],
                           issuer=self.config.issuer, audience=self.config.resource,
                           options={"require": ["iss", "aud", "sub", "exp", "iat", "jti", "client_id"]})
            if c["sub"] != self.config.owner_subject or c["client_id"] != self.config.client_id:
                return None
            if (type(c["exp"]) is not int or type(c["iat"]) is not int or
                    not 0 < c["exp"] - c["iat"] <= 3600 or
                    not isinstance(c["jti"], str) or not c["jti"]):
                return None
            scopes = c.get("scope", "")
            if not isinstance(scopes, str):
                return None
            return AccessToken(token=token, client_id=c["client_id"],
                               scopes=scopes.split(), expires_at=c["exp"],
                               resource=self.config.resource)
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError):
            return None


def app_for(binary: Path, config: OAuthConfig, keys=None, *, cve_enabled=False):
    allowed = [https_parts(config.resource).netloc, "127.0.0.1:*"]
    mcp = FastMCP(
        "CEE Stockfish", stateless_http=True, json_response=True,
        auth=AuthSettings(issuer_url=config.issuer, resource_server_url=config.resource,
                          required_scopes=[SCOPE]),
        token_verifier=OwnerVerifier(config, keys),
        transport_security=TransportSecuritySettings(allowed_hosts=allowed, allowed_origins=[]),
    )
    domain = "https://" + https_parts(config.resource).netloc if cve_enabled else None
    build(binary, server=mcp, cve_domain=domain)

    @mcp.custom_route("/health", methods=["GET"])
    async def health(_: Request):
        return JSONResponse({"status": "ready", "service": "cee-stockfish-oauth"})

    return mcp.streamable_http_app()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--behind-tls-proxy", action="store_true")
    args = parser.parse_args()
    config = OAuthConfig(*(os.environ["CEE_OAUTH_" + key] for key in
                           ("RESOURCE", "ISSUER", "JWKS", "CLIENT_ID", "OWNER_SUBJECT")))
    logging.getLogger("chess").setLevel(logging.CRITICAL)
    uvicorn.run(app_for(args.binary, config), host="0.0.0.0" if args.behind_tls_proxy else "127.0.0.1",
                port=int(os.environ.get("PORT", "8765")), access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
