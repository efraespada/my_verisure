"""Deliver volatile incident reads through authenticated HA HTTP."""

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView, require_private_reference


class IncidentHistoryRead(PrivateInstallationSessionView):
    url = r"/api/my_verisure/incident_history/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_history"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        result = await self.read_result(coordinator.async_read_incident_history(scope, actor, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, **result}, headers=NO_STORE)


class IncidentDetailRead(PrivateInstallationSessionView):
    url = r"/api/my_verisure/incident_detail/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_detail"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        reference = require_private_reference(request, "X-My-Verisure-Incident", 32)
        result = await self.read_result(coordinator.async_read_incident_detail(scope, actor, reference, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, "reference": reference, **result}, headers=NO_STORE)


class IncidentImagesRead(PrivateInstallationSessionView):
    url = r"/api/my_verisure/incident_images/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_images"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        incident = require_private_reference(request, "X-My-Verisure-Incident", 32)
        photo = require_private_reference(request, "X-My-Verisure-Photo", 32)
        detections = request.headers.getall("X-My-Verisure-Incident-Detections", [])
        if detections and detections != ["include"]:
            raise web.HTTPBadRequest(headers=NO_STORE)
        gallery = await self.read_result(coordinator.async_read_incident_images(
            scope, actor, incident, photo, allowed, include_detections=bool(detections),
        ))
        return self.json(
            {"entry_id": entry_id, "scope": scope, "reference": incident, "photo": photo, **gallery},
            headers={**NO_STORE, "X-Content-Type-Options": "nosniff"},
        )


class IncidentOccupancyReportDownload(PrivateInstallationSessionView):
    url = r"/api/my_verisure/incident_occupancy_report/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:incident_occupancy_report"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        incident = require_private_reference(request, "X-My-Verisure-Incident", 32)
        reference = require_private_reference(request, "X-My-Verisure-Incident-Report", 32)
        content = await self.read_result(coordinator.async_download_incident_occupancy_report(
            scope, actor, incident, reference, allowed,
        ))
        return web.Response(body=content, content_type="application/pdf", headers={
            **NO_STORE,
            "Content-Disposition": 'attachment; filename="my-verisure-occupancy-report.pdf"',
            "X-Content-Type-Options": "nosniff",
        })
