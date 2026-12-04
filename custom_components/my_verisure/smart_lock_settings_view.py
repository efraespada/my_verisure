"""Serve one selected Verisure lock's settings in the private panel."""

import time

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView, require_private_reference


class SmartLockSettingsView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/smart_lock_settings/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:smart_lock_settings"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        reference = "physical_" + require_private_reference(request, "X-My-Verisure-Device", 64)
        _, allowed = self.actor(request, user_allowed)
        settings = await self.read_result(coordinator.async_smart_lock_settings(scope, reference, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, "reference": reference, "settings": settings,
                          "received_at": time.time()}, headers=NO_STORE)
