"""Deliver a display-only Comfort observation over authenticated HTTP."""

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView


class ComfortView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/comfort/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:comfort"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        observation = await self.read_result(coordinator.async_comfort_observation(scope, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, **observation}, headers=NO_STORE)
