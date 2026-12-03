"""Native link to the private long-term connection schedule."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.long_term_schedule import LONG_TERM_SCHEDULE_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class LongTermScheduleButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_long_term_schedule"
    unauthenticated = "Open the long-term connection schedule as a Home Assistant administrator"
    unavailable = LONG_TERM_SCHEDULE_UNAVAILABLE
    anchor = "#long-term-schedule"
    notification = "long_term_schedule"
    titles = ("Long-term connection schedule", "Programación de larga duración")
    labels = ("Open the long-term schedule in My Verisure", "Abrir la programación de larga duración en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.long_term_schedule_scope() is not None
