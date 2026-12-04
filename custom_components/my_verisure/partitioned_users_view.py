"""Deliver partitioned user information with authenticated, uncacheable HTTP."""

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView


class PartitionedUsersView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/partitioned_users/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:partitioned_users"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        users = await self.read_result(coordinator.async_partitioned_users(scope, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, "users": users}, headers=NO_STORE)
