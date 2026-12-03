"""Native installation link to the contact language control."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.contact_language import CONTACT_LANGUAGE_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class ContactLanguageButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_contact_language"
    unauthenticated = "Open the contact language as a Home Assistant administrator"
    unavailable = CONTACT_LANGUAGE_UNAVAILABLE
    anchor = "#contact-language"
    notification = "contact_language"
    titles = ("Contact language", "Idioma de contacto")
    labels = ("Open contact language in My Verisure", "Abrir el idioma de contacto en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.contact_language_scope() is not None
