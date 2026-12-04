"""Deliver an explicit installation-wide or detector-specific read."""

import time

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView, require_private_reference

_DEVICE_HEADER = "X-My-Verisure-Device"


class SensorSuspensionsView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/sensor_suspensions/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:sensor_suspensions"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        reference = ("physical_" + require_private_reference(request, _DEVICE_HEADER, 64)
                     if _DEVICE_HEADER in request.headers else None)
        _, allowed = self.actor(request, user_allowed)
        readings = await self.read_result(coordinator.async_sensor_suspensions(scope, reference, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, "reference": reference, "reading": readings,
                          "received_at": time.time()}, headers=NO_STORE)
