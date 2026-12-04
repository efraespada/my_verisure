"""Private HA contact language view shared by the panel and native link."""

from aiohttp import web
from homeassistant.components.http import KEY_HASS_USER

from .core.application.contact_language import ContactLanguageUnconfirmed, contact_language_id
from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import NO_STORE, PrivateInstallationView, require_private_reference


class ContactLanguageView(PrivateInstallationView):
    url = r"/api/my_verisure/contact_language/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:contact_language"
    reference_header = "X-My-Verisure-Scope"
    reference_length = 64

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=False)

    async def put(self, request: web.Request, entry_id: str) -> web.Response:
        return await self._execute(request, entry_id, write=True)

    async def _execute(self, request: web.Request, entry_id: str, *, write: bool) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        update = None
        if write:
            reference = require_private_reference(request, "X-My-Verisure-Review", 32)
            values = request.headers.getall("X-My-Verisure-Language", [])
            if len(values) != 1:
                raise web.HTTPBadRequest(headers=NO_STORE)
            try:
                update = (reference, contact_language_id(values[0]))
            except ManagementError:
                raise web.HTTPBadRequest(headers=NO_STORE) from None
        try:
            observed, review, changed = await coordinator.async_contact_language(
                scope, request[KEY_HASS_USER].id, user_allowed, update,
            )
        except ManagementVerificationRequired as exc:
            if exc.operation_accepted:
                raise web.HTTPPreconditionRequired(headers=NO_STORE) from None
            raise web.HTTPConflict(headers=NO_STORE) from None
        except ContactLanguageUnconfirmed:
            raise web.HTTPPreconditionFailed(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except MyVerisureError:
            raise web.HTTPNotFound(headers=NO_STORE) from None
        language = observed.language
        return self.json({
            "entry_id": entry_id, "scope": scope, "current": language.current if language is not None else None,
            "options": language.choices() if language is not None else [], "channels": observed.channels,
            "review": review, "changed": changed,
        }, headers=NO_STORE)
