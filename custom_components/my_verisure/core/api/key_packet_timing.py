"""Opt-in, payload-free timing for the fixed provider key and SMS packets."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from time import monotonic
from types import SimpleNamespace

import aiohttp

from . import management_queries as q

_LOGGER = logging.getLogger(__name__)
_PACKETS = {packet.document: packet.root for packet in (
    q.KEYS, q.KEY_DETAILS, q.KEY_ACTIVATION_DETAILS, q.KEY_ACTIVITY_DETAILS,
    q.RENAME_KEY, q.RENAME_KEY_STATUS, q.SEND_KEY_RENAME_SMS,
)}


@dataclass(slots=True)
class KeyPacketTiming:
    """Record clock boundaries without retaining anybody's request or response."""

    operation: str
    queued_at: float
    gate_ms: int = 0
    started_at: float | None = None
    headers_ms: int | None = None
    body_ms: int | None = None
    status: int | None = None
    redirected: bool = False

    def trace(self) -> aiohttp.TraceConfig:
        self.gate_ms = round((monotonic() - self.queued_at) * 1000)
        trace = aiohttp.TraceConfig()
        trace.on_request_start.append(self._start)
        trace.on_request_redirect.append(self._redirect)
        trace.on_request_end.append(self._headers)
        trace.on_response_chunk_received.append(self._body)
        return trace

    async def _start(self, _client: aiohttp.ClientSession, _context: SimpleNamespace,
                     _params: aiohttp.TraceRequestStartParams) -> None:
        self.started_at = monotonic()

    async def _redirect(self, _client: aiohttp.ClientSession, _context: SimpleNamespace,
                        _params: aiohttp.TraceRequestRedirectParams) -> None:
        self.redirected = True

    async def _headers(self, _client: aiohttp.ClientSession, _context: SimpleNamespace,
                       params: aiohttp.TraceRequestEndParams) -> None:
        self.status = params.response.status
        assert self.started_at is not None
        self.headers_ms = round((monotonic() - self.started_at) * 1000)

    async def _body(self, _client: aiohttp.ClientSession, _context: SimpleNamespace,
                    _params: aiohttp.TraceResponseChunkReceivedParams) -> None:
        assert self.started_at is not None
        self.body_ms = round((monotonic() - self.started_at) * 1000)

    def report(self) -> None:
        if self.started_at is not None:
            _LOGGER.debug(
                "Verisure packet %s status=%s gate_ms=%d headers_ms=%s body_ms=%s redirected=%s",
                self.operation, self.status, self.gate_ms, self.headers_ms, self.body_ms, self.redirected,
            )


def key_packet_timing(query: str, *, response_limit: int | None) -> KeyPacketTiming | None:
    """Trace only known buffered packets when their diagnostic logger is enabled."""
    if response_limit is not None or not _LOGGER.isEnabledFor(logging.DEBUG):
        return None
    operation = _PACKETS.get(query)
    return KeyPacketTiming(operation, monotonic()) if operation is not None else None
