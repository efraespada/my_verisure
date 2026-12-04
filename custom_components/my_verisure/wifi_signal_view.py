"""Serve a private explicit Wi-Fi diagnostic for the installation panel."""

import time

from aiohttp import web

from .core.application.management_access import ManagementVerificationRequired
from .core.application.wifi_signal import WifiSignal
from .private_installation_http import NO_STORE, PrivateInstallationSessionView


class WifiSignalView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/wifi_signal/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:wifi_signal"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)

        async def measure() -> WifiSignal:
            try:
                return await coordinator.async_wifi_signal(scope, allowed)
            except ManagementVerificationRequired as exc:
                if exc.operation_accepted:
                    raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
                raise

        reading = await self.read_result(measure())
        return self.json({"entry_id": entry_id, "scope": scope, "reading": reading, "received_at": time.time()}, headers=NO_STORE)
