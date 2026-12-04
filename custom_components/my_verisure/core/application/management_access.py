"""Entry-scoped management automation admission, independent of HA.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .management import ManagementAction, ManagementError, PRIVATE_ACTIONS, WRITE_ACTIONS


class ManagementOrigin(StrEnum):
    """Origin established by a trusted application adapter, never service data."""

    INTERACTIVE = "interactive"
    AUTOMATION = "automation"


# Future actions require a deliberate review before they can be opted into.
AUTOMATION_WRITE_ACTIONS = frozenset({
    ManagementAction.RENAME_DEVICE,
    ManagementAction.SET_SENSOR_MODES,
    ManagementAction.SET_DEVICE_CHIME,
    ManagementAction.SET_ENTRY_EXIT_DELAYS,
    ManagementAction.SET_PARTITION_DELAYS,
    ManagementAction.SET_COMFORT_THRESHOLDS,
    ManagementAction.RENAME_KEY,
    ManagementAction.SET_ROUTINE_NOTIFICATIONS,
    ManagementAction.ACTIVATE_SMART_ROUTINE,
    ManagementAction.SET_PROGRAM_ACTIVE,
    ManagementAction.EDIT_PROGRAM,
    ManagementAction.CREATE_PROGRAM,
    ManagementAction.DELETE_PROGRAM,
    ManagementAction.RENAME_REMINDER,
    ManagementAction.SET_REMINDER_ACTIVE,
    ManagementAction.SET_REMINDER_SCHEDULE,
    ManagementAction.CREATE_REMINDER,
    ManagementAction.DELETE_REMINDER,
    ManagementAction.SCHEDULE_MAINTENANCE,
    ManagementAction.CANCEL_MAINTENANCE,
})


def parse_automation_actions(value: object) -> frozenset[ManagementAction]:
    """Validate the bounded JSON selection of individually enabled writes."""
    if not isinstance(value, list) or len(value) > len(AUTOMATION_WRITE_ACTIONS):
        raise ManagementError("Select supported automation actions")
    by_value = {action.value: action for action in AUTOMATION_WRITE_ACTIONS}
    actions: set[ManagementAction] = set()
    for item in value:
        if not isinstance(item, str) or item not in by_value:
            raise ManagementError("Select supported automation actions")
        actions.add(by_value[item])
    return frozenset(actions)


@dataclass(frozen=True)
class ManagementAccess:
    """Current admission settings for exactly one installation entry."""

    enabled: bool
    automation_actions: frozenset[ManagementAction]

    @classmethod
    def from_settings(cls, enabled: object, actions: object) -> ManagementAccess:
        """Recover malformed stored permissions with no automation write grant."""
        try:
            selected = parse_automation_actions(actions)
        except ManagementError:
            selected = frozenset()
        return cls(enabled is True, selected)

    def require(self, action: ManagementAction, origin: ManagementOrigin) -> None:
        """Admit current public reads and explicitly enabled automatic writes."""
        if self.enabled is not True:
            raise ManagementError("Enable installation management in the integration options")
        if not isinstance(action, ManagementAction) or not isinstance(origin, ManagementOrigin):
            raise ManagementError("Unsupported management action or caller")
        if origin is ManagementOrigin.INTERACTIVE:
            return
        if action in PRIVATE_ACTIONS:
            raise ManagementError("This management action requires an interactive administrator")
        if action in WRITE_ACTIONS and (
            action not in AUTOMATION_WRITE_ACTIONS or action not in self.automation_actions
        ):
            raise ManagementError("This action is not enabled for automation in this installation")


class ManagementVerificationRequired(ManagementError):
    """Ordinary services cannot send or continue a private provider challenge."""

    def __init__(self, *, sms: bool, operation_accepted: bool = False) -> None:
        if type(sms) is not bool or type(operation_accepted) is not bool:
            raise ManagementError("Use a supported verification outcome")
        super().__init__(
            "Verisure accepted this operation. Owner verification is required to read its result; do not repeat it."
            if operation_accepted
            else "Verisure requires owner verification in a private form or the official app"
        )
        self.reason = "sms_verification_required" if sms else "official_app_verification_required"
        self.operation_accepted = operation_accepted


class ManagementInterventionRequired(ManagementError):
    """An automated intent needs an administrator's separate private workflow."""

    def __init__(self, action: ManagementAction, *, reason: str = "sms_verification_required",
                 operation_accepted: bool = False) -> None:
        if (
            not isinstance(action, ManagementAction)
            or reason not in ("sms_verification_required", "official_app_verification_required")
            or type(operation_accepted) is not bool
        ):
            raise ManagementError("Use a supported intervention outcome")
        message = (
            "Verisure requires SMS verification. Continue through Reconfigure."
            if reason == "sms_verification_required"
            else "Verisure requires owner verification in the official app."
        )
        if operation_accepted:
            message += " Verisure accepted this operation. Read its current state; do not repeat it."
        super().__init__(message)
        self.action = action
        self.reason = reason
        self.operation_accepted = operation_accepted

    def response(self) -> dict[str, Any]:
        """Project operation codes without authorization or resource material."""
        result: dict[str, Any] = {
            "outcome": "intervention_required",
            "reason": self.reason,
            "action": self.action.value,
        }
        if self.operation_accepted:
            result["operation_accepted"] = True
        return result
