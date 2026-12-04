"""Shared admission for authenticated, uncacheable installation responses."""

import asyncio
from collections.abc import Callable
import json
import re
from typing import Any

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.core import HomeAssistant

from .coordinator import MyVerisureDataUpdateCoordinator
from .management_websocket import entry_coordinator

NO_STORE = {"Cache-Control": "no-store"}


def _unique_json_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON member")
    return result


async def read_private_settings_body(request: web.Request) -> dict[str, Any]:
    """Read a bounded JSON object with unambiguous fields."""
    if request.content_type != "application/json":
        raise web.HTTPBadRequest(headers=NO_STORE)
    try:
        async with asyncio.timeout(10):
            try:
                await request.content.readexactly(513)
            except asyncio.IncompleteReadError as exc:
                payload = json.loads(exc.partial.decode("utf-8"), object_pairs_hook=_unique_json_members)
            else:
                raise web.HTTPBadRequest(headers=NO_STORE)
    except (TimeoutError, UnicodeError, ValueError, RecursionError):
        raise web.HTTPBadRequest(headers=NO_STORE) from None
    if not isinstance(payload, dict):
        raise web.HTTPBadRequest(headers=NO_STORE)
    return payload


def require_private_reference(request: web.Request, header: str, length: int) -> str:
    references = request.headers.getall(header, [])
    if len(references) != 1 or re.fullmatch(rf"[a-f0-9]{{{length}}}", references[0]) is None:
        raise web.HTTPBadRequest(headers=NO_STORE)
    return references[0]


class PrivateInstallationView(HomeAssistantView):
    reference_header: str
    reference_length: int

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def admit(
        self, request: web.Request, entry_id: str, *, allow_body: bool = False,
    ) -> tuple[MyVerisureDataUpdateCoordinator, str, Callable[[], bool]]:
        user = request[KEY_HASS_USER]

        def user_allowed() -> bool:
            return bool(user.is_active and user.is_admin)

        if not user_allowed():
            raise web.HTTPForbidden(headers=NO_STORE)
        if request.query_string or (request.can_read_body and not allow_body):
            raise web.HTTPBadRequest(headers=NO_STORE)
        reference = require_private_reference(request, self.reference_header, self.reference_length)
        coordinator = entry_coordinator(self.hass.config_entries.async_get_entry(entry_id))
        if coordinator is None:
            raise web.HTTPNotFound(headers=NO_STORE)
        return coordinator, reference, user_allowed
