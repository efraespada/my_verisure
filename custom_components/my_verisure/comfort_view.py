"""Deliver a display-only Comfort observation over authenticated HTTP."""

from aiohttp import web

from .core.application.comfort_thresholds import (
    ComfortThresholdReviewConflict, ComfortThresholdUnconfirmed, comfort_threshold_input,
)
from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import (
    NO_STORE, PrivateInstallationSessionView, read_private_settings_body, require_private_reference,
)


class ComfortView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/comfort/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:comfort"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        observation = await self.read_result(coordinator.async_comfort_observation(scope, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, **observation}, headers=NO_STORE)


class ComfortThresholdsView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/comfort_thresholds/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:comfort_thresholds"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=False)

    async def put(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=True)

    async def _execute(self, request: web.Request, entry_id: str, *, write: bool) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id, allow_body=write)
        actor, allowed = self.actor(request, user_allowed)
        target = require_private_reference(request, "X-My-Verisure-Device", 64)
        update = None
        if write:
            token = require_private_reference(request, "X-My-Verisure-Review", 32)
            try:
                desired = comfort_threshold_input(await read_private_settings_body(request))
            except ManagementError:
                raise web.HTTPBadRequest(headers=NO_STORE) from None
            update = (token, desired)
        try:
            settings, review, changed = await coordinator.async_comfort_thresholds(scope, target, actor, allowed, update)
        except ManagementVerificationRequired as exc:
            if exc.operation_accepted:
                raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
            raise web.HTTPConflict(headers=NO_STORE) from None
        except (ComfortThresholdReviewConflict, ComfortThresholdUnconfirmed):
            raise web.HTTPPreconditionFailed(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return self.json({
            "entry_id": entry_id, "scope": scope, "target": target,
            "settings": settings.response(), "review": review, "changed": changed,
        }, headers=NO_STORE)
