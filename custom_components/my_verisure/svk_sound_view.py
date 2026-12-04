"""Serve the selected keypad's reviewed sound settings privately."""

import time

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .core.application.svk_sound import SvkSoundUnconfirmed, svk_sound_settings
from .private_installation_http import NO_STORE, PrivateInstallationView, read_private_settings_body, require_private_reference


class SvkSoundView(PrivateInstallationView):
    url = r"/api/my_verisure/svk_sound/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:svk_sound"
    reference_header = "X-My-Verisure-Scope"
    reference_length = 64

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=False)

    async def put(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=True)

    async def _execute(self, request: web.Request, entry_id: str, *, write: bool) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id, allow_body=write)
        reference = "physical_" + require_private_reference(request, "X-My-Verisure-Device", 64)
        update = None
        if write:
            token = require_private_reference(request, "X-My-Verisure-Review", 32)
            try:
                desired = svk_sound_settings(await read_private_settings_body(request))
            except ManagementError:
                raise web.HTTPBadRequest(headers=NO_STORE) from None
            update = (token, desired)
        try:
            levels, review, changed = await coordinator.async_svk_sound_levels(
                scope, reference, request[KEY_HASS_USER].id, user_allowed, update,
            )
        except ManagementVerificationRequired as exc:
            if exc.operation_accepted:
                raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
            raise web.HTTPConflict(headers=NO_STORE) from None
        except SvkSoundUnconfirmed:
            raise web.HTTPPreconditionFailed(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return self.json({"entry_id": entry_id, "scope": scope, "reference": reference, "levels": levels,
                          "received_at": time.time(), "review": review, "changed": changed}, headers=NO_STORE)
