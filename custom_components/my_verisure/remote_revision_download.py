"""Private Home Assistant attachment transport for one observed inspection."""

import re

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER, HomeAssistantView
from homeassistant.core import HomeAssistant

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .management_websocket import entry_coordinator

_NO_STORE = {"Cache-Control": "no-store"}


class RemoteRevisionDownload(HomeAssistantView):
    """Return the bytes to the authenticated admin using a single fixed operation."""

    url = r"/api/my_verisure/remote_revision_report/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:remote_revision_report"

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        user = request[KEY_HASS_USER]

        def user_allowed() -> bool:
            return bool(user.is_active and user.is_admin)

        if not user_allowed():
            raise web.HTTPForbidden(headers=_NO_STORE)
        references = request.headers.getall("X-My-Verisure-Observation", [])
        if request.query_string or request.can_read_body or len(references) != 1 or re.fullmatch(r"[a-f0-9]{32}", references[0]) is None:
            raise web.HTTPBadRequest(headers=_NO_STORE)
        coordinator = entry_coordinator(self.hass.config_entries.async_get_entry(entry_id))
        if coordinator is None:
            raise web.HTTPNotFound(headers=_NO_STORE)
        try:
            date, content = await coordinator.async_remote_revision_report(references[0], user_allowed)
        except ManagementVerificationRequired:
            raise web.HTTPConflict(headers=_NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=_NO_STORE) from None
        except (ManagementError, MyVerisureError):
            raise web.HTTPNotFound(headers=_NO_STORE) from None
        return web.Response(body=content, content_type="application/pdf", headers={
            **_NO_STORE,
            "Content-Disposition": f'attachment; filename="my-verisure-remote-inspection-{date}.pdf"',
            "X-Content-Type-Options": "nosniff",
        })
