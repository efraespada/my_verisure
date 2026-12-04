"""Deliver a sanitized still only for a current private Activity selection."""

import re

from aiohttp import web

from .core.application.activity_photos import ActivityPhotoSelection
from .core.application.management import ManagementError
from .private_installation_http import NO_STORE, PrivateInstallationSessionView, require_private_reference


class ActivityPhotoView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/activity_photo/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:activity_photo"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        _, allowed = self.actor(request, user_allowed)
        instance = require_private_reference(request, "X-My-Verisure-Activity-Instance", 32)
        reference = require_private_reference(request, "X-My-Verisure-Activity-Event", 64)
        receipts = request.headers.getall("X-My-Verisure-Activity-Receipt", [])
        if len(receipts) != 1 or re.fullmatch(r"[1-9][0-9]{0,15}", receipts[0]) is None:
            raise web.HTTPBadRequest(headers=NO_STORE)
        detections = request.headers.getall("X-My-Verisure-Activity-Detections", [])
        if detections and detections != ["include"]:
            raise web.HTTPBadRequest(headers=NO_STORE)
        try:
            selection = ActivityPhotoSelection.parse({"instance": instance, "reference": reference, "receipt": int(receipts[0])})
        except ManagementError:
            raise web.HTTPBadRequest(headers=NO_STORE) from None
        picture = await self.read_result(coordinator.async_activity_photo(
            scope, selection, allowed, include_detections=bool(detections),
        ))
        return self.json({"entry_id": entry_id, "scope": scope, "instance": instance, "reference": reference,
                          "receipt": selection.receipt, "picture": picture},
                         headers={**NO_STORE, "X-Content-Type-Options": "nosniff"})
