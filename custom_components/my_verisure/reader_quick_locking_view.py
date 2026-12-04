"""Serve a private snapshot of the reported reader settings."""

import time

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView


class ReaderQuickLockingView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/reader_quick_locking/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:reader_quick_locking"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        result = await self.read_result(coordinator.async_reader_quick_locking(scope, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, "reading": result, "received_at": time.time()},
                         headers=NO_STORE)
