"""Shared admission for authenticated, uncacheable installation responses."""

from collections.abc import Callable
import re

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.core import HomeAssistant

from .coordinator import MyVerisureDataUpdateCoordinator
from .management_websocket import entry_coordinator

NO_STORE = {"Cache-Control": "no-store"}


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
