"""Serve the private Keyring roster without exposing aliases in WebSocket logs."""

from aiohttp import web

from .core.application.key_activity import KeyActivityPage
from .core.application.management import ManagementError
from .keyring import async_sync_keyring, key_activity_device_allowed, key_device_identity
from .private_installation_http import NO_STORE, PrivateInstallationSessionView, read_private_settings_body


class KeyringRead(PrivateInstallationSessionView):
    url = r"/api/my_verisure/keyring/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:keyring"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        user_allowed = self.require_request(request)
        _, actor_allowed = self.actor(request, user_allowed)
        coordinator = self.require_entry(entry_id)

        def guard() -> None:
            if not actor_allowed() or self.require_entry(entry_id) is not coordinator:
                raise ManagementError("The private key inventory is unavailable")

        result = await self.read_result(async_sync_keyring(coordinator, guard))
        return self.json(result, headers=NO_STORE)


class KeyActivityRead(PrivateInstallationSessionView):
    url = r"/api/my_verisure/key_activity/{entry_id:[A-Za-z0-9_-]{1,128}}/{device_id:[a-f0-9]{32}}"
    name = "api:my_verisure:key_activity"

    async def post(self, request: web.Request, entry_id: str, device_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id, allow_body=True)
        _, actor_allowed = self.actor(request, user_allowed)
        reference = key_device_identity(self.hass, coordinator.config_entry, device_id)
        if reference is None:
            raise web.HTTPNotFound(headers=NO_STORE)

        def guard() -> None:
            if (not actor_allowed() or self.require_entry(entry_id) is not coordinator
                    or coordinator.key_activity_view() != scope or not key_activity_device_allowed(coordinator, device_id)
                    or key_device_identity(self.hass, coordinator.config_entry, device_id) != reference):
                raise ManagementError("The private key activity page is unavailable")

        values = await read_private_settings_body(request)
        try:
            page = KeyActivityPage.parse(values)
        except ManagementError:
            raise web.HTTPBadRequest(headers=NO_STORE) from None

        rows = await self.read_result(coordinator.async_key_activity(reference, page, guard))
        return self.json({"entry_id": entry_id, "device_id": device_id, "scope": scope, **rows}, headers=NO_STORE)
