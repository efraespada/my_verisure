"""Serve one selected lock's settings and reviewed configuration edits."""

import time

from aiohttp import web

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management_access import ManagementVerificationRequired
from .core.application.smart_lock_settings import (
    SmartLockAutolockChange, SmartLockChange, SmartLockSettingsUnconfirmed, valid_assistant_time, valid_autolock_time,
)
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
        prepare = prepare_autolock = False
        if write:
            token = require_private_reference(request, "X-My-Verisure-Review", 32)
            body = await read_private_settings_body(request)
            change: SmartLockChange
            if body.keys() == {"seconds"} and valid_assistant_time(body["seconds"]):
                change = body["seconds"]
            elif body.keys() == {"active"} and type(body["active"]) is bool:
                change = SmartLockAutolockChange(active=body["active"])
            elif body.keys() == {"timeout_seconds"} and valid_autolock_time(body["timeout_seconds"]):
                change = SmartLockAutolockChange(timeout_seconds=body["timeout_seconds"])
            else:
                raise web.HTTPBadRequest(headers=NO_STORE)
            update = (token, change)
        else:
            review_headers = request.headers.getall("X-My-Verisure-Review", [])
            if review_headers and review_headers not in (["request"], ["settings"]):
                raise web.HTTPBadRequest(headers=NO_STORE)
            prepare = bool(review_headers)
            prepare_autolock = review_headers == ["settings"]
        try:
            settings, review, changed = await coordinator.async_smart_lock_settings(
                scope, reference, actor, allowed, prepare=prepare, prepare_autolock=prepare_autolock, update=update,
            )
        except ManagementVerificationRequired as exc:
            if exc.operation_accepted:
                raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
            raise web.HTTPConflict(headers=NO_STORE) from None
        except SmartLockSettingsUnconfirmed:
            raise web.HTTPPreconditionFailed(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        result = {"entry_id": entry_id, "scope": scope, "reference": reference, "settings": settings, "received_at": time.time()}
        if prepare or write:
            result.update({"review": review.token if review is not None else None, "changed": changed})
        if prepare_autolock:
            result["autolock_editable"] = review is not None and review.calibration_type is not None
        return self.json(result, headers=NO_STORE)
