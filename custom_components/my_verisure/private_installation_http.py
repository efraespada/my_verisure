"""Shared admission for authenticated, uncacheable installation responses."""

from collections.abc import Callable
import re

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.core import HomeAssistant

from .coordinator import MyVerisureDataUpdateCoordinator
from .management_websocket import entry_coordinator

NO_STORE = {"Cache-Control": "no-store"}


class PrivateInstallationView(HomeAssistantView):
    reference_header: str
    reference_length: int

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def admit(self, request: web.Request, entry_id: str) -> tuple[MyVerisureDataUpdateCoordinator, str, Callable[[], bool]]:
        user = request[KEY_HASS_USER]

        def user_allowed() -> bool:
            return bool(user.is_active and user.is_admin)

        if not user_allowed():
            raise web.HTTPForbidden(headers=NO_STORE)
        references = request.headers.getall(self.reference_header, [])
        if (request.query_string or request.can_read_body or len(references) != 1
                or re.fullmatch(rf"[a-f0-9]{{{self.reference_length}}}", references[0]) is None):
            raise web.HTTPBadRequest(headers=NO_STORE)
        coordinator = entry_coordinator(self.hass.config_entries.async_get_entry(entry_id))
        if coordinator is None:
            raise web.HTTPNotFound(headers=NO_STORE)
        return coordinator, references[0], user_allowed
