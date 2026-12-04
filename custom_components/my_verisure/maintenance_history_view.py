"""Deliver completed maintenance visits through authenticated private HTTP."""

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView


class MaintenanceHistoryView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/maintenance_history/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:maintenance_history"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        history = await self.read_result(coordinator.async_maintenance_history(scope, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, **history}, headers=NO_STORE)
