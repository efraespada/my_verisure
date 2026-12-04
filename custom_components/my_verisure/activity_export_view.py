"""Return a private attachment for the current Activity selection."""

import re

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView, require_private_reference


class ActivityExportView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/activity_export/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:activity_export"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        instance = require_private_reference(request, "X-My-Verisure-Activity-Instance", 32)
        receipts = request.headers.getall("X-My-Verisure-Activity-Receipt", [])
        if len(receipts) != 1 or re.fullmatch(r"[1-9][0-9]{0,15}", receipts[0]) is None:
            raise web.HTTPBadRequest(headers=NO_STORE)
        receipt = int(receipts[0])
        if receipt > 2**53 - 1:
            raise web.HTTPBadRequest(headers=NO_STORE)
        content = await self.read_result(coordinator.async_activity_export(scope, instance, receipt, allowed))
        return web.Response(body=content, content_type="text/csv", charset="utf-8", headers={
            **NO_STORE,
            "Content-Disposition": 'attachment; filename="my-verisure-activity.csv"',
            "X-Content-Type-Options": "nosniff",
        })
