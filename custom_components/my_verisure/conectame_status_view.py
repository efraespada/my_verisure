"""Serve the Conéctame service status for the selected installation."""

import time

from aiohttp import web

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import NO_STORE, PrivateInstallationView


class ConectameStatusView(PrivateInstallationView):
    url = r"/api/my_verisure/conectame_status/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:conectame_status"
    reference_header = "X-My-Verisure-Scope"
    reference_length = 64

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        try:
            status = await coordinator.async_conectame_status(scope, user_allowed)
        except ManagementVerificationRequired:
            raise web.HTTPConflict(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return self.json({"entry_id": entry_id, "scope": scope, "status": status,
                          "received_at": time.time()}, headers=NO_STORE)
