"""Serve the private installation doorbell observation."""

import time

from aiohttp import web

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import NO_STORE, PrivateInstallationView


class DoorbellRoutingView(PrivateInstallationView):
    url = r"/api/my_verisure/doorbell_routing/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:doorbell_routing"
    reference_header = "X-My-Verisure-Scope"
    reference_length = 64

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        try:
            routing = await coordinator.async_doorbell_routing(scope, user_allowed)
        except ManagementVerificationRequired:
            raise web.HTTPConflict(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return self.json({"entry_id": entry_id, "scope": scope, "routing": routing, "received_at": time.time()}, headers=NO_STORE)
