"""
Grant API — Garena guest token grant proxy.

Usage:
    GET /grant?API_KEY=ShadowGMRFF&uid=<uid>&password=<hash>

Env vars (optional):
    GRANT_API_KEY  default "ShadowGMRFF"
    GRANT_TIMEOUT  default 15
    GRANT_PROXY    default none
    GRANT_HOST     default 0.0.0.0
    GRANT_PORT     default 8000

Run:
    python app.py
"""

import gzip
import json
import logging
import os
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

# ───────────────────────── config ─────────────────────────
SERVER_KEY = os.getenv("GRANT_API_KEY", "ShadowGMRFF").strip()
TIMEOUT    = float(os.getenv("GRANT_TIMEOUT", "15"))
PROXY      = os.getenv("GRANT_PROXY", "").strip() or None
HOST       = os.getenv("GRANT_HOST", "0.0.0.0")
PORT       = int(os.getenv("GRANT_PORT", "8000"))

GRANT_URL = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest/token:grant"

FIXED_BODY = {
    "client_id": 100067,
    "client_secret": "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3",
    "client_type": 2,
    "device_id": "",
    "response_type": "token",
}

HEADERS = {
    "User-Agent": "GarenaMSDK/4.0.44(sdk_gphone64_x86_64 ;Android 17;en;US;app 2.133.1 2019118527;)",
    "Accept": "application/json",
    "Content-Type": "application/json; charset=utf-8",
    "Connection": "Keep-Alive",
    "Accept-Encoding": "gzip",
}

log = logging.getLogger("grant")
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)


# ───────────────────────── client ─────────────────────────
client: httpx.AsyncClient | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global client
    client = httpx.AsyncClient(
        timeout=TIMEOUT,
        proxy=PROXY,
        headers=HEADERS,
        follow_redirects=False,
    )
    log.info(
        "grant api ready | key=%s... | proxy=%s",
        SERVER_KEY[:4], "yes" if PROXY else "no",
    )
    yield
    if client:
        await client.aclose()


app = FastAPI(lifespan=lifespan)


# ───────────────────────── helpers ─────────────────────────
def _err(msg: str, status: int = 400, code: int = -1) -> JSONResponse:
    return JSONResponse({"code": code, "error": msg}, status_code=status)


def _decode(raw: bytes, encoding: str | None) -> bytes:
    if encoding == "gzip":
        try:
            return gzip.decompress(raw)
        except Exception:
            pass
    return raw


# ───────────────────────── routes ─────────────────────────
@app.get("/grant")
async def grant(
    uid: str = Query(..., description="guest uid"),
    password: str = Query(..., description="guest password (hashed)"),
    API_KEY: str = Query("", description="api key"),
):
    if API_KEY != SERVER_KEY:
        return _err("invalid API_KEY", 403, 1001)
    if not uid.strip() or not password.strip():
        return _err("uid/password required", 400, 1002)

    body = dict(FIXED_BODY)
    body["uid"] = int(uid) if uid.isdigit() else uid
    body["password"] = password

    try:
        r = await client.post(GRANT_URL, json=body)
    except httpx.RequestError as e:
        log.warning("upstream error uid=%s: %r", uid, e)
        return _err(f"upstream error: {e!r}", 502, 1003)

    raw = _decode(r.content, r.headers.get("content-encoding"))

    try:
        payload = json.loads(raw)
    except Exception:
        return _err(f"non-json upstream: {raw[:200]!r}", 502, 1004)

    if r.status_code == 429 or (
        isinstance(payload, dict) and payload.get("code") == 1006
    ):
        log.warning("429 upstream uid=%s", uid)
        return JSONResponse(
            {"code": 429, "error": "error_too_many_requests"},
            status_code=429,
        )

    if r.status_code != 200:
        return JSONResponse(payload, status_code=r.status_code)

    return JSONResponse(payload)


@app.get("/health")
async def health():
    return {"ok": True}


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")