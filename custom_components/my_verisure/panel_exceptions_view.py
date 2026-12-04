"""Serve panel exceptions from Home Assistant's current in-memory receipt."""

from aiohttp import web

from .core.application.management import ManagementError
from .private_installation_http import NO_STORE, PrivateInstallationSessionView


class PanelExceptionsView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/panel_exceptions/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:panel_exceptions"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        try:
            reading = coordinator.read_panel_exceptions(scope, allowed)
        except ManagementError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return self.json({"entry_id": entry_id, "scope": scope, "reading": reading}, headers=NO_STORE)
