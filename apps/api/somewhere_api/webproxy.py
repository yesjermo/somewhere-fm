"""Single-container deploy: the API owns the public port and passes every non-API request to the
Next.js server on a private port. /api and /ws routes are registered first, so they never get here.
Only installed when WEB_UPSTREAM is set; local development runs the two servers separately.
"""

from __future__ import annotations

import httpx
from fastapi import FastAPI, Request
from starlette.background import BackgroundTask
from starlette.responses import StreamingResponse

HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length"}


def mount_web_proxy(app: FastAPI, upstream: str) -> None:
    client = httpx.AsyncClient(base_url=upstream.rstrip("/"), timeout=30)

    @app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], include_in_schema=False)
    async def web(path: str, request: Request):
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
        headers["x-forwarded-host"] = request.headers.get("host", "")
        headers["x-forwarded-proto"] = request.headers.get("x-forwarded-proto", request.url.scheme)
        req = client.build_request(request.method, "/" + path, params=request.query_params, headers=headers, content=await request.body())
        res = await client.send(req, stream=True)
        # raw bytes keep the upstream's compression, so its content-encoding header stays valid
        out = {k: v for k, v in res.headers.items() if k.lower() not in HOP}
        return StreamingResponse(res.aiter_raw(), status_code=res.status_code, headers=out, background=BackgroundTask(res.aclose))
