"""Verify provider timing without exposing synthetic request or response fields."""

import logging
from types import SimpleNamespace

from aiohttp import web
import pytest

from custom_components.my_verisure.core.api import base_client, key_packet_timing, management_queries as q
from custom_components.my_verisure.core.api.base_client import BaseClient
from custom_components.my_verisure.core.application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureServiceBlockedError,
)


@pytest.mark.parametrize("redirected", [False, True])
async def test_fixed_packet_timing_measures_http_headers_and_body_without_an_extra_read(
    aiohttp_server, socket_enabled, monkeypatch, caplog, redirected,
):
    calls = []

    async def inventory(request):
        calls.append(request.path)
        assert request.headers["auth"] == "invented-credential"
        body = await request.json()
        assert body["variables"] == {"numinst": "invented-installation"}
        if redirected and request.path == "/provider":
            raise web.HTTPTemporaryRedirect(location="/invented-private-redirect")
        return web.json_response({"data": {"xSKeys": {"keysList": [{"alias": "invented alias"}]}}})

    app = web.Application()
    app.router.add_post("/provider", inventory)
    app.router.add_post("/invented-private-redirect", inventory)
    server = await aiohttp_server(app)
    monkeypatch.setattr(base_client, "VERISURE_GRAPHQL_URL", str(server.make_url("/provider")))
    ticks = iter((1.0, 1.03, 1.05, 1.25, 1.31))
    monkeypatch.setattr(key_packet_timing, "monotonic", lambda: next(ticks))
    with caplog.at_level(logging.DEBUG, key_packet_timing.__name__):
        answer = await BaseClient(SimpleNamespace())._execute_query_direct(
            q.KEY_DETAILS.document, {"numinst": "invented-installation"}, {"auth": "invented-credential"},
        )
    assert answer["data"]["xSKeys"]["keysList"] == [{"alias": "invented alias"}]
    assert calls == (["/provider", "/invented-private-redirect"] if redirected else ["/provider"])
    timing_messages = [record.getMessage() for record in caplog.records if record.name == key_packet_timing.__name__]
    assert timing_messages == [
        f"Verisure packet xSKeys status=200 gate_ms=30 headers_ms=200 body_ms=260 redirected={redirected}",
    ]


async def test_rejected_http_packet_keeps_header_timing_and_reports_no_body(aiohttp_server, socket_enabled, monkeypatch, caplog):
    async def unauthorized(_request):
        raise web.HTTPUnauthorized(text="invented-diagnostic-body")

    app = web.Application()
    app.router.add_post("/provider", unauthorized)
    server = await aiohttp_server(app)
    monkeypatch.setattr(base_client, "VERISURE_GRAPHQL_URL", str(server.make_url("/provider")))
    ticks = iter((1.0, 1.03, 1.05, 1.25))
    monkeypatch.setattr(key_packet_timing, "monotonic", lambda: next(ticks))
    with caplog.at_level(logging.DEBUG, key_packet_timing.__name__), pytest.raises(MyVerisureAuthenticationError):
        await BaseClient(SimpleNamespace())._execute_query_direct(q.RENAME_KEY.document)
    assert [record.getMessage() for record in caplog.records if record.name == key_packet_timing.__name__] == [
        "Verisure packet xSUpdateKey status=401 gate_ms=30 headers_ms=200 body_ms=None redirected=False",
    ]


async def test_disabled_unknown_streamed_and_unadmitted_packets_make_no_timing_log(caplog):
    method = key_packet_timing.key_packet_timing
    with caplog.at_level(logging.INFO, key_packet_timing.__name__):
        assert method(q.KEY_DETAILS.document, response_limit=None) is None
    with caplog.at_level(logging.DEBUG, key_packet_timing.__name__):
        assert method("query xSKeys(invented-private-operation)", response_limit=None) is None
        assert method(q.KEY_DETAILS.document, response_limit=16) is None
        keys = method(q.RENAME_KEY_STATUS.document, response_limit=None)
        assert keys is not None
        keys.report()
        with pytest.raises(MyVerisureServiceBlockedError):
            await BaseClient(SimpleNamespace(is_service_blocked=True))._execute_query_direct(q.KEY_DETAILS.document)
    assert not [record for record in caplog.records if record.name == key_packet_timing.__name__]
