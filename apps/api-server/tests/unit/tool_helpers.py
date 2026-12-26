"""Fake HTTP services for tool tests."""

import httpx


def fake_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url="http://fake", transport=httpx.MockTransport(handler))


def json_client(body, seen: list | None = None) -> httpx.AsyncClient:
    """Answer every request with the same JSON and remember what was asked."""

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=body)

    return fake_client(handler)
