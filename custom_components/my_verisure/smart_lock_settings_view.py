"""Serve one selected lock's settings and reviewed door assistant edits."""

import time

from aiohttp import web

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management_access import ManagementVerificationRequired
from .core.application.smart_lock_settings import SmartLockAssistantUnconfirmed, valid_assistant_time
from .private_installation_http import NO_STORE, PrivateInstallationSessionView, read_private_settings_body, require_private_reference


class SmartLockSettingsView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/smart_lock_settings/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:smart_lock_settings"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=False)

    async def put(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=True)

    async def _execute(self, request: web.Request, entry_id: str, *, write: bool) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id, allow_body=write)
        reference = "physical_" + require_private_reference(request, "X-My-Verisure-Device", 64)
        actor, allowed = self.actor(request, user_allowed)
        update = None
        prepare = False
        if write:
            token = require_private_reference(request, "X-My-Verisure-Review", 32)
            body = await read_private_settings_body(request)
            if body.keys() != {"seconds"} or not valid_assistant_time(body["seconds"]):
                raise web.HTTPBadRequest(headers=NO_STORE)
            update = (token, body["seconds"])
        else:
            review_headers = request.headers.getall("X-My-Verisure-Review", [])
            if review_headers and review_headers != ["request"]:
                raise web.HTTPBadRequest(headers=NO_STORE)
            prepare = bool(review_headers)
        try:
            settings, review, changed = await coordinator.async_smart_lock_settings(
                scope, reference, actor, allowed, prepare=prepare, update=update,
            )
        except ManagementVerificationRequired as exc:
            if exc.operation_accepted:
                raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
            raise web.HTTPConflict(headers=NO_STORE) from None
        except SmartLockAssistantUnconfirmed:
            raise web.HTTPPreconditionFailed(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        result = {"entry_id": entry_id, "scope": scope, "reference": reference, "settings": settings, "received_at": time.time()}
        if prepare or write:
            result.update({"review": review, "changed": changed})
        return self.json(result, headers=NO_STORE)
