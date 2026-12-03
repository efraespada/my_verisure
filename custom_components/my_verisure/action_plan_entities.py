"""Native installation link to the private action plan overview."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.action_plan_overview import ACTION_PLAN_UNAVAILABLE
from .private_installation_entities import PrivateInstallationLinkButton


class ActionPlanOverviewButton(PrivateInstallationLinkButton):
    _attr_translation_key = "open_action_plans"
    unauthenticated = "Open the action plan overview as a Home Assistant administrator"
    unavailable = ACTION_PLAN_UNAVAILABLE
    anchor = "#action-plans"
    notification = "action_plans"
    titles = ("Action plans", "Planes de actuación")
    labels = ("Open action plans in My Verisure", "Abrir los planes de actuación en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.action_plan_scope() is not None
