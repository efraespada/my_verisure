"""Private Home Assistant attachment transport for one observed inspection."""

from aiohttp import web

from .core.application.exceptions import MyVerisureError, MyVerisureServiceBlockedError
from .core.application.management import ManagementError
from .core.application.management_access import ManagementVerificationRequired
from .private_installation_http import NO_STORE, PrivateInstallationView


class RemoteRevisionDownload(PrivateInstallationView):
    """Return the bytes to the authenticated admin using a single fixed operation."""

    url = r"/api/my_verisure/remote_revision_report/{entry_id:[A-Za-z0-9_-]{1,128}}"
    name = "api:my_verisure:remote_revision_report"
    reference_header = "X-My-Verisure-Observation"
    reference_length = 32

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        coordinator, reference, user_allowed = self.admit(request, entry_id)
        try:
            date, content = await coordinator.async_remote_revision_report(reference, user_allowed)
        except ManagementVerificationRequired:
            raise web.HTTPConflict(headers=NO_STORE) from None
        except MyVerisureServiceBlockedError:
            raise web.HTTPServiceUnavailable(headers=NO_STORE) from None
        except (ManagementError, MyVerisureError):
            raise web.HTTPNotFound(headers=NO_STORE) from None
        return web.Response(body=content, content_type="application/pdf", headers={
            **NO_STORE,
            "Content-Disposition": f'attachment; filename="my-verisure-remote-inspection-{date}.pdf"',
            "X-Content-Type-Options": "nosniff",
        })
