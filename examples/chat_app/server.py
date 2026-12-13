"""Your app's server, between your customers' browsers and a Loamz Agents deployment.

    LOAMZ_URL=https://agents.example.com LOAMZ_DEPLOYMENT=dep_... LOAMZ_DEPLOYMENT_KEY_FILE=key.txt \
        uv run python examples/chat_app/server.py

The browser talks AG-UI to this server (`POST /agent`, `POST /agent/stop`), for example with `@ag-ui/client` or CopilotKit. This server
adds the two things a browser must never decide:

- the deployment's key, which stays here and never reaches a browser;
- who the customer is, taken from *your* sign-in and never from the request.

Everything else passes through as it is, and the answer streams back as it is written. Loamz keeps the conversation: it reads only the
newest message of each request, so a browser cannot change what the agent said before.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

#: A demo stands in for your sign-in: a cookie set by `POST /demo/sign-in?user=...`. Replace `signed_in` with your own.
DEMO_COOKIE = "demo_user"
PASSED_BACK = ("content-type", "cache-control")


def signed_in(request: Request) -> str | None:
    """Who is signed in to your app. Take it from your own session, never from the body or a header the browser sets."""
    return request.cookies.get(DEMO_COOKIE) or None


def read_key() -> str:
    path = os.environ.get("LOAMZ_DEPLOYMENT_KEY_FILE")
    key = Path(path).read_text().strip() if path else os.environ.get("LOAMZ_DEPLOYMENT_KEY", "")
    if not key:
        raise SystemExit(
            "set LOAMZ_DEPLOYMENT_KEY_FILE (or LOAMZ_DEPLOYMENT_KEY) to the deployment's key"
        )
    return key


def make_app(
    url: str, deployment: str, key: str, client: httpx.AsyncClient | None = None
) -> Starlette:
    """The app. `client` is for tests; by default one is made with no time limit on a streamed answer."""
    loamz = client or httpx.AsyncClient(timeout=httpx.Timeout(30, read=None))
    endpoint = f"{url.rstrip('/')}/api/v1/ag-ui/{deployment}"

    async def forward(request: Request, path: str) -> Response:
        user = signed_in(request)
        if user is None:
            return JSONResponse({"detail": "sign in first"}, status_code=401)
        upstream = loamz.build_request(
            "POST",
            endpoint + path,
            content=await request.body(),
            headers={
                "authorization": f"Bearer {key}",
                "loamz-user": user,
                "content-type": "application/json",
                "accept": "text/event-stream",
            },
        )
        answer = await loamz.send(upstream, stream=True)
        headers = {name: answer.headers[name] for name in PASSED_BACK if name in answer.headers}
        return StreamingResponse(
            answer.aiter_raw(),
            status_code=answer.status_code,
            headers=headers,
            background=BackgroundTask(answer.aclose),
        )

    async def agent(request: Request) -> Response:
        return await forward(request, "")

    async def stop(request: Request) -> Response:
        return await forward(request, "/stop")

    async def demo_sign_in(request: Request) -> Response:
        user = request.query_params.get("user", "")
        response = JSONResponse({"signed_in": user})
        response.set_cookie(DEMO_COOKIE, user, httponly=True, samesite="strict")
        return response

    return Starlette(
        routes=[
            Route("/agent", agent, methods=["POST"]),
            Route("/agent/stop", stop, methods=["POST"]),
            Route("/demo/sign-in", demo_sign_in, methods=["POST"]),
        ]
    )


if __name__ == "__main__":
    import uvicorn

    app = make_app(os.environ["LOAMZ_URL"], os.environ["LOAMZ_DEPLOYMENT"], read_key())
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8010")))
