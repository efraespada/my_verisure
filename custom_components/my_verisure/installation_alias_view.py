"""Private HTTP contract for the remote alias of one installation."""

import asyncio
import json

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.installation_alias import InstallationAliasUnconfirmed, installation_alias_input
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import NO_STORE, PrivateInstallationView, require_private_reference


async def _read_alias(request: web.Request) -> str:
    if request.content_type != "application/json":
        raise web.HTTPBadRequest(headers=NO_STORE)
    try:
        async with asyncio.timeout(10):
            try:
                await request.content.readexactly(513)
            except asyncio.IncompleteReadError as exc:
                payload = json.loads(exc.partial.decode("utf-8"), object_pairs_hook=list)
            else:
                raise web.HTTPBadRequest(headers=NO_STORE)
    except (TimeoutError, UnicodeError, ValueError, RecursionError):
        raise web.HTTPBadRequest(headers=NO_STORE) from None
    if not isinstance(payload, list) or len(payload) != 1 or not isinstance(payload[0], tuple) or payload[0][0] != "alias":
        raise web.HTTPBadRequest(headers=NO_STORE)
    try:
        return installation_alias_input(payload[0][1])
    except ManagementError:
        raise web.HTTPBadRequest(headers=NO_STORE) from None


class InstallationAliasView(PrivateInstallationView):
    url = r"/api/my_verisure/installation_alias/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:installation_alias"
    reference_header = "X-My-Verisure-Scope"
    reference_length = 64

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=False)

    async def put(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=True)

    async def _execute(self, request: web.Request, entry_id: str, *, write: bool) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id, allow_body=write)
        update = None
        if write:
            reference = require_private_reference(request, "X-My-Verisure-Review", 32)
            update = (reference, await _read_alias(request))
        try:
            alias, review, changed = await coordinator.async_installation_alias(
                scope, request[KEY_HASS_USER].id, user_allowed, update,
            )
        except ManagementVerificationRequired as exc:
            if exc.operation_accepted:
                raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
            raise web.HTTPConflict(headers=NO_STORE) from None
        except InstallationAliasUnconfirmed:
            raise web.HTTPPreconditionFailed(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return self.json({
            "entry_id": entry_id, "scope": scope, "alias": alias, "review": review, "changed": changed,
        }, headers=NO_STORE)
