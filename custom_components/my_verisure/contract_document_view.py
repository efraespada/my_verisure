"""Handle the exact private contract request, SMS steps and attachment."""

from dataclasses import dataclass
import re

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView, read_private_settings_body


@dataclass(frozen=True, repr=False)
class _Command:
    action: str
    reference: str | None = None
    value: str | None = None


async def _command(request: web.Request) -> _Command:
    if not request.can_read_body:
        return _Command("read")
    data = await read_private_settings_body(request)
    command, reference = data.get("action"), data.get("reference")
    if not isinstance(reference, str) or re.fullmatch(r"[a-f0-9]{32}", reference) is None:
        raise web.HTTPBadRequest(headers=NO_STORE)
    fields = {"action", "reference"}
    if command == "cancel" and set(data) == fields:
        return _Command(command, reference)
    if set(data) == fields | {"value"} and isinstance(value := data["value"], str):
        if command == "send" and re.fullmatch(r"0|[1-9][0-9]?", value):
            return _Command(command, reference, value)
        if command == "verify" and re.fullmatch(r"[0-9]{6,8}", value):
            return _Command(command, reference, value)
    raise web.HTTPBadRequest(headers=NO_STORE)


class ContractDocumentView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/contract_document/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:contract_document"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id, allow_body=True)
        actor, allowed = self.actor(request, user_allowed)
        command = await _command(request)
        result = await self.read_result(coordinator.async_contract_document(
            scope, actor, allowed, command=command.action, reference=command.reference, value=command.value,
        ))
        if isinstance(result, dict):
            return self.json({"entry_id": entry_id, "scope": scope, **result}, status_code=202, headers=NO_STORE)
        if result is None:
            return web.Response(status=204, headers=NO_STORE)
        return web.Response(body=result, content_type="application/pdf", headers={
            **NO_STORE,
            "Content-Disposition": 'attachment; filename="my-verisure-contract.pdf"',
            "X-Content-Type-Options": "nosniff",
        })
