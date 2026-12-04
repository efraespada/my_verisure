"""Return private invoice selections and PDFs on explicit requests."""

from aiohttp import web

from .private_installation_http import NO_STORE, PrivateInstallationSessionView, require_private_reference


class InvoiceListView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/invoices/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:invoices"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        result = await self.read_result(coordinator.async_read_invoices(scope, actor, allowed))
        return self.json({"entry_id": entry_id, "scope": scope, **result}, headers=NO_STORE)


class InvoiceDocumentView(PrivateInstallationSessionView):
    url = r"/api/my_verisure/invoice_document/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:invoice_document"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, scope, user_allowed = self.admit(request, entry_id)
        actor, allowed = self.actor(request, user_allowed)
        reference = require_private_reference(request, "X-My-Verisure-Invoice", 32)
        content = await self.read_result(coordinator.async_read_invoice_document(scope, actor, reference, allowed))
        return web.Response(body=content, content_type="application/pdf", headers={
            **NO_STORE,
            "Content-Disposition": 'attachment; filename="my-verisure-invoice.pdf"',
            "X-Content-Type-Options": "nosniff",
        })
