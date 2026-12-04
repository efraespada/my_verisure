"""Open the same private VDoc workflow from the installation device."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.contract_document import CONTRACT_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class ContractDocumentButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_verisure_contract"
    unauthenticated = "Open the installation contract as a Home Assistant administrator"
    unavailable = CONTRACT_UNAVAILABLE
    anchor = "#installation-contract"
    notification = "contract_document"
    titles = ("Verisure installation contract", "Contrato de instalación de Verisure")
    labels = ("Open installation contract in My Verisure", "Abrir contrato de instalación en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.contract_access() is not None
