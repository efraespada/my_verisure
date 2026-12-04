"""Link the installation device to the same private invoice interaction."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.invoices import INVOICES_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class InvoicesButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_verisure_invoices"
    unauthenticated = "Open invoices as a Home Assistant administrator"
    unavailable = INVOICES_UNAVAILABLE
    anchor = "#installation-invoices"
    notification = "invoices"
    titles = ("Verisure invoices", "Facturas de Verisure")
    labels = ("Open invoices in My Verisure", "Abrir facturas en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.invoice_scope() is not None
