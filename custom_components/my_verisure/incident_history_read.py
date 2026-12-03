"""Deliver volatile incident reads through authenticated HA HTTP."""

from collections.abc import Awaitable, Callable
from hashlib import sha256
from typing import TypeVar

from aiohttp import web
from homeassistant.components.http import KEY_HASS_REFRESH_TOKEN_ID, KEY_HASS_USER

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import NO_STORE, PrivateInstallationView, require_private_reference

_Result = TypeVar("_Result")


class _IncidentRead(PrivateInstallationView):
    reference_header = "X-My-Verisure-Scope"
    reference_length = 64

    def actor(self, request: web.Request, user_allowed: Callable[[], bool]) -> tuple[str, Callable[[], bool]]:
        user = request[KEY_HASS_USER]
        token_id = request.get(KEY_HASS_REFRESH_TOKEN_ID)
        if not isinstance(token_id, str) or not token_id:
            raise web.HTTPForbidden(headers=NO_STORE)

        def allowed() -> bool:
            token = self.hass.auth.async_get_refresh_token(token_id)
            return user_allowed() and token is not None and token.user.id == user.id

        return sha256(f"{user.id}\0{token_id}".encode()).hexdigest(), allowed

    async def read_result(self, read: Awaitable[_Result]) -> _Result:
        try:
            return await read
        except ManagementVerificationRequired:
            raise web.HTTPConflict(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None


class IncidentHistoryRead(_IncidentRead):
    url = r"/api/my_verisure/incident_history/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_history"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        result = await self.read_result(coordinator.async_read_incident_history(scope, actor, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, **result}, headers=NO_STORE)


class IncidentDetailRead(_IncidentRead):
    url = r"/api/my_verisure/incident_detail/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_detail"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        reference = require_private_reference(request, "X-My-Verisure-Incident", 32)
        result = await self.read_result(coordinator.async_read_incident_detail(scope, actor, reference, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, "reference": reference, **result}, headers=NO_STORE)


class IncidentImagesRead(_IncidentRead):
    url = r"/api/my_verisure/incident_images/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_images"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        incident = require_private_reference(request, "X-My-Verisure-Incident", 32)
        photo = require_private_reference(request, "X-My-Verisure-Photo", 32)
        images = await self.read_result(coordinator.async_read_incident_images(scope, actor, incident, photo, allowed))
        return self.json(
            {"entry_id": entry_id, "scope": scope, "reference": incident, "photo": photo, "images": images},
            headers={**NO_STORE, "X-Content-Type-Options": "nosniff"},
        )
