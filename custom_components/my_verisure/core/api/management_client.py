"""Authenticated installation management using the existing provider admission gate."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable, Mapping
from datetime import datetime
from hashlib import sha256
import json
import math
import re
from time import monotonic
from typing import Any, cast

from ..application.device_inventory import InventoryDevice
from ..application.device_alias import (
    DEVICE_ALIAS_CONFLICT, DEVICE_ALIAS_UNCONFIRMED, observed_device_alias,
)
from ..application.invoices import INVOICES_UNAVAILABLE, Invoice, InvoiceScope, InvoiceTarget, invoice_observation
from ..application.contract_document import ContractAccess, ContractRequest, ContractVerification
from ..application.wifi_signal import WIFI_SIGNAL_UNAVAILABLE, WifiSignal, WifiSignalScope, wifi_signal
from ..application.private_pdf import private_pdf_contents
from .contract_document_client import ContractDocumentClient
from ..application.legacy_installation_users import LEGACY_USERS_UNAVAILABLE, LegacyUsersScope, LegacyUsersView, legacy_users_view
from ..application.partitioned_installation_users import (
    PARTITIONED_USERS_UNAVAILABLE, PartitionedUser, PartitionedUsersScope, partitioned_users,
)
from ..application.smart_lock_status import SMART_LOCK_STATUS_UNAVAILABLE, SmartLockStatus, SmartLockStatusScope, SmartLockTarget, smart_lock_status
from ..application.smart_lock_settings import (
    SMART_LOCK_SETTINGS_UNAVAILABLE, SmartLockAutolockChange, SmartLockChange, SmartLockSettings, SmartLockSettingsReview,
    SmartLockSettingsScope, SmartLockSettingsUnconfirmed, SmartLockSnapshot, lock_autolock, lock_calibration,
    require_unique_lock, smart_lock_settings,
)
from ..application.sensor_suspensions import (
    SENSOR_SUSPENSIONS_UNAVAILABLE, SensorSuspensions, SensorSuspensionsScope, SuspensionTarget, sensor_suspensions,
)
from ..application.reader_quick_locking import (
    QUICK_LOCKING_UNAVAILABLE, QuickLockingReview, QuickLockingSnapshot, QuickLockingUnconfirmed,
    ReaderQuickLockingScope, quick_locking_snapshot,
)
from ..application.activity_detections import IMAGE_METADATA_SERVICE, ActivityDetections, activity_detections
from ..application.activity_photos import (
    ACTIVITY_PHOTO_UNAVAILABLE, ActivityPhoto, ActivityPhotoOrigin, ActivityPhotoScope,
)
from ..application.system_information import SYSTEM_INFORMATION_UNAVAILABLE, SystemInformation, SystemInformationScope, system_information
from ..application.comfort_observation import (
    COMFORT_UNAVAILABLE, ComfortObservation, ComfortScope, comfort_observation,
)
from ..application.comfort_thresholds import (
    ComfortThresholdReview, ComfortThresholdReviewConflict, ComfortThresholdUnconfirmed,
    comfort_threshold_variables, comfort_zone, provider_comfort_thresholds,
)
from ..application.maintenance_history import MAINTENANCE_HISTORY_UNAVAILABLE, MaintenanceHistory, MaintenanceHistoryScope, maintenance_history
from ..application.activity_export import ACTIVITY_EXPORT_LIMIT, ACTIVITY_EXPORT_UNAVAILABLE, ActivityExportScope, activity_csv
from ..application.doorbell_routing import DOORBELL_UNAVAILABLE, DoorbellRouting, DoorbellScope, doorbell_routing
from ..application.svk_sound import (
    SVK_SOUND_UNAVAILABLE, SvkSoundReview, SvkSoundScope, SvkSoundSettings, SvkSoundSnapshot,
    SvkSoundUnconfirmed, svk_sound_snapshot,
)
from ..application.conectame_status import CONECTAME_STATUS_UNAVAILABLE, ConectameStatus, ConectameStatusScope, conectame_status
from ..application.legacy_program_activation import (
    LegacyProgramActivation, LegacyProgramDefinitionEdit, legacy_programs, weekly_program_intent,
)
from ..application.legacy_program_membership import (
    MAX_WEEKLY_PROGRAMS, LegacyProgramCreation, LegacyProgramDeletion, legacy_program_members,
    legacy_program_roster_state, reviewed_program_members,
)
from ..application.connected_camera_inventory import (
    CAMERA_INVENTORY_UNAVAILABLE, CameraFamily, CameraInventoryScope, camera_inventory,
)
from ..application.installation_alias import (
    INSTALLATION_ALIAS_UNAVAILABLE, InstallationAliasReview, InstallationAliasScope, InstallationAliasUnconfirmed,
    installation_alias,
)
from ..application.contact_language import (
    CONTACT_LANGUAGE_UNAVAILABLE, ContactCommunications, ContactLanguageReview,
    ContactLanguageScope, ContactLanguageUnconfirmed,
)
from ..application.action_plan_overview import (
    ACTION_PLAN_UNAVAILABLE, ActionPlanOverview, ActionPlanScope, action_plan_overview,
)
from ..application.long_term_schedule import (
    LONG_TERM_SCHEDULE_UNAVAILABLE, LongTermPeriod, LongTermScheduleScope, long_term_period,
)
from ..application.incident_history import (
    INCIDENT_HISTORY_UNAVAILABLE, IncidentDetailObservation, IncidentGallery, IncidentHistoryObservation, IncidentHistoryScope,
    IncidentImage, incident_detail_observation, incident_history_observation,
)
from ..application.incident_detections import INCIDENT_DETECTIONS_UNAVAILABLE, IncidentDetections, incident_detections
from ..application.incident_occupancy_report import OCCUPANCY_REPORT_UNAVAILABLE, OccupancyReport
from .incident_images import historical_image_size, incident_images
from ..application.contact_states import ContactReadScope, contact_states
from ..application.remote_revision import (
    REPORT_UNAVAILABLE, RemoteRevisionRead, RemoteRevisionReportRead, remote_revision, report_contents,
)
from ..application.exceptions import (
    MyVerisureAuthenticationError, MyVerisureConnectionError, MyVerisureError, MyVerisureServiceBlockedError,
)
from ..application.key_rename import KeyRenameChallenge, KeyRenameIntent, KeyRenameVerificationRequired
from ..application.key_assignment import KeyAssignmentRequest, KeyAssignmentResult, KeyAssignmentReview, KeyAssignmentSms
from ..application.key_activity import KeyActivityPage, key_activity_available
from ..application.key_tracking import KeyTrackingBaseline, KeyTrackingRequest, KeyTrackingResult, KeyTrackingSms
from ..application import key_tracking as key_tracking_policy
from ..application.maintenance import (
    AppointmentIntent, appointment_date, appointment_reference, appointment_revision,
    appointment_slot, battery_reference, maintenance_id, slot_clock,
)
from ..application.management_access import ManagementVerificationRequired
from ..application.management import (
    APPOINTMENT_ACTIONS, DEVICE_ACTIONS, KEY_RENAME_ACTIONS, LEGACY_PANELS, PARTITION_PANELS, PROGRAM_EDIT_ACTIONS, REMINDER_EDIT_ACTIONS, ManagementAction, ManagementContext,
    ManagementError, RoutineKind,
    ComfortThresholds, PartitionDelayChange, SensorModes, validate_alias, valid_partition_id,
    WifiNetwork, management_reference, validate_key_alias,
)
from ..application.otp_code_policy import is_valid_otp_code
from ..application.panel_delay_change import LegacyDelayChange, PartitionDelayEdit
from ..application.reminders import (
    MAX_REMINDER_ROWS, ReminderCreation, ReminderDeletion, ReminderSchedule, reminder_active, reminder_deletion_state,
    reminder_edit_variables, reminder_members, reminder_name, reminder_reference, reminder_roster_state, reminder_state,
)
from ..application.smart_routine_activation import SmartRoutineActivation, smart_routine_groups, smart_routines_consent
from ..application.private_history import ActivityPage, InboxPage, activity_page, inbox_counts, inbox_page
from ..application.inbox_read_state import InboxReadRequest, InboxReadScope
from ..application.private_sms import RequestSmsVerification
from ..application.protected_codewords import CodewordRequest, CodewordsScope, CodewordsSnapshot, CodewordVerification, CodewordWriteAccepted
from ..application.protected_key_activation import KeyActivationBaseline, KeyActivationRequest, KeyActivationResult, KeyActivationScope, KeyActivationSms, key_activation_available, key_activation_reference
from ..application.protected_user_pin import UserPinRequest, UserPinScope, UserPinVerification
from ..application.protected_user_pin_port import PinProviderResult
from . import management_queries as q
from .access_keys import key_activity_target, key_alias_input, key_alias_limit, key_inventory_references, key_reference, keyring_inventory
from .base_client import BaseClient
from .fields import DEFAULT_LANG
from .inbox_read_state_client import InboxReadStateClient
from .otp_authorization import OTPAuthorizationPolicy, PreparedOTPData
from .protected_codewords_client import ProtectedCodewordsClient
from .protected_key_activation_client import ProtectedKeyClient
from .protected_user_pin_client import ProtectedUserPinClient
from ..application.trusted_terminals import TerminalRequest, TerminalScope, TerminalRoster, TerminalVerification
from .trusted_terminals_client import TrustedTerminalsClient
from ..application.protected_visits import VisitRequest, VisitScope, VisitVerification
from ..application.protected_visits_port import VisitProviderResult
from .protected_visits_client import ProtectedVisitsClient
from ..application.protected_batteries import BatteryRequest, BatteryScope, BatteryVerification
from ..application.protected_batteries_port import BatteryResult
from .protected_batteries_client import ProtectedBatteriesClient
from .private_operation_response import ordinary_otp_metadata, private_result


_POLL_SECONDS = 5
_MAX_POLLS = 12
_OPERATION_SECONDS = 65
_WIFI_LEGACY_SETTLE_SECONDS = 15
_WIFI_CU_SETTLE_SECONDS = 7
_DELAY_FIELDS = {
    "entry_time_total": "entryTimeF",
    "exit_time_total": "exitTimeF",
    "entry_time_partial": "entryTimeP",
    "exit_time_partial": "exitTimeP",
}
_DELAY_VARIABLES = ("delayEnter", "delayExit", "delayEnterPartial", "delayExitPartial")
_SUPPORTED_MODES = frozenset({"TOTAL", "PARTIALDAY", "PARTIALNIGHT"})
_MAX_ROWS = 256
_BATTERY_TRACKING_STATES = (1, 2, 3)  # Sent, timed out, or received in My Verisure.
_DELIVERY_EVENTS = frozenset({
    "IN_PREPARATION", "WHAREHOUSE_DEPARTURE", "IN_DELIVERY", "DELIVERED", "INCIDENT", "DELIVERED_IN_PARCEL_SHOP",
})
_DELIVERY_INCIDENTS = ("ABSENT", "WRONG_ADDRESS", "REJECTED")
_UNCONFIRMED = "Verisure has not confirmed the operation. Check the current setting before repeating it."
_KEY_FLAGS = ("activate", "controlled")


class _KeyRenameDenied(ManagementError):
    """Keep the one recognized provider error private to the rename adapter."""

    def __init__(self, authorization: PreparedOTPData | None) -> None:
        super().__init__("Verisure denied permission to rename this key")
        self.authorization = authorization


def _key_rename_denial(payload: Mapping[str, Any], root: str) -> _KeyRenameDenied | None:
    errors = payload.get("errors")
    if not isinstance(errors, list):
        return None
    for error in errors:
        if not isinstance(error, dict) or error.get("message") != "Unauthorized" or error.get("path") != [root]:
            continue
        data = payload.get("data")
        metadata = error.get("data")
        authorization = None
        if len(errors) == 1 and data == {root: None} and isinstance(metadata, dict):
            authorization = OTPAuthorizationPolicy().prepare(metadata)
        return _KeyRenameDenied(authorization)
    return None


def _key_rename_destinations(authorization: PreparedOTPData) -> tuple[tuple[int, str], ...]:
    records = {phone.record_id for phone in authorization.phones}
    if (
        len(authorization.otp_hash) > 1024 or not 1 <= len(records) <= 16
        or len(records) != len(authorization.phones)
        or any(type(record) is not int or not 0 <= record <= 2**31 - 1 for record in records)
    ):
        return ()
    destinations = []
    for phone in authorization.phones:
        assert phone.record_id is not None
        digits = re.findall(r"[0-9]", phone.phone[-4:])
        if len(digits) < 2:
            return ()
        destinations.append((phone.record_id, "••••" + "".join(digits[-2:])))
    return tuple(destinations)


def _key_state_digest(current: Mapping[str, Any]) -> str:
    original = key_alias_input(current, current["alias"])
    flags = {name: current[name] for name in _KEY_FLAGS}
    return sha256(json.dumps([original, flags], sort_keys=True).encode()).hexdigest()


def _records(value: object) -> list[dict[str, Any]]:
    """Bound collection data and require shaped rows."""
    if (
        not isinstance(value, list) or len(value) > _MAX_ROWS
        or any(not isinstance(item, dict) for item in value)
    ):
        raise ManagementError("Verisure returned an invalid management list")
    return value


def _key_rows(snapshot: object) -> list[dict[str, Any]]:
    rows = snapshot.get("keysList") if isinstance(snapshot, Mapping) else None
    if not isinstance(rows, list) or len(rows) > _MAX_ROWS or any(not isinstance(row, dict) for row in rows):
        raise ManagementError("The private key inventory is unavailable")
    return rows


def _scalar(value: object) -> bool:
    return (
        type(value) in (bool, int) or isinstance(value, float) and math.isfinite(value)
        or isinstance(value, str) and len(value) <= 128
    )


def _fields(row: Mapping[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    """Project only known short scalar values, preserving explicit false and null."""
    return {name: row[name] for name in names if name in row and (
        row[name] is None or _scalar(row[name])
    )}


def _schedule(row: Mapping[str, Any]) -> dict[str, Any]:
    result = _fields(row, (
        "description", "startDate", "endDate", "time", "alarmType", "action", "postponeTime", "days",
    ))
    for flag in ("repeat", "active", "prenotification", "onFly", "cancel", "postpone"):
        if flag in row:
            result[flag] = row[flag] if type(row[flag]) is bool else None
    days = row.get("days")
    if isinstance(days, list) and len(days) <= 7 and all(_scalar(day) for day in days):
        result["days"] = days
    return result


def _participation(payload: Mapping[str, Any]) -> SensorModes:
    modes = payload.get("armModes")
    if (
        not isinstance(modes, list) or not 1 <= len(modes) <= len(_SUPPORTED_MODES)
        or any(not isinstance(mode, str) or mode not in _SUPPORTED_MODES for mode in modes)
        or len(set(modes)) != len(modes) or "TOTAL" not in modes
    ):
        raise ManagementError("Sensor participation has an unrecognized format")
    return SensorModes("PARTIALDAY" in modes, "PARTIALNIGHT" in modes)


def _read_participation(payload: Mapping[str, Any]) -> dict[str, bool | None]:
    """Return observed modes even when the response omits the fixed total mode."""
    modes = payload.get("armModes")
    if (
        not isinstance(modes, list) or len(modes) > 32
        or any(not isinstance(mode, str) or not 1 <= len(mode) <= 48 for mode in modes)
    ):
        raise ManagementError("Verisure returned an invalid list of sensor modes")
    unknown = set(modes) - _SUPPORTED_MODES
    absent_value = None if unknown else False
    return {
        "partial_day": True if "PARTIALDAY" in modes else absent_value,
        "partial_night": True if "PARTIALNIGHT" in modes else absent_value,
        "total": True if "TOTAL" in modes else None,
    }


class ManagementClient(BaseClient):
    """Own management wire formats and a bounded confirmation workflow."""

    _next_management_request = 0.0

    def _contract_client(
        self, context: ManagementContext, request: ContractRequest, guard: Callable[[], None],
    ) -> ContractDocumentClient:
        wire = self._private_management_wire(context, request.scope.access, guard)
        return ContractDocumentClient(wire._fetch_payload)

    async def contract_read(
        self, context: ManagementContext, request: ContractRequest, guard: Callable[[], None],
    ) -> bytes | None:
        return await self._contract_client(context, request, guard).read(request, guard)

    async def contract_send(
        self, context: ManagementContext, request: ContractRequest, proof: ContractVerification,
        choice: str, guard: Callable[[], None],
    ) -> None:
        await self._contract_client(context, request, guard).send(request, proof, choice, guard)

    async def contract_verify(
        self, context: ManagementContext, request: ContractRequest, proof: ContractVerification,
        code: str, guard: Callable[[], None],
    ) -> bytes | None:
        return await self._contract_client(context, request, guard).verify(request, proof, code, guard)

    async def invoices(
        self, context: ManagementContext, scope: InvoiceScope, guard: Callable[[], None],
    ) -> tuple[list[Invoice], int]:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return invoice_observation(await wire.read(q.INVOICE_LIST, guard=guard))
        except TimeoutError:
            raise ManagementError(INVOICES_UNAVAILABLE) from None

    async def invoice_document(
        self, context: ManagementContext, scope: InvoiceScope, target: InvoiceTarget, guard: Callable[[], None],
    ) -> bytes:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                result = await wire.read(
                    q.INVOICE_DOCUMENT, expect_result=False, guard=guard, numInvoice=target.number, contract=target.contract,
                )
                return await asyncio.to_thread(private_pdf_contents, result, INVOICES_UNAVAILABLE)
        except TimeoutError:
            raise ManagementError(INVOICES_UNAVAILABLE) from None

    async def incident_history(
        self, context: ManagementContext, scope: IncidentHistoryScope, guard: Callable[[], None],
    ) -> IncidentHistoryObservation:
        result = await self._incident_read(context, scope, guard, q.INCIDENT_HISTORY, {})
        return incident_history_observation(result)

    async def incident_detail(
        self, context: ManagementContext, scope: IncidentHistoryScope, number: int, guard: Callable[[], None],
    ) -> IncidentDetailObservation:
        result = await self._incident_read(context, scope, guard, q.INCIDENT_DETAIL, {"incidenceNumber": number})
        return incident_detail_observation(result, number, context.panel)

    async def incident_occupancy_report(
        self, context: ManagementContext, scope: IncidentHistoryScope, report: OccupancyReport,
        guard: Callable[[], None],
    ) -> bytes:
        result = await self._incident_read(context, scope, guard, q.INCIDENT_OCCUPANCY_REPORT, report.variables())
        return await asyncio.to_thread(private_pdf_contents, result, OCCUPANCY_REPORT_UNAVAILABLE)

    async def incident_images(
        self, context: ManagementContext, scope: IncidentHistoryScope, media_id: str, guard: Callable[[], None],
        *, include_detections: bool = False,
    ) -> IncidentGallery:
        if include_detections and IMAGE_METADATA_SERVICE not in context.services:
            raise ManagementError(INCIDENT_DETECTIONS_UNAVAILABLE)
        result = await self._incident_read(context, scope, guard, q.INCIDENT_THUMBNAILS, {"mediaId": media_id})
        images = await asyncio.to_thread(incident_images, result)
        gallery: IncidentGallery = {"images": images}
        if include_detections:
            gallery["detections"] = await self._incident_detections(context, scope, media_id, images, guard)
        return gallery

    async def _incident_detections(
        self, context: ManagementContext, scope: IncidentHistoryScope, media_id: str, images: list[IncidentImage],
        guard: Callable[[], None],
    ) -> IncidentDetections:
        if not images:
            return {"state": "empty", "frames": []}
        try:
            payload = await self._incident_read(context, scope, guard, q.INCIDENT_THUMBNAIL_METADATA, {"eventId": media_id})
            if not isinstance(payload, Mapping):
                raise ManagementError(INCIDENT_DETECTIONS_UNAVAILABLE)
            dimensions = await asyncio.to_thread(lambda: [historical_image_size(image) for image in images])
            return incident_detections(payload, media_id, dimensions)
        except ManagementVerificationRequired:
            return {"state": "verification", "frames": []}
        except MyVerisureServiceBlockedError:
            return {"state": "paused", "frames": []}
        except (ManagementError, MyVerisureConnectionError):
            return {"state": "unavailable", "frames": []}

    async def _incident_read(
        self, context: ManagementContext, scope: IncidentHistoryScope, guard: Callable[[], None],
        query: q.Query, values: Mapping[str, Any],
    ) -> object:
        token, session = self._get_current_credentials()
        scope.require(context, token)
        headers = self._get_session_headers(session, token)
        headers.update({"numinst": context.installation_id, "panel": context.panel, "x-capabilities": context.capabilities})
        request = _ManagementRequest(self, headers, token, context)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await request._fetch(query, values, guard=guard)
        except TimeoutError:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE) from None

    async def legacy_users(self, context: ManagementContext, scope: LegacyUsersScope, guard: Callable[[], None]) -> LegacyUsersView:
        token, session = self._get_current_credentials()
        scope.require(context, token)
        guard()
        headers = self._get_session_headers(session, token)
        headers.update({"numinst": context.installation_id, "panel": context.panel, "x-capabilities": context.capabilities})
        request = _ManagementRequest(self, headers, token, context)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                result = await request.read(q.LEGACY_INSTALLATION_USERS, guard=guard)
                return legacy_users_view(result, context.installation_id, session.get("user"))
        except TimeoutError:
            raise ManagementError(LEGACY_USERS_UNAVAILABLE) from None

    async def partitioned_users(
        self, context: ManagementContext, scope: PartitionedUsersScope, guard: Callable[[], None],
    ) -> list[PartitionedUser]:
        wire = self._private_management_wire(context, scope, guard, recheck_on_admission=True)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return partitioned_users(await wire._fetch(q.PRIVATE_INSTALLATION_USERS, {}, guard=guard))
        except TimeoutError:
            raise ManagementError(PARTITIONED_USERS_UNAVAILABLE) from None

    async def connected_camera_inventory(
        self, context: ManagementContext, scope: CameraInventoryScope, guard: Callable[[], None],
    ) -> list[CameraFamily]:
        wire = self._private_management_wire(context, scope, guard)
        user = self._get_current_credentials()[1].get("user")
        if not isinstance(user, str) or not user.strip():
            raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                payload = await wire.read(
                    q.CONNECTED_CAMERA_INVENTORY, guard=guard, user=user, lang=DEFAULT_LANG,
                    userCameraTypes=list(scope.camera_types),
                )
                return camera_inventory(payload)
        except TimeoutError:
            raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE) from None

    async def read_installation_alias(
        self, context: ManagementContext, scope: InstallationAliasScope, guard: Callable[[], None],
    ) -> str | None:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return installation_alias(await wire.read(q.INSTALLATION_ALIAS, guard=guard), context.installation_id)
        except TimeoutError:
            raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE) from None

    async def smart_lock_status(
        self, context: ManagementContext, scope: SmartLockStatusScope, guard: Callable[[], None],
    ) -> list[SmartLockStatus]:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                payload = await wire.read(q.SMART_LOCK_STATUS, guard=guard)
                return smart_lock_status(payload, scope)
        except TimeoutError:
            raise ManagementError(SMART_LOCK_STATUS_UNAVAILABLE) from None

    async def smart_lock_settings(
        self, context: ManagementContext, scope: SmartLockSettingsScope, reference: str, guard: Callable[[], None],
        *, include_calibration: bool = False,
    ) -> SmartLockSnapshot:
        target = scope.target(reference)
        wire = self._private_management_wire(context, scope, guard)
        legacy = context.panel in LEGACY_PANELS
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await self._read_smart_lock_settings(wire, scope, target, legacy, guard,
                                                            include_calibration=include_calibration)
        except TimeoutError:
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE) from None

    @staticmethod
    async def _read_smart_lock_settings(
        wire: _ManagementRequest, scope: SmartLockSettingsScope, target: SmartLockTarget,
        legacy: bool, guard: Callable[[], None], *, include_calibration: bool = False,
    ) -> SmartLockSnapshot:
        if legacy:
            initial = await wire.read(q.DANALOCK_SETTINGS, expect_result=False, guard=guard,
                                      deviceId=target.device_id, deviceType="DR")
            payload = await wire.wait_for_completion(initial, q.DANALOCK_SETTINGS_STATUS, {},
                                                     accept_immediate=False, guard=guard)
        else:
            query = q.SMART_LOCK_REVIEW_SETTINGS if include_calibration else q.SMART_LOCK_SETTINGS
            payload = await wire.read(query, guard=guard,
                                      deviceId=target.device_id, deviceType="DR", keytype="0")
        settings, missing_autolock = smart_lock_settings(payload, target, legacy=legacy)
        if missing_autolock and scope.unique_installation_lock:
            autolock = await wire.read(q.LOCK_AUTOLOCK_SETTINGS, expect_result=False, guard=guard)
            settings["autolock"] = lock_autolock(autolock)
        calibration = lock_calibration(payload) if include_calibration and not legacy and not missing_autolock else None
        return SmartLockSnapshot(settings, calibration)

    async def change_smart_lock_settings(
        self, context: ManagementContext, review: SmartLockSettingsReview, change: SmartLockChange, guard: Callable[[], None],
    ) -> tuple[SmartLockSettings, bool]:
        if context.panel not in PARTITION_PANELS:
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
        scope = review.scope
        autolock = change if isinstance(change, SmartLockAutolockChange) else None
        if autolock is not None and (not scope.unique_installation_lock or review.calibration_type is None):
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
        target = scope.target(review.reference)
        wire = self._private_management_wire(context, scope, guard)
        attempted = accepted = False
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                current = await self._read_smart_lock_settings(wire, scope, target, False, guard,
                                                               include_calibration=autolock is not None)
                values: dict[str, Any]
                if isinstance(change, SmartLockAutolockChange):
                    values = review.autolock_input_for(current, change)
                    if change.matches(current.settings):
                        return current.settings, False
                    require_unique_lock(await wire.read(q.SMART_LOCK_ROSTER, guard=guard), target)
                    query = q.SET_SMART_LOCK_AUTOLOCK
                else:
                    patch = review.input_for(current.settings, change)
                    if current.settings["hold_back_latch_time"] == change:
                        return current.settings, False
                    values = {"deviceId": target.device_id, "deviceType": "DR", "input": patch}
                    query = q.SET_SMART_LOCK_ASSISTANT
                attempted = True
                initial = await wire.read(query, expect_result=False, guard=guard, **values)
                accepted = initial.get("res") in ("OK", "WAIT")
                await wire.wait_for_completion(initial, q.SMART_LOCK_ASSISTANT_STATUS, {}, accept_immediate=True, guard=guard)
                observed = await self._read_smart_lock_settings(wire, scope, target, False, guard,
                                                                include_calibration=autolock is not None)
                if autolock is not None:
                    require_unique_lock(await wire.read(q.SMART_LOCK_ROSTER, guard=guard), target)
        except ManagementVerificationRequired as exc:
            if not accepted:
                raise
            raise ManagementVerificationRequired(sms=exc.reason == "sms_verification_required", operation_accepted=True) from None
        except MyVerisureServiceBlockedError:
            raise
        except (MyVerisureError, TimeoutError):
            if attempted:
                raise SmartLockSettingsUnconfirmed(SMART_LOCK_SETTINGS_UNAVAILABLE) from None
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE) from None
        confirmed = (review.autolock_confirmed(observed, change) if isinstance(change, SmartLockAutolockChange)
                     else review.confirmed(observed.settings, change))
        if not confirmed:
            raise SmartLockSettingsUnconfirmed(SMART_LOCK_SETTINGS_UNAVAILABLE)
        return observed.settings, True

    async def sensor_suspensions(
        self, context: ManagementContext, scope: SensorSuspensionsScope, target: SuspensionTarget | None,
        guard: Callable[[], None],
    ) -> SensorSuspensions:
        if target is not None and target not in scope.targets:
            raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                payload = await wire.read(q.SENSOR_SUSPENSIONS, device=target.zone if target else "ALL", guard=guard)
                return sensor_suspensions(payload, scope, target)
        except TimeoutError:
            raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE) from None

    async def reader_quick_locking(
        self, context: ManagementContext, scope: ReaderQuickLockingScope, guard: Callable[[], None],
    ) -> QuickLockingSnapshot:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                payload = await wire.read(q.READER_QUICK_LOCKING, filterByType="VK", guard=guard)
                return quick_locking_snapshot(payload, scope)
        except TimeoutError:
            raise ManagementError(QUICK_LOCKING_UNAVAILABLE) from None

    async def change_reader_quick_locking(
        self, context: ManagementContext, review: QuickLockingReview, enabled: bool, guard: Callable[[], None],
    ) -> tuple[QuickLockingSnapshot, bool]:
        scope = review.scope
        wire = self._private_management_wire(context, scope, guard)
        attempted = accepted = False
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                current = quick_locking_snapshot(await wire.read(q.READER_QUICK_LOCKING, filterByType="VK", guard=guard), scope)
                patch = review.update(current, enabled)
                if review.confirmed(current, enabled):
                    return current, False
                attempted = True
                initial = await wire.read(q.SET_READER_QUICK_LOCKING, expect_result=False, guard=guard, input=patch)
                accepted = initial.get("res") in ("OK", "WAIT")
                await wire.wait_for_completion(initial, q.READER_QUICK_LOCKING_STATUS, {}, accept_immediate=True, guard=guard)
                observed = quick_locking_snapshot(await wire.read(q.READER_QUICK_LOCKING, filterByType="VK", guard=guard), scope)
        except ManagementVerificationRequired as exc:
            if not accepted:
                raise
            raise ManagementVerificationRequired(sms=exc.reason == "sms_verification_required", operation_accepted=True) from None
        except MyVerisureServiceBlockedError:
            raise
        except (MyVerisureError, TimeoutError):
            if attempted:
                raise QuickLockingUnconfirmed(QUICK_LOCKING_UNAVAILABLE) from None
            raise ManagementError(QUICK_LOCKING_UNAVAILABLE) from None
        if not review.confirmed(observed, enabled):
            raise QuickLockingUnconfirmed(QUICK_LOCKING_UNAVAILABLE)
        return observed, True

    async def activity_photo(
        self, context: ManagementContext, scope: ActivityPhotoScope, origin: ActivityPhotoOrigin,
        guard: Callable[[], None], *, include_detections: bool = False,
    ) -> ActivityPhoto:
        if include_detections and IMAGE_METADATA_SERVICE not in context.services:
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
        wire = self._private_management_wire(context, scope, guard)
        picture: ActivityPhoto | None = None
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                reply = await wire.read(q.ACTIVITY_PHOTO, expect_result=False, guard=guard,
                                        device=origin.detector, idSignal=origin.signal_id)
                if not origin.matches(reply):
                    raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
                still = (await asyncio.to_thread(incident_images, [reply]))[0]
                picture = {"mime": still["mime"], "image": still["image"]}
                if include_detections:
                    picture["detections"] = await self._activity_detections(wire, origin, reply["deviceCode"], still, guard)
                return picture
        except TimeoutError:
            if picture is None:
                raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE) from None
            picture["detections"] = {"state": "unavailable", "boxes": []}
            return picture

    async def _activity_detections(
        self, wire: _ManagementRequest, origin: ActivityPhotoOrigin, device_code: object,
        still: IncidentImage, guard: Callable[[], None],
    ) -> ActivityDetections:
        try:
            reply = await wire.read(q.ACTIVITY_DETECTIONS, expect_result=False, guard=guard, idSignal=origin.signal_id)
            dimensions = await asyncio.to_thread(historical_image_size, still)
            return activity_detections(reply, origin.signal_id, device_code, dimensions)
        except ManagementVerificationRequired:
            return {"state": "verification", "boxes": []}
        except MyVerisureServiceBlockedError:
            return {"state": "paused", "boxes": []}
        except ManagementError:
            return {"state": "unavailable", "boxes": []}

    async def system_information(
        self, context: ManagementContext, scope: SystemInformationScope, guard: Callable[[], None],
    ) -> SystemInformation:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return system_information(await wire.read(q.SYSTEM_INFORMATION, guard=guard))
        except TimeoutError:
            raise ManagementError(SYSTEM_INFORMATION_UNAVAILABLE) from None

    async def comfort_observation(
        self, context: ManagementContext, scope: ComfortScope, guard: Callable[[], None],
    ) -> ComfortObservation:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return comfort_observation(await wire.read(q.PRIVATE_COMFORT, guard=guard), scope)
        except TimeoutError:
            raise ManagementError(COMFORT_UNAVAILABLE) from None

    async def comfort_threshold_settings(
        self, context: ManagementContext, scope: ComfortScope, target: str, guard: Callable[[], None],
    ) -> ComfortThresholds:
        wire = self._private_management_wire(context, scope, guard, recheck_on_admission=True)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                _, settings = await self._comfort_threshold_snapshot(wire, scope, target, guard)
                return settings
        except TimeoutError:
            raise ManagementError(COMFORT_UNAVAILABLE) from None

    @staticmethod
    async def _comfort_threshold_snapshot(
        wire: _ManagementRequest, scope: ComfortScope, target: str, guard: Callable[[], None],
        *, deadline: float | None = None,
    ) -> tuple[str, ComfortThresholds]:
        inventory = await wire.read(q.COMFORT_THRESHOLD_TARGETS, guard=guard, deadline=deadline)
        zone = scope.target(inventory.get("devices"), target)
        response = await wire.read(q.PRIVATE_COMFORT_THRESHOLDS, zone=zone, guard=guard, deadline=deadline)
        return zone, provider_comfort_thresholds(response, zone)

    async def change_comfort_thresholds(
        self, context: ManagementContext, review: ComfortThresholdReview, desired: ComfortThresholds,
        guard: Callable[[], None],
    ) -> tuple[ComfortThresholds, bool]:
        wire = self._private_management_wire(context, review.scope, guard, recheck_on_admission=True)
        attempted = accepted = False
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                zone, current = await self._comfort_threshold_snapshot(
                    wire, review.scope, review.target, guard, deadline=review.deadline,
                )
                review.require_baseline(current, monotonic())
                if current == desired:
                    return current, False
                attempted = True
                await wire.read(q.PRIVATE_SET_COMFORT_THRESHOLDS, guard=guard, deadline=review.deadline,
                                deviceConfig=comfort_threshold_variables(zone, desired))
                accepted = True
                response = await wire.read(q.PRIVATE_COMFORT_THRESHOLDS, zone=zone, guard=guard)
                observed = provider_comfort_thresholds(response, zone)
                if observed == desired:
                    return observed, True
        except ManagementVerificationRequired as exc:
            if not accepted:
                raise
            raise ManagementVerificationRequired(sms=exc.reason == "sms_verification_required", operation_accepted=True) from None
        except ComfortThresholdReviewConflict:
            raise
        except MyVerisureServiceBlockedError:
            if not accepted:
                raise
        except (MyVerisureError, TimeoutError):
            if not attempted:
                raise ManagementError(COMFORT_UNAVAILABLE) from None
        raise ComfortThresholdUnconfirmed("Read the Comfort thresholds before retrying") from None

    async def maintenance_history(
        self, context: ManagementContext, scope: MaintenanceHistoryScope, guard: Callable[[], None],
    ) -> MaintenanceHistory:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return maintenance_history(await wire.read(q.PRIVATE_MAINTENANCE_HISTORY, guard=guard))
        except TimeoutError:
            raise ManagementError(MAINTENANCE_HISTORY_UNAVAILABLE) from None

    async def activity_export(
        self, context: ManagementContext, scope: ActivityExportScope, page: ActivityPage,
        language: str, guard: Callable[[], None],
    ) -> bytes:
        wire = self._private_management_wire(context, scope, guard)
        values = {**page.variables(), "offset": 0, "numRows": ACTIVITY_EXPORT_LIMIT}
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                result = await wire.read(q.ACTIVITY_EXPORT, guard=guard, **values)
                return activity_csv(result, language)
        except TimeoutError:
            raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE) from None

    async def svk_sound_levels(
        self, context: ManagementContext, scope: SvkSoundScope, reference: str, guard: Callable[[], None],
    ) -> SvkSoundSnapshot:
        target = scope.target(reference)
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return svk_sound_snapshot(await wire.read(q.SVK_SOUND, zoneId=target.zone, guard=guard), target)
        except TimeoutError:
            raise ManagementError(SVK_SOUND_UNAVAILABLE) from None

    async def doorbell_routing(
        self, context: ManagementContext, scope: DoorbellScope, guard: Callable[[], None],
    ) -> DoorbellRouting:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return doorbell_routing(await wire.read(q.DOORBELL_ROUTING, guard=guard), scope)
        except TimeoutError:
            raise ManagementError(DOORBELL_UNAVAILABLE) from None

    async def wifi_signal(
        self, context: ManagementContext, scope: WifiSignalScope, guard: Callable[[], None],
    ) -> WifiSignal:
        wire = self._private_management_wire(context, scope, guard)
        query, status = (q.WIFI_SIGNAL_LEGACY, q.WIFI_SIGNAL_LEGACY_STATUS) if scope.legacy else (
            q.WIFI_SIGNAL_CU, q.WIFI_SIGNAL_CU_STATUS,
        )
        accepted = False
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                initial = await wire.read(query, expect_result=False, guard=guard)
                accepted = initial.get("res") in ("OK", "WAIT")
                result = await wire.wait_for_completion(initial, status, {}, accept_immediate=False, guard=guard)
                return wifi_signal(result, scope)
        except ManagementVerificationRequired as exc:
            if not accepted:
                raise
            raise ManagementVerificationRequired(sms=exc.reason == "sms_verification_required", operation_accepted=True) from None
        except TimeoutError:
            raise ManagementError(WIFI_SIGNAL_UNAVAILABLE) from None

    async def change_svk_sound(
        self, context: ManagementContext, review: SvkSoundReview, desired: SvkSoundSettings, guard: Callable[[], None],
    ) -> tuple[SvkSoundSnapshot, bool]:
        target = review.scope.target(review.target)
        wire = self._private_management_wire(context, review.scope, guard)
        attempted = accepted = False
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                current = svk_sound_snapshot(await wire.read(q.SVK_SOUND, zoneId=target.zone, guard=guard), target)
                values = review.variables(current, desired)
                if current.levels == desired:
                    return current, False
                attempted = True
                initial = await wire.read(q.SET_SVK_SOUND, expect_result=False, guard=guard, zoneId=target.zone, input=values)
                accepted = initial.get("res") in ("OK", "WAIT")
                await wire.wait_for_completion(initial, q.SVK_SOUND_STATUS, {}, accept_immediate=True, guard=guard)
                observed = svk_sound_snapshot(await wire.read(q.SVK_SOUND, zoneId=target.zone, guard=guard), target)
        except ManagementVerificationRequired as exc:
            if not accepted:
                raise
            raise ManagementVerificationRequired(sms=exc.reason == "sms_verification_required", operation_accepted=True) from None
        except MyVerisureServiceBlockedError:
            raise
        except (MyVerisureError, TimeoutError):
            if attempted:
                raise SvkSoundUnconfirmed("Read the keypad sound levels before retrying") from None
            raise ManagementError(SVK_SOUND_UNAVAILABLE) from None
        if observed.levels != desired or observed.serial != current.serial:
            raise SvkSoundUnconfirmed("Verisure did not confirm the requested keypad sound levels")
        return observed, True

    async def conectame_status(
        self, context: ManagementContext, scope: ConectameStatusScope, guard: Callable[[], None],
    ) -> ConectameStatus:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return conectame_status(await wire.read(q.CONECTAME_STATUS, expect_result=False, guard=guard))
        except TimeoutError:
            raise ManagementError(CONECTAME_STATUS_UNAVAILABLE) from None

    async def change_installation_alias(
        self, context: ManagementContext, review: InstallationAliasReview, desired: str, guard: Callable[[], None],
    ) -> tuple[str | None, bool]:
        wire = self._private_management_wire(context, review.scope, guard)
        attempted = False
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                current = installation_alias(await wire.read(q.INSTALLATION_ALIAS, guard=guard), context.installation_id)
                values = review.variables(current, desired)
                if current == desired:
                    return current, False
                attempted = True
                await wire.read(q.SET_INSTALLATION_ALIAS, guard=guard, **values)
                try:
                    observed = installation_alias(await wire.read(q.INSTALLATION_ALIAS, guard=guard), context.installation_id)
                except ManagementVerificationRequired as exc:
                    raise ManagementVerificationRequired(
                        sms=exc.reason == "sms_verification_required", operation_accepted=True,
                    ) from None
        except TimeoutError:
            if attempted:
                raise InstallationAliasUnconfirmed("Read the installation alias before retrying") from None
            raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE) from None
        if observed != desired:
            raise InstallationAliasUnconfirmed("Verisure did not confirm the requested installation alias")
        return observed, True

    async def contact_languages(
        self, context: ManagementContext, scope: ContactLanguageScope, guard: Callable[[], None],
    ) -> ContactCommunications:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return ContactCommunications.parse(await wire.read(q.CONTACT_COMMUNICATIONS, guard=guard))
        except TimeoutError:
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE) from None

    async def change_contact_language(
        self, context: ManagementContext, review: ContactLanguageReview, desired: str, guard: Callable[[], None],
    ) -> tuple[ContactCommunications, bool]:
        wire = self._private_management_wire(context, review.scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                previous = ContactCommunications.parse(await wire.read(q.CONTACT_COMMUNICATIONS, guard=guard))
                reviewed = previous.require_reviewed_language(review.baseline)
                language = reviewed.require_choice(desired)
                if reviewed.current == language:
                    return previous, False
                return await self._set_contact_language(wire, language, guard), True
        except TimeoutError:
            raise ContactLanguageUnconfirmed("Read the contact language before retrying") from None

    async def _set_contact_language(self, wire: _ManagementRequest, language: str, guard: Callable[[], None]) -> ContactCommunications:
        await wire.read(q.SET_CONTACT_LANGUAGE, language=language, guard=guard)
        try:
            observed = ContactCommunications.parse(await wire.read(q.CONTACT_COMMUNICATIONS, guard=guard))
        except ManagementVerificationRequired as exc:
            raise ManagementVerificationRequired(sms=exc.reason == "sms_verification_required", operation_accepted=True) from None
        if observed.language is None or observed.language.current != language:
            raise ContactLanguageUnconfirmed("Verisure did not confirm the requested contact language")
        return observed

    async def action_plan_overview(
        self, context: ManagementContext, scope: ActionPlanScope, guard: Callable[[], None],
    ) -> ActionPlanOverview:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                result = await wire.read(q.ACTION_PLAN_OVERVIEW, expect_result=False, guard=guard)
                return action_plan_overview(result)
        except TimeoutError:
            raise ManagementError(ACTION_PLAN_UNAVAILABLE) from None

    async def long_term_schedule(
        self, context: ManagementContext, scope: LongTermScheduleScope, guard: Callable[[], None],
    ) -> LongTermPeriod | None:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return long_term_period(await wire.read(q.LONG_TERM_SCHEDULE, guard=guard))
        except TimeoutError:
            raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE) from None

    async def remote_revision_report(self, context: ManagementContext, read: RemoteRevisionReportRead) -> bytes:
        token, session = self._get_current_credentials()
        upload_date = read.upload_date(context, token)
        headers = self._get_session_headers(session, token)
        headers.update({"numinst": context.installation_id, "panel": context.panel, "x-capabilities": context.capabilities})
        request = _ManagementRequest(self, headers, token, context)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                result = await request.read(
                    q.REMOTE_REVISION_REPORT, expect_result=False, guard=read.require_current, uploadDate=upload_date,
                )
                return await asyncio.to_thread(report_contents, result)
        except TimeoutError:
            raise ManagementError(REPORT_UNAVAILABLE) from None

    async def codeword_request(self, context: ManagementContext, request: CodewordRequest, guard: Callable[[], None]) -> CodewordsSnapshot | CodewordWriteAccepted:
        """Execute a fixed private request without implying readback confirmation."""
        return cast(CodewordsSnapshot | CodewordWriteAccepted, await self._private_codewords(context, request, guard, "request"))

    async def codeword_send_sms(self, context: ManagementContext, request: CodewordRequest, verification: CodewordVerification, choice: object, guard: Callable[[], None]) -> None:
        """Send the selected challenge once through the same admission gate."""
        await self._private_codewords(context, request, guard, "send", verification, choice)

    async def codeword_verify(self, context: ManagementContext, request: CodewordRequest, verification: CodewordVerification, code: object, guard: Callable[[], None]) -> CodewordsSnapshot | CodewordWriteAccepted:
        """Replay only the original blocked request with its private code."""
        return cast(CodewordsSnapshot | CodewordWriteAccepted, await self._private_codewords(context, request, guard, "verify", verification, code))

    async def _private_codewords(self, context: ManagementContext, request: CodewordRequest, guard: Callable[[], None], step: str, verification: CodewordVerification | None = None, value: object = None) -> CodewordsSnapshot | CodewordWriteAccepted | None:
        wire = self._private_management_wire(context, request.scope, guard)
        client = ProtectedCodewordsClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if step == "request":
                    return await client.request(request, guard)
                assert verification is not None
                if step == "send":
                    await client.send_sms(request, verification, value, guard)
                    return None
                return await client.verify(request, verification, value, guard)
        except TimeoutError:
            raise ManagementError("The private codeword result requires reconciliation") from None

    def _private_management_wire(self, context: ManagementContext, scope: CodewordsScope | UserPinScope | TerminalScope | VisitScope | BatteryScope | KeyActivationScope | InboxReadScope | PartitionedUsersScope | LongTermScheduleScope | ActionPlanScope | ContactLanguageScope | InstallationAliasScope | CameraInventoryScope | SmartLockStatusScope | SmartLockSettingsScope | SensorSuspensionsScope | ReaderQuickLockingScope | ActivityPhotoScope | ActivityExportScope | SystemInformationScope | ComfortScope | MaintenanceHistoryScope | ConectameStatusScope | SvkSoundScope | DoorbellScope | InvoiceScope | ContractAccess | WifiSignalScope,
                                 guard: Callable[[], None], *, recheck_on_admission: bool = False) -> _ManagementRequest:
        """Use one entry client and independently bind its real transport headers."""
        guard()
        token, session = self._get_current_credentials()
        if not isinstance(token, str) or not token:
            raise MyVerisureAuthenticationError("Authenticated session unavailable")
        scope.require_context(context, token)
        headers = self._get_session_headers(session, token)
        headers.update({"numinst": context.installation_id, "panel": context.panel, "x-capabilities": context.capabilities})
        return _ManagementRequest(self, headers, token, context, recheck_on_admission=recheck_on_admission)

    def inbox_read_state_client(
        self, context: ManagementContext, request: InboxReadRequest, guard: Callable[[], None],
    ) -> InboxReadStateClient:
        """Bind the private change to the live account and paced installation wire."""
        wire = self._private_management_wire(context, request.scope, guard)
        return InboxReadStateClient(wire._fetch_payload, request, guard)

    async def key_activation_review(
        self, context: ManagementContext, scope: KeyActivationScope, key_ref: object, guard: Callable[[], None],
    ) -> KeyActivationBaseline:
        """Resolve one target through the privately admitted current roster."""
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await ProtectedKeyClient(wire._fetch_payload).review(scope, key_ref, guard)
        except TimeoutError:
            raise ManagementError(_UNCONFIRMED) from None

    async def key_activity(
        self, context: ManagementContext, scope: KeyActivationScope, key_ref: str,
        page: KeyActivityPage, guard: Callable[[], None],
    ) -> dict[str, Any]:
        if not key_activity_available(context):
            raise ManagementError("The private key activity page is unavailable")
        reference = key_activation_reference(key_ref)
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                inventory = await wire._read_key_activity_root(q.KEY_ACTIVITY_DETAILS, {}, scope, guard)
                target = key_activity_target(context.installation_id, _key_rows(inventory), reference)
                target.require_cursor(scope.binding, page.offset, page.cursor)
                payload = await wire._read_key_activity_root(q.KEY_ACTIVITY, page.variables(target), scope, guard)
                return page.project(target, payload, installation=context.installation_id, binding=scope.binding)
        except TimeoutError:
            raise ManagementError("The private key activity page is unavailable") from None

    async def key_activation_apply(
        self, context: ManagementContext, request: KeyActivationRequest, guard: Callable[[], None],
    ) -> KeyActivationResult:
        return await self._key_activation(context, request, guard)

    async def key_activation_send_sms(
        self, context: ManagementContext, request: KeyActivationRequest, verification: KeyActivationSms,
        choice: object, guard: Callable[[], None],
    ) -> None:
        request.require_verification(verification)
        wire = self._key_edit_wire(context, request.scope, guard, verification)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                await ProtectedKeyClient(wire._fetch_payload).send_sms(request, verification, choice, guard)
        except TimeoutError:
            raise ManagementError("Verisure did not confirm the key activation SMS send") from None

    async def key_activation_verify(
        self, context: ManagementContext, request: KeyActivationRequest, verification: KeyActivationSms,
        code: object, guard: Callable[[], None],
    ) -> KeyActivationResult:
        request.require_verification(verification)
        return await self._key_activation(context, request, guard, verification, code)

    def _key_edit_wire(
        self, context: ManagementContext, scope: KeyActivationScope, guard: Callable[[], None],
        verification: RequestSmsVerification | None,
    ) -> _ManagementRequest:
        try:
            return self._private_management_wire(context, scope, guard)
        except BaseException:
            if verification is not None:
                verification.close()
            raise

    async def _key_activation(
        self, context: ManagementContext, request: KeyActivationRequest, guard: Callable[[], None],
        verification: KeyActivationSms | None = None, code: object = None,
    ) -> KeyActivationResult:
        wire = self._key_edit_wire(context, request.scope, guard, verification)
        client = ProtectedKeyClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if verification is not None:
                    return await client.verify(request, verification, code, guard)
                return await client.apply(request, guard)
        except TimeoutError:
            if request.known_result is not None:
                return request.known_result
            raise ManagementError(_UNCONFIRMED) from None

    async def key_assignment_review(
        self, context: ManagementContext, scope: KeyActivationScope, key_ref: object, guard: Callable[[], None],
    ) -> KeyAssignmentReview:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await ProtectedKeyClient(wire._fetch_payload).assignment_review(scope, key_ref, guard)
        except TimeoutError:
            raise ManagementError(_UNCONFIRMED) from None

    async def key_assignment_apply(
        self, context: ManagementContext, request: KeyAssignmentRequest, guard: Callable[[], None],
    ) -> KeyAssignmentResult:
        return await self._key_assignment(context, request, guard)

    async def key_assignment_send_sms(
        self, context: ManagementContext, request: KeyAssignmentRequest, verification: KeyAssignmentSms,
        choice: object, guard: Callable[[], None],
    ) -> None:
        request.require_verification(verification)
        wire = self._key_edit_wire(context, request.scope, guard, verification)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                await ProtectedKeyClient(wire._fetch_payload).assignment_send_sms(request, verification, choice, guard)
        except TimeoutError:
            raise ManagementError("Verisure did not confirm the key assignment SMS send") from None

    async def key_assignment_verify(
        self, context: ManagementContext, request: KeyAssignmentRequest, verification: KeyAssignmentSms,
        code: object, guard: Callable[[], None],
    ) -> KeyAssignmentResult:
        request.require_verification(verification)
        return await self._key_assignment(context, request, guard, verification, code)

    async def _key_assignment(
        self, context: ManagementContext, request: KeyAssignmentRequest, guard: Callable[[], None],
        verification: KeyAssignmentSms | None = None, code: object = None,
    ) -> KeyAssignmentResult:
        wire = self._key_edit_wire(context, request.scope, guard, verification)
        client = ProtectedKeyClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if verification is not None:
                    return await client.assignment_verify(request, verification, code, guard)
                return await client.assignment_apply(request, guard)
        except TimeoutError:
            if request.accepted:
                return KeyAssignmentResult(False)
            raise ManagementError(_UNCONFIRMED) from None

    async def key_tracking_review(
        self, context: ManagementContext, scope: KeyActivationScope, key_ref: object, guard: Callable[[], None],
    ) -> KeyTrackingBaseline:
        wire = self._private_management_wire(context, scope, guard)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await ProtectedKeyClient(wire._fetch_payload).tracking_review(scope, key_ref, guard)
        except TimeoutError:
            raise ManagementError(_UNCONFIRMED) from None

    async def key_tracking_apply(
        self, context: ManagementContext, request: KeyTrackingRequest, guard: Callable[[], None],
    ) -> KeyTrackingResult:
        return await self._key_tracking(context, request, guard)

    async def key_tracking_send_sms(
        self, context: ManagementContext, request: KeyTrackingRequest, proof: KeyTrackingSms,
        choice: object, guard: Callable[[], None],
    ) -> None:
        request.require_verification(proof)
        wire = self._key_edit_wire(context, request.scope, guard, proof)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                await ProtectedKeyClient(wire._fetch_payload).tracking_send_sms(request, proof, choice, guard)
        except TimeoutError:
            raise ManagementError("Verisure did not confirm the key tracking SMS send") from None

    async def key_tracking_verify(
        self, context: ManagementContext, request: KeyTrackingRequest, proof: KeyTrackingSms,
        code: object, guard: Callable[[], None],
    ) -> KeyTrackingResult:
        request.require_verification(proof)
        return await self._key_tracking(context, request, guard, proof, code)

    async def _key_tracking(
        self, context: ManagementContext, request: KeyTrackingRequest, guard: Callable[[], None],
        proof: KeyTrackingSms | None = None, code: object = None,
    ) -> KeyTrackingResult:
        wire = self._key_edit_wire(context, request.scope, guard, proof)
        client = ProtectedKeyClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if proof is not None:
                    return await client.tracking_verify(request, proof, code, guard)
                return await client.tracking_apply(request, guard)
        except TimeoutError:
            if request.known_result is not None:
                return request.known_result
            raise ManagementError(_UNCONFIRMED) from None

    async def battery_request(self, context: ManagementContext, request: BatteryRequest, guard: Callable[[], None]) -> BatteryResult:
        return cast(BatteryResult, await self._private_battery(context, request, guard, 'request'))

    async def battery_send_sms(self, context: ManagementContext, request: BatteryRequest, verification: BatteryVerification,
                               choice: object, guard: Callable[[], None]) -> None:
        await self._private_battery(context, request, guard, 'send', verification, choice)

    async def battery_verify(self, context: ManagementContext, request: BatteryRequest, verification: BatteryVerification,
                             code: object, guard: Callable[[], None]) -> BatteryResult:
        return cast(BatteryResult, await self._private_battery(context, request, guard, 'verify', verification, code))

    async def _private_battery(self, context: ManagementContext, request: BatteryRequest, guard: Callable[[], None],
                               step: str, verification: BatteryVerification | None = None, value: object = None) -> BatteryResult | None:
        wire = self._private_management_wire(context, request.scope, guard)
        client = ProtectedBatteriesClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if step == 'request':
                    return await client.request(request, guard)
                assert verification is not None
                if step == 'send':
                    await client.send_sms(request, verification, value, guard)
                    return None
                return await client.verify(request, verification, value, guard)
        except TimeoutError:
            raise ManagementError('The private battery observation is unavailable') from None

    async def terminal_request(self, context: ManagementContext, request: TerminalRequest, guard: Callable[[], None]) -> TerminalRoster:
        return cast(TerminalRoster, await self._private_terminals(context, request, guard, "request"))

    async def terminal_send_sms(self, context: ManagementContext, request: TerminalRequest, verification: TerminalVerification, choice: object, guard: Callable[[], None]) -> None:
        await self._private_terminals(context, request, guard, "send", verification, choice)

    async def terminal_verify(self, context: ManagementContext, request: TerminalRequest, verification: TerminalVerification, code: object, guard: Callable[[], None]) -> TerminalRoster:
        return cast(TerminalRoster, await self._private_terminals(context, request, guard, "verify", verification, code))

    async def _private_terminals(self, context: ManagementContext, request: TerminalRequest, guard: Callable[[], None], step: str, verification: TerminalVerification | None = None, value: object = None) -> TerminalRoster | None:
        wire = self._private_management_wire(context, request.scope, guard)
        client = TrustedTerminalsClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if step == "request":
                    return await client.request(request, guard)
                assert verification is not None
                if step == "send":
                    await client.send_sms(request, verification, value, guard)
                    return None
                return await client.verify(request, verification, value, guard)
        except TimeoutError:
            raise ManagementError("The private terminal inventory is unavailable") from None

    async def visit_request(
        self, context: ManagementContext, request: VisitRequest, guard: Callable[[], None],
    ) -> VisitProviderResult:
        return cast(VisitProviderResult, await self._private_visit(context, request, guard, "request"))

    async def visit_send_sms(
        self, context: ManagementContext, request: VisitRequest,
        verification: VisitVerification, choice: object, guard: Callable[[], None],
    ) -> None:
        await self._private_visit(context, request, guard, "send", verification, choice)

    async def visit_verify(
        self, context: ManagementContext, request: VisitRequest,
        verification: VisitVerification, code: object, guard: Callable[[], None],
    ) -> VisitProviderResult:
        return cast(VisitProviderResult, await self._private_visit(context, request, guard, "verify", verification, code))

    async def _private_visit(
        self, context: ManagementContext, request: VisitRequest, guard: Callable[[], None],
        step: str, verification: VisitVerification | None = None, value: object = None,
    ) -> VisitProviderResult | None:
        wire = self._private_management_wire(context, request.scope, guard)
        client = ProtectedVisitsClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if step == "request":
                    return await client.request(request, guard)
                assert verification is not None
                if step == "send":
                    await client.send_sms(request, verification, value, guard)
                    return None
                return await client.verify(request, verification, value, guard)
        except TimeoutError:
            raise ManagementError("The private maintenance result requires reconciliation") from None

    async def user_pin_request(self, context: ManagementContext, request: UserPinRequest,
                               guard: Callable[[], None]) -> PinProviderResult:
        """Send one private packet; acceptance is not a saved-value comparison."""
        return cast(PinProviderResult, await self._private_user_pin(context, request, guard, "request"))

    async def user_pin_send_sms(self, context: ManagementContext, request: UserPinRequest,
                               verification: UserPinVerification, choice: object,
                               guard: Callable[[], None]) -> None:
        """Send only the offered phone for the original blocked packet."""
        await self._private_user_pin(context, request, guard, "send", verification, choice)

    async def user_pin_verify(self, context: ManagementContext, request: UserPinRequest,
                             verification: UserPinVerification, code: object,
                             guard: Callable[[], None]) -> PinProviderResult:
        """Replay the original private packet once through the same paced client."""
        return cast(PinProviderResult, await self._private_user_pin(context, request, guard, "verify", verification, code))

    async def _private_user_pin(self, context: ManagementContext, request: UserPinRequest,
                               guard: Callable[[], None], step: str,
                               verification: UserPinVerification | None = None,
                               value: object = None) -> PinProviderResult | None:
        wire = self._private_management_wire(context, request.scope, guard)
        client = ProtectedUserPinClient(wire._fetch_payload)
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                if step == "request":
                    return await client.request(request, guard)
                assert verification is not None
                if step == "send":
                    await client.send_sms(request, verification, value, guard)
                    return None
                return await client.verify(request, verification, value, guard)
        except TimeoutError:
            raise ManagementError("The private user PIN result requires reconciliation") from None

    async def execute(
        self, action: ManagementAction, context: ManagementContext,
        device: InventoryDevice | None, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Run one provider operation for a validated installation."""
        if (action in DEVICE_ACTIONS) != (device is not None) or not context.supports(action, device):
            raise ManagementError("This management action is unavailable for the selected device or panel")
        token, session = self._get_current_credentials()
        headers = self._get_session_headers(session, token)
        headers.update({
            "numinst": context.installation_id,
            "panel": context.panel,
            "x-capabilities": context.capabilities,
        })
        try:
            async with asyncio.timeout(_OPERATION_SECONDS):
                return await self._execute(action, context, device, values, headers, token, session["user"])
        except (MyVerisureAuthenticationError, MyVerisureServiceBlockedError):
            raise
        except TimeoutError:
            raise ManagementError(_UNCONFIRMED) from None

    async def _execute(
        self, action: ManagementAction, context: ManagementContext,
        device: InventoryDevice | None, values: Mapping[str, Any],
        headers: dict[str, str], token: str | None, user: str,
    ) -> dict[str, Any]:
        request = _ManagementRequest(
            self, headers, token, context, recheck_on_admission=action in KEY_RENAME_ACTIONS,
        )
        if action is ManagementAction.GET_CONTACT_STATES:
            scope = values.get("contact_scope")
            if not isinstance(scope, ContactReadScope) or set(values) != {"contact_scope"}:
                raise ManagementError("Current contact status is unavailable")
            scope.require_context(context, token)
            return contact_states(await request.read(q.CONTACT_STATES), scope)
        if action is ManagementAction.GET_LAST_REMOTE_REVISION:
            intent = values.get("revision_read")
            if not isinstance(intent, RemoteRevisionRead) or set(values) != {"revision_read"}:
                raise ManagementError("Current remote inspection date is unavailable")
            return remote_revision(await request.read(
                q.LAST_REMOTE_REVISION, guard=intent.require_current, **intent.scope.variables(context, token),
            ))
        if action is ManagementAction.LIST_ACTIVITY:
            page = ActivityPage.parse(values)
            return activity_page(await request.read(q.ACTIVITY, **page.variables()), page, context.installation_id)
        if action is ManagementAction.LIST_INBOX:
            inbox = InboxPage.parse(values)
            return inbox_page(await request.read(q.INBOX, **inbox.variables()), inbox, context.installation_id)
        if action is ManagementAction.GET_INBOX_COUNTS:
            if not isinstance(values, Mapping) or values:
                raise ManagementError("Inbox counter reads do not accept changes or filters")
            return inbox_counts(await request.read(q.INBOX_COUNTS))
        if device is not None:
            return await self._device_action(request, action, device, values)
        if action in (ManagementAction.GET_ENTRY_EXIT_DELAYS, ManagementAction.SET_ENTRY_EXIT_DELAYS):
            return await self._delays(request, context, action, values, user)
        if action is ManagementAction.SET_PARTITION_DELAYS:
            edit = PartitionDelayEdit.parse(context, values)
            return await self._set_partition_delays(request, edit, user)
        if action is ManagementAction.GET_WIFI_CONFIGURATION:
            ssid = await self._wifi_ssid(request, context)
            return {"ssid": ssid.strip().rstrip("+")}
        if action is ManagementAction.SET_WIFI_CONFIGURATION:
            await self._set_wifi(request, context, values["network"])
            return {"confirmed": True}
        if action is ManagementAction.GET_COMFORT:
            return await self._comfort(request, context.installation_id)
        if action in (ManagementAction.GET_COMFORT_THRESHOLDS, ManagementAction.SET_COMFORT_THRESHOLDS):
            desired = ComfortThresholds.parse(values) if action is ManagementAction.SET_COMFORT_THRESHOLDS else None
            device_ref = values.get("device_ref")
            if not isinstance(device_ref, str) or re.fullmatch(r"[a-f0-9]{64}", device_ref) is None:
                raise ManagementError("Select a valid comfort device reference")
            return await self._comfort_thresholds(
                request, context.installation_id, device_ref, desired,
            )
        if action is ManagementAction.LIST_ROUTINES:
            return await self._routines(request, context, RoutineKind(values.get("variant", "legacy")))
        if action is ManagementAction.ACTIVATE_SMART_ROUTINE:
            return await self._activate_smart_routine(request, context.installation_id, values)
        if action in PROGRAM_EDIT_ACTIONS:
            return await self._edit_program(request, context.installation_id, weekly_program_intent(action, values))
        if action is ManagementAction.CREATE_PROGRAM:
            return await self._create_program(request, context, values)
        if action is ManagementAction.DELETE_PROGRAM:
            return await self._delete_program(request, context.installation_id, values)
        if action is ManagementAction.SET_ROUTINE_NOTIFICATIONS:
            return await self._set_routine_notifications(request, values)
        if action is ManagementAction.CREATE_REMINDER:
            return await self._create_reminder(request, context, values)
        if action is ManagementAction.DELETE_REMINDER:
            return await self._delete_reminder(request, context.installation_id, values)
        if action in REMINDER_EDIT_ACTIONS:
            return await self._edit_reminder(request, context.installation_id, action, values)
        if action is ManagementAction.LIST_KEYS:
            return await self._list_keys(request, context)
        if action is ManagementAction.LIST_KEYRING:
            activation = key_activation_available(context)
            legacy = context.panel in LEGACY_PANELS
            activity = key_activity_available(context)
            query = q.KEY_ACTIVATION_DETAILS if activation or activity or key_tracking_policy.key_tracking_followup(context) is not None else q.KEY_DETAILS
            snapshot = await request.read(query, expect_result=False)
            rows = _key_rows(snapshot)
            return {"items": [item.view() for item in keyring_inventory(
                context.installation_id, rows, activation=activation and not legacy,
                activity=activity, legacy_activation=activation and legacy,
            )]}
        if action in KEY_RENAME_ACTIONS:
            return await self._manage_key_rename(request, action, values)
        if action is ManagementAction.LIST_INSTALLATION_USERS:
            return {"items": [_installation_user(row) for row in await request.read_collection(q.INSTALLATION_USERS)]}
        if action is ManagementAction.LIST_BATTERY_REPLACEMENTS:
            return _battery_tasks(await request.read(q.BATTERIES), context.installation_id)
        if action in (ManagementAction.GET_BATTERY_DELIVERY, ManagementAction.GET_BATTERY_DELIVERY_HISTORY):
            return await self._battery_delivery(request, context.installation_id, action, values.get("case_ref"))
        if action is ManagementAction.LIST_MAINTENANCE:
            snapshot = await request.read(q.MAINTENANCE)
            return _appointment_list(snapshot, context.installation_id)
        if action in APPOINTMENT_ACTIONS:
            return await self._appointments(
                request, context.installation_id, action, AppointmentIntent.parse(action, values),
            )

        result = await request.read(q.MAINTENANCE_HISTORY)
        return {"items": [_fields(row, ("date", "callType")) for row in _records(result.get("maintenances"))]}

    async def _list_keys(self, request: _ManagementRequest, context: ManagementContext) -> dict[str, Any]:
        query = q.KEY_DETAILS if context.supports(ManagementAction.RENAME_KEY, None) else q.KEYS
        snapshot = await request.read(query, expect_result=False)
        rows = _records(snapshot.get("keysList"))
        records = (
            key_inventory_references(context.installation_id, rows)
            if query is q.KEY_DETAILS else [(row, None) for row in rows]
        )
        items = []
        for row, ref in records:
            item = _fields(row, ("alias", "keyType", "activate", "controlled"))
            if ref is not None:
                try:
                    key_alias_input(row, "")
                except ManagementError:
                    pass
                else:
                    item["key_ref"] = ref
                    item["alias_max_length"] = key_alias_limit(row)
            items.append(item)
        return {"items": items}

    async def _manage_key_rename(
        self, request: _ManagementRequest, action: ManagementAction, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        scope = request.key_rename_scope
        installation_id = scope[0]
        if action is ManagementAction.RENAME_KEY:
            reference = management_reference(values.get("key_ref"), "List keys and remotes")
            alias = validate_key_alias(values.get("alias"))
            return await self._rename_key(request, installation_id, reference, alias)

        challenge = values.get("challenge")
        if not isinstance(challenge, KeyRenameChallenge) or scope != (
            challenge.intent.installation_id, challenge.intent.panel, challenge.intent.session_digest,
        ):
            raise ManagementError("The key verification does not match the current installation or session")
        if action is ManagementAction.SEND_KEY_RENAME_SMS:
            record_id = challenge.start_send(values.get("phone"))
            await request.read(
                q.SEND_KEY_RENAME_SMS, deadline=challenge.expires_at,
                recordId=record_id, otpHash=challenge.otp_hash,
            )
            challenge.mark_sent()
            return {"sent": True}

        code = values.get("code")
        if not is_valid_otp_code(code):
            raise ManagementError("Enter a six-digit key verification code")
        challenge.start_confirmation()
        intent = challenge.intent
        return await self._rename_key(request, installation_id, intent.key_ref, intent.alias, challenge, code)

    async def _rename_key(
        self, request: _ManagementRequest, installation_id: str, reference: str, alias: str,
        challenge: KeyRenameChallenge | None = None, code: str | None = None,
    ) -> dict[str, Any]:
        deadline = challenge.expires_at if challenge is not None else None
        current = await _find_key(request, installation_id, reference, deadline=deadline)
        desired = key_alias_input(current, validate_key_alias(alias, key_alias_limit(current)))
        security = None
        if challenge is not None:
            if challenge.expired:
                raise ManagementError("The key verification has expired")
            if _key_state_digest(current) != challenge.intent.original_digest:
                raise ManagementError("The key changed during verification. Read its current settings and start again")
            security = json.dumps({"type": "OTP", "token": code, "otpHash": challenge.otp_hash})
        if current["alias"] == alias:
            return {"alias": alias, "changed": False}
        # A slot-only reference includes the observed alias to reject stale edits.
        updated_ref = key_reference(installation_id, {**current, "alias": alias}, unique_slot=True)
        assert updated_ref is not None
        status_input = {key: desired[key] for key in ("lixCu", "keyType", "serialNumber")}
        try:
            await request.complete(
                q.RENAME_KEY, q.RENAME_KEY_STATUS, accept_immediate=True, security=security,
                deadline=deadline,
                input=desired, status_values={"input": {"activate": 1, **status_input}},
            )
        except _KeyRenameDenied as denial:
            if challenge is not None or denial.authorization is None:
                raise ManagementError(str(denial)) from None
            destinations = _key_rename_destinations(denial.authorization)
            if not destinations:
                raise ManagementError(str(denial)) from None
            intent = KeyRenameIntent(*request.key_rename_scope, reference, alias, _key_state_digest(current))
            verification = KeyRenameChallenge(intent, denial.authorization.otp_hash, destinations)
            raise KeyRenameVerificationRequired(verification) from None
        observed = await _find_key(request, installation_id, updated_ref)
        if observed.get("alias") != alias or key_alias_input(observed, alias) != desired or any(
            observed[field] is not current[field] for field in _KEY_FLAGS
        ):
            raise ManagementError(_UNCONFIRMED)
        return {"alias": alias, "changed": True}

    async def _battery_delivery(
        self, request: _ManagementRequest, installation_id: str, action: ManagementAction, value: object,
    ) -> dict[str, Any]:
        reference = management_reference(value, "List battery replacements")
        cases = await request.read(q.BATTERIES)
        matches = [
            (identifier, row) for row in _records(cases.get("DIYList"))
            if (identifier := maintenance_id(row.get("idMant"))) is not None
            and battery_reference(installation_id, identifier) == reference
        ]
        if len(matches) != 1 or not _has_battery_delivery(matches[0][1]):
            raise ManagementError("Battery delivery is unavailable for the selected case")
        identifier, _ = matches[0]
        if action is ManagementAction.GET_BATTERY_DELIVERY_HISTORY:
            history = await request.read(q.BATTERY_DELIVERY_HISTORY, expect_result=False, maintenanceId=identifier)
            return {"events": [_delivery_event(item) for item in _records(history.get("tracking"))]}
        delivery = await request.read(q.BATTERY_DELIVERY, maintenanceId=identifier)
        if maintenance_id(delivery.get("maintenanceId")) != identifier:
            raise ManagementError("Verisure returned an unidentified battery delivery")
        return _fields(delivery, ("deliveryDeadlineDate", "courierCompany"))

    async def _appointments(
        self, request: _ManagementRequest, installation_id: str, action: ManagementAction,
        intent: AppointmentIntent,
    ) -> dict[str, Any]:
        current = await request.read(q.MAINTENANCE)
        match = _find_appointment(current, installation_id, intent.reference)
        if match is None or match[1].get("suspended") is True:
            raise ManagementError("The selected maintenance appointment is unavailable")
        identifier, row = match
        if (
            intent.expected_revision is not None
            and appointment_revision(installation_id, row) != intent.expected_revision
        ):
            raise ManagementError("The selected maintenance appointment changed; read it again")
        if action is ManagementAction.CANCEL_MAINTENANCE:
            if _unscheduled(row):
                return {"scheduled": False, "changed": False}
            appointment_date(row.get("date"))
            appointment_slot(row.get("slot"))
            await request.read(q.CANCEL_MAINTENANCE, maintenanceId=identifier, reason=intent.reason)
            latest = await self._appointment_readback(request)
            result = _find_appointment(latest, installation_id, intent.reference)
            if result is not None and not _unscheduled(result[1]):
                raise ManagementError(_UNCONFIRMED)
            return {"scheduled": False, "changed": True}

        assert intent.date is not None
        if action is ManagementAction.SCHEDULE_MAINTENANCE and _same_appointment(row, intent):
            return {"scheduled": True, "changed": False, "date": intent.date, "slot": intent.slot}
        availability = await request.read(q.MAINTENANCE_SLOTS, maintenanceId=identifier, dateFrom=intent.date)
        slots = _appointment_slots(availability)
        if action is ManagementAction.LIST_MAINTENANCE_SLOTS:
            return {"slots": slots}
        if not any(item["date"] == intent.date and item["slot"] == intent.slot for item in slots):
            raise ManagementError("The selected appointment slot is no longer available")
        await request.read(q.SCHEDULE_MAINTENANCE, maintenanceId=identifier, date=intent.date, slot=intent.slot)
        latest = await self._appointment_readback(request)
        result = _find_appointment(latest, installation_id, intent.reference)
        if result is None or not _same_appointment(result[1], intent):
            raise ManagementError(_UNCONFIRMED)
        return {"scheduled": True, "changed": True, "date": intent.date, "slot": intent.slot}

    async def _appointment_readback(self, request: _ManagementRequest) -> dict[str, Any]:
        try:
            return await request.read(q.MAINTENANCE)
        except ManagementVerificationRequired as error:
            raise ManagementVerificationRequired(
                sms=error.reason == "sms_verification_required", operation_accepted=True,
            ) from None

    async def _routines(
        self, request: _ManagementRequest, context: ManagementContext, kind: RoutineKind,
    ) -> dict[str, Any]:
        if not context.supports_routines(kind):
            raise ManagementError("The selected routines source is unavailable")
        if kind is RoutineKind.SMART:
            query = q.SMART_ROUTINE_GROUPS if context.supports(ManagementAction.ACTIVATE_SMART_ROUTINE, None) else q.ROUTINES
            payload = await request.read(query)
            groups = smart_routine_groups(context.installation_id, payload) if query is q.SMART_ROUTINE_GROUPS else {}
            reviews = {}
            for group_reference, group in groups.items():
                reviews.update(dict.fromkeys(group.positions, group.review(group_reference)))
            items = []
            for position, row in enumerate(_records(payload.get("scheduledTasks"))):
                item = _fields(row, ("smartRoutineType", "schedulerType", "active"))
                for key in ("schedulerInfo", "reminderInfo"):
                    if isinstance(info := row.get(key), dict):
                        item[key] = _schedule(info)
                if position in reviews:
                    item["activation"] = reviews[position]
                items.append(item)
            consent = smart_routines_consent(payload) if query is q.SMART_ROUTINE_GROUPS else None
            return {"items": items, **({"legal": consent} if consent is not None else {})}
        query = {
            RoutineKind.LEGACY: q.LEGACY_ROUTINES,
            RoutineKind.REMINDERS: q.REMINDERS,
            RoutineKind.DOOR_LOCK: q.DOOR_LOCK_SCHEDULES,
        }[kind]
        if kind is RoutineKind.REMINDERS and context.supports(ManagementAction.RENAME_REMINDER, None):
            query = q.REMINDER_DETAILS
        if kind is RoutineKind.LEGACY and context.supports(ManagementAction.SET_PROGRAM_ACTIVE, None):
            query = q.LEGACY_PROGRAMS
        payload = await request.read(query, expect_result=False)
        items = []
        rows = _records(payload.get("scheduleList"))
        members = reminder_members(context.installation_id, payload) if query is q.REMINDER_DETAILS else None
        program_reviews = {
            position: program.review(reference)
            for reference, (position, program) in legacy_programs(context.installation_id, payload).items()
        } if query is q.LEGACY_PROGRAMS else {}
        identities = Counter(row["idSch"] for row in rows if isinstance(row.get("idSch"), str))
        for position, row in enumerate(rows):
            item = _schedule(row)
            if position in program_reviews:
                item.update(program_reviews[position])
            if query is q.REMINDER_DETAILS and payload.get("legal") is True:
                reference = reminder_reference(context.installation_id, row.get("idSch"))
                if reference is not None and identities[row["idSch"]] == 1:
                    try:
                        state = reminder_state(context.installation_id, row)
                    except ManagementError:
                        pass
                    else:
                        item["reminder_ref"] = reference
                        item["reminder_state"] = state
                    if members is not None:
                        try:
                            deletion_state = reminder_deletion_state(context.installation_id, row)
                        except ManagementError:
                            pass
                        else:
                            item["deletion"] = {"reminder_ref": reference, "expected": deletion_state}
            items.append(item)
        result: dict[str, Any] = {"items": items}
        if kind in (RoutineKind.LEGACY, RoutineKind.REMINDERS):
            result["legal"] = payload.get("legal") if type(payload.get("legal")) is bool else None
        if members is not None and len(members) < MAX_REMINDER_ROWS:
            result["creation"] = {"expected": reminder_roster_state(context.installation_id, members),
                                  "conditions": list(context.reminder_conditions())}
        if query is q.LEGACY_PROGRAMS:
            program_members = legacy_program_members(context.installation_id, payload)
            if program_members is not None:
                actions = context.program_actions() if len(program_members) < MAX_WEEKLY_PROGRAMS else ()
                result["program_roster"] = {
                    "state": legacy_program_roster_state(context.installation_id, program_members), "actions": list(actions),
                }
        if kind is RoutineKind.LEGACY and type(payload.get("notifOnlyKo")) is bool:
            result["notify_only_failures"] = payload["notifOnlyKo"]
        return result

    async def _activate_smart_routine(
        self, request: _ManagementRequest, installation_id: str, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        intent = SmartRoutineActivation.from_values(values)
        previous = intent.target(smart_routine_groups(installation_id, await request.read(q.SMART_ROUTINE_GROUPS)))
        if previous.active:
            return intent.confirm(previous, previous)
        await request.read(q.ACTIVATE_SMART_ROUTINE, smartRoutineId=previous.identifier)
        try:
            payload = await request.read(q.SMART_ROUTINE_GROUPS)
        except ManagementVerificationRequired as error:
            raise ManagementVerificationRequired(
                sms=error.reason == "sms_verification_required", operation_accepted=True,
            ) from None
        return intent.confirm(previous, smart_routine_groups(installation_id, payload).get(intent.reference))

    async def _edit_program(
        self, request: _ManagementRequest, installation_id: str, intent: LegacyProgramActivation | LegacyProgramDefinitionEdit,
    ) -> dict[str, Any]:
        payload = await request.read(q.LEGACY_PROGRAMS, expect_result=False)
        previous = intent.target(legacy_programs(installation_id, payload))
        desired = intent.desired(previous)
        if previous == desired:
            return intent.confirm(previous, previous)
        initial = await request.read(q.UPDATE_LEGACY_PROGRAM, expect_result=False, **desired.variables(desired.active))
        payload = await self._confirm_program_write(request, initial)
        target = legacy_programs(installation_id, payload).get(intent.reference)
        return intent.confirm(previous, target[1] if target is not None else None)

    async def _create_program(
        self, request: _ManagementRequest, context: ManagementContext, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        intent = LegacyProgramCreation.from_values(values, context.program_actions())
        installation_id = context.installation_id
        previous = reviewed_program_members(installation_id, await request.read(q.LEGACY_PROGRAMS, expect_result=False), intent.expected)
        if len(previous) >= MAX_WEEKLY_PROGRAMS:
            raise ManagementError("The weekly program list is full")
        initial = await request.read(q.CREATE_LEGACY_PROGRAM, expect_result=False, **intent.variables())
        payload = await self._confirm_program_write(request, initial)
        current = legacy_program_members(installation_id, payload)
        if current is None:
            raise ManagementError("The weekly program result could not be confirmed")
        return intent.confirm(previous, current)

    async def _delete_program(
        self, request: _ManagementRequest, installation_id: str, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        intent = LegacyProgramDeletion.from_values(values)
        previous = reviewed_program_members(installation_id, await request.read(q.LEGACY_PROGRAMS, expect_result=False), intent.roster)
        target = intent.target(previous)
        await request.read(q.DELETE_LEGACY_PROGRAM, idSch=target.identifier, actionSch=target.action)
        payload = await self._confirm_program_write(request)
        current = legacy_program_members(installation_id, payload)
        if current is None:
            raise ManagementError("The weekly program result could not be confirmed")
        return intent.confirm(previous, current, target)

    @staticmethod
    async def _confirm_program_write(request: _ManagementRequest, initial: Mapping[str, Any] | None = None) -> dict[str, Any]:
        try:
            if initial is not None:
                await request.wait_for_completion(initial, q.LEGACY_PROGRAM_STATUS, {}, accept_immediate=True)
            return await request.read(q.LEGACY_PROGRAMS, expect_result=False)
        except ManagementVerificationRequired as error:
            raise ManagementVerificationRequired(
                sms=error.reason == "sms_verification_required", operation_accepted=True,
            ) from None
    async def _edit_reminder(
        self, request: _ManagementRequest, installation_id: str, action: ManagementAction, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        reference = management_reference(values.get("reminder_ref"), "List routines (Conéctame)")
        schedule = None
        changed_fields: dict[str, Any]
        updates: dict[str, Any]
        if action is ManagementAction.SET_REMINDER_SCHEDULE:
            schedule = ReminderSchedule.from_values(values)
            changed_fields = schedule.values()
            updates = {}
        elif action is ManagementAction.SET_REMINDER_ACTIVE:
            changed_fields = updates = {"active": reminder_active(values.get("active"))}
        else:
            name = reminder_name(values.get("name"))
            changed_fields, updates = {"name": name}, {"descSch": name}
        expected = values.get("expected")
        if (action is not ManagementAction.RENAME_REMINDER or "expected" in values) and (
            not isinstance(expected, str) or re.fullmatch(r"[a-f0-9]{64}", expected) is None
        ):
            raise ManagementError("Read the current Conéctame reminder before editing")
        current = await _find_reminder(request, installation_id, reference)
        current_state = reminder_state(installation_id, current)
        if expected is not None and expected != current_state:
            raise ManagementError("The Conéctame reminder changed; read it again before editing")
        previous = reminder_edit_variables(current, reminder_name(current.get("description")))
        desired = schedule.update(previous) if schedule is not None else {**previous, **updates}

        def matches(observed: Mapping[str, Any]) -> bool:
            return schedule.matches(observed, desired) if schedule is not None else observed == desired

        if matches(previous):
            return {**changed_fields, "changed": False, "reminder_state": current_state}
        await request.read(q.UPDATE_REMINDER, **desired)
        try:
            observed = await _find_reminder(request, installation_id, reference)
        except ManagementVerificationRequired as error:
            raise ManagementVerificationRequired(
                sms=error.reason == "sms_verification_required", operation_accepted=True,
            ) from None
        if not matches(reminder_edit_variables(observed, reminder_name(observed.get("description")))):
            raise ManagementError(_UNCONFIRMED)
        return {**changed_fields, "changed": True, "reminder_state": reminder_state(installation_id, observed)}

    async def _create_reminder(
        self, request: _ManagementRequest, context: ManagementContext, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        intent = ReminderCreation.from_values(values, context.reminder_conditions())
        installation_id = context.installation_id
        previous = reminder_members(installation_id, await request.read(q.REMINDER_DETAILS, expect_result=False))
        if previous is None or len(previous) >= MAX_REMINDER_ROWS or reminder_roster_state(installation_id, previous) != intent.expected:
            raise ManagementError("The Conéctame reminder list changed; read it again before creating a reminder")
        await request.read(q.CREATE_REMINDER, **intent.variables())
        current = await _confirm_reminder_members(request, installation_id)
        return intent.confirm(installation_id, previous, current)

    async def _delete_reminder(
        self, request: _ManagementRequest, installation_id: str, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        intent = ReminderDeletion.from_values(values)
        previous = reminder_members(installation_id, await request.read(q.REMINDER_DETAILS, expect_result=False))
        if previous is None:
            raise ManagementError("The Conéctame reminder list is unavailable for deletion")
        target = intent.target(installation_id, previous)
        await request.read(q.DELETE_REMINDER, idSch=target["idSch"])
        current = await _confirm_reminder_members(request, installation_id)
        return intent.confirm(previous, current, target)

    async def _set_routine_notifications(self, request: _ManagementRequest, values: Mapping[str, Any]) -> dict[str, Any]:
        only_failures = values.get("only_failures")
        if type(only_failures) is not bool:
            raise ManagementError("Choose whether to notify only about routine failures")
        if "expected" in values and type(values["expected"]) is not bool:
            raise ManagementError("Read the current routine notification preference before changing it")
        current = await request.read(q.ROUTINE_NOTIFICATIONS, expect_result=False)
        if type(current.get("notifOnlyKo")) is not bool:
            raise ManagementError("The routine notification preference is unavailable")
        if "expected" in values and current["notifOnlyKo"] is not values["expected"]:
            raise ManagementError("The routine notification preference changed; read it again before editing")
        if current["notifOnlyKo"] is only_failures:
            return {"notify_only_failures": only_failures, "changed": False}
        await request.read(q.SET_ROUTINE_NOTIFICATIONS, notify=only_failures)
        observed = await request.read(q.ROUTINE_NOTIFICATIONS, expect_result=False)
        if observed.get("notifOnlyKo") is not only_failures:
            raise ManagementError(_UNCONFIRMED)
        return {"notify_only_failures": only_failures, "changed": True}

    async def _wifi_ssid(self, request: _ManagementRequest, context: ManagementContext) -> str:
        if context.panel in LEGACY_PANELS:
            result = await request.complete(q.LEGACY_WIFI_CONFIG, q.LEGACY_WIFI_CONFIG_STATUS)
        else:
            result = await request.read(q.WIFI_CONFIG)
        wifi = result.get("wifi")
        ssid = wifi.get("ssid") if isinstance(wifi, dict) else None
        if not isinstance(ssid, str) or len(ssid) > 128:
            raise ManagementError("Verisure did not report the configured Wi-Fi network")
        return ssid

    async def _set_wifi(
        self, request: _ManagementRequest, context: ManagementContext, network: WifiNetwork,
    ) -> None:
        if context.panel in LEGACY_PANELS:
            settings = {"ssid": network.ssid, "encryption": "WPA2"}
            await request.complete(q.SET_WIFI_LEGACY, q.SET_WIFI_LEGACY_STATUS, input=settings)
            await request.complete(
                q.SET_WIFI_LEGACY, q.SET_WIFI_LEGACY_STATUS,
                input={**settings, "password": network.passphrase},
            )
            await asyncio.sleep(_WIFI_LEGACY_SETTLE_SECONDS)
        else:
            await request.complete(
                q.SET_WIFI_CU, q.SET_WIFI_CU_STATUS,
                input={"ssid": network.ssid, "password": network.passphrase},
            )
            await asyncio.sleep(_WIFI_CU_SETTLE_SECONDS)
        reported = await self._wifi_ssid(request, context)
        if reported != network.ssid and (
            network.ssid.endswith("+") or reported.strip().rstrip("+") != network.ssid
        ):
            raise ManagementError(_UNCONFIRMED)

    async def _comfort(self, request: _ManagementRequest, installation_id: str) -> dict[str, Any]:
        payload = await request.read(q.COMFORT)
        devices = payload.get("devices")
        forecast = payload.get("forecast")
        if devices is None and not isinstance(forecast, dict):
            raise ManagementError("Verisure returned no comfort data")
        readings = None
        if devices is not None:
            readings = []
            for device in _records(devices):
                result = _fields(device, ("alias",))
                if (zone := comfort_zone(device)) is not None:
                    result["device_ref"] = _comfort_device_ref(installation_id, zone)
                status = device.get("status")
                if isinstance(status, dict):
                    result.update({
                        key: value for key, value in _fields(
                            status, ("temperature", "humidity", "airQualityCode"),
                        ).items() if value != -9999
                    })
                readings.append(result)
        weather = None
        if isinstance(forecast, dict):
            weather = _fields(forecast, ("currentHum", "currentTemp", "forecastCode"))
            if (days := forecast.get("forecastedDays")) is not None:
                weather["days"] = [
                    _fields(day, ("date", "forecastCode", "maxTemp", "minTemp"))
                    for day in _records(days)
                ]
        return {"devices": readings, "forecast": weather}

    async def _comfort_thresholds(
        self, request: _ManagementRequest, installation_id: str, device_ref: str,
        desired: ComfortThresholds | None,
    ) -> dict[str, int]:
        inventory = await request.read(q.COMFORT)
        matches = [
            zone for row in _records(inventory.get("devices"))
            if (zone := comfort_zone(row)) is not None
            and _comfort_device_ref(installation_id, zone) == device_ref
        ]
        if len(matches) != 1:
            raise ManagementError("The selected comfort device is unavailable")
        zone = matches[0]
        current = provider_comfort_thresholds(await request.read(q.COMFORT_THRESHOLDS, zone=zone), zone)
        if desired is None or desired == current:
            return current.response()
        await request.read(
            q.SET_COMFORT_THRESHOLDS,
            deviceConfig=comfort_threshold_variables(zone, desired),
        )
        observed = provider_comfort_thresholds(await request.read(q.COMFORT_THRESHOLDS, zone=zone), zone)
        if observed != desired:
            raise ManagementError(_UNCONFIRMED)
        return observed.response()

    async def _device_action(
        self, request: _ManagementRequest, action: ManagementAction,
        device: InventoryDevice, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        if action is ManagementAction.RENAME_DEVICE:
            return await self._rename_device(request, device, validate_alias(values["alias"]))
        if action is ManagementAction.SET_DEVICE_CHIME:
            await request.complete(
                q.SET_CHIME, q.SET_CHIME_STATUS, device=device.code,
                action="ACTIVATE" if values["enabled"] else "DEACTIVATE",
            )
            return {"enabled": values["enabled"]}
        observed_program = await request.complete(q.SENSOR_MODES, q.SENSOR_MODES_STATUS, code=device.code)
        if action is ManagementAction.GET_SENSOR_MODES:
            return _read_participation(observed_program)
        current = _participation(observed_program)
        desired = SensorModes(
            values.get("partial_day", current.partial_day),
            values.get("partial_night", current.partial_night),
        )
        if desired != current:
            modes = ["ARM_TOTAL"]
            if desired.partial_day:
                modes.append("ARM_DAY")
            if desired.partial_night:
                modes.append("ARM_NIGHT")
            observed = _participation(await request.complete(
                q.SET_SENSOR_MODES, q.SET_SENSOR_MODES_STATUS, code=device.code, armModes=modes,
            ))
            if observed != desired:
                raise ManagementError(_UNCONFIRMED)
        return desired.response()

    async def _rename_device(self, request: _ManagementRequest, device: InventoryDevice, desired: str) -> dict[str, Any]:
        current = observed_device_alias(await request.read(q.DEVICE_ALIAS_INVENTORY), device)
        if current == desired:
            return {"alias": current}
        if device.alias is not None and current.strip() != device.alias:
            raise ManagementError(DEVICE_ALIAS_CONFLICT)
        initial = await request.read(q.RENAME, expect_result=False, device=device.code, type=device.family, alias=desired)
        try:
            await request.wait_for_completion(initial, q.RENAME_STATUS, {}, accept_immediate=False)
            observed = observed_device_alias(await request.read(q.DEVICE_ALIAS_INVENTORY), device)
        except ManagementVerificationRequired as exc:
            raise ManagementVerificationRequired(
                sms=exc.reason == "sms_verification_required", operation_accepted=True,
            ) from None
        except ManagementError:
            raise ManagementError(DEVICE_ALIAS_UNCONFIRMED) from None
        if observed != desired:
            raise ManagementError(DEVICE_ALIAS_UNCONFIRMED)
        return {"alias": observed}

    async def _delays(
        self, request: _ManagementRequest, context: ManagementContext,
        action: ManagementAction, values: Mapping[str, Any], user: str,
    ) -> dict[str, Any]:
        if action is ManagementAction.SET_ENTRY_EXIT_DELAYS:
            change = LegacyDelayChange.parse(context, values)
            current = await self._legacy_delays(request, user)
            desired = change.resolve(current)
            if desired != current:
                variables: dict[str, Any] = dict(zip(_DELAY_VARIABLES, (desired[field] for field in _DELAY_FIELDS), strict=True))
                await request.complete(q.SET_LEGACY_DELAYS, q.SET_LEGACY_DELAYS_STATUS, **variables)
                observed = await self._legacy_delays(request, user)
                if observed != desired:
                    raise ManagementError(_UNCONFIRMED)
            return desired
        if context.panel not in LEGACY_PANELS:
            result = await request.read(q.PARTITION_DELAYS, user=user)
            contents = []
            for partition in _records(result.get("alarmPartitions")):
                projection = _fields(partition, ("id", "name"))
                projection["modes"] = [
                    _fields(mode, ("id", "label", "entryTime", "exitTime"))
                    for mode in _records(partition.get("armModes"))
                ]
                contents.append(projection)
            response: dict[str, Any] = {"partitions": contents}
            if context.supports(ManagementAction.SET_PARTITION_DELAYS, None):
                response["write_options"] = context.delay_options()
            return response
        return {
            **await self._legacy_delays(request, user),
            "write_options": context.delay_options() if "511" in context.services else None,
        }

    async def _legacy_delays(self, request: _ManagementRequest, user: str) -> dict[str, Any]:
        """Read the four actual settings independently from a mutation status."""
        result = await request.complete(q.LEGACY_DELAYS, q.LEGACY_DELAYS_STATUS, user=user)
        modes = result.get("alarmModes")
        if not isinstance(modes, dict) or any(
            key not in modes or modes[key] is not None and type(modes[key]) is not int
            for key in _DELAY_FIELDS.values()
        ):
            raise ManagementError("Verisure returned invalid panel times")
        return {name: modes[key] for name, key in _DELAY_FIELDS.items()}

    async def _set_partition_delays(
        self, request: _ManagementRequest, edit: PartitionDelayEdit, user: str,
    ) -> dict[str, Any]:
        change = edit.change
        current = await request.read(q.PARTITION_DELAYS, user=user)
        partitions, mode = _partition_settings(current, change)
        resolved = edit.resolve(mode)
        times = {"entryTime": resolved["entry_time"], "exitTime": resolved["exit_time"]}
        if any(mode[field] != value for field, value in times.items()):
            mode.update(times)
            await request.complete(
                q.SET_PARTITION_DELAYS, q.SET_PARTITION_DELAYS_STATUS,
                input={"alarmPartitions": partitions},
            )
            latest = await request.read(q.PARTITION_DELAYS, user=user)
            _, confirmed = _partition_settings(latest, change)
            if any(confirmed[field] != value for field, value in times.items()):
                raise ManagementError(_UNCONFIRMED)
        return {
            "partition_id": change.partition_id, "mode_id": change.mode_id,
            "entry_time": times["entryTime"], "exit_time": times["exitTime"],
        }


def _partition_settings(
    response: Mapping[str, Any], change: PartitionDelayChange,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Copy the documented settings and require a unique, complete write target."""
    partitions: list[dict[str, Any]] = []
    selected = None
    partition_ids: set[str] = set()
    for row in _records(response.get("alarmPartitions")):
        partition_id = row.get("id")
        if not isinstance(partition_id, str) or not valid_partition_id(partition_id) or partition_id in partition_ids:
            raise ManagementError("Verisure returned ambiguous alarm partitions")
        partition_ids.add(partition_id)
        modes: list[dict[str, Any]] = []
        mode_ids: set[str] = set()
        for entry in _records(row.get("armModes")):
            mode_id = entry.get("id")
            fields = ("entryTime", "exitTime")
            if (
                not isinstance(mode_id, str) or not valid_partition_id(mode_id) or mode_id in mode_ids
                or any(key not in entry or entry[key] is not None and type(entry[key]) is not int for key in fields)
            ):
                raise ManagementError("Verisure returned invalid partition settings")
            mode_ids.add(mode_id)
            mode = _fields(entry, ("id", "label", *fields))
            modes.append(mode)
            if (partition_id, mode_id) == (change.partition_id, change.mode_id):
                selected = mode
        partitions.append({**_fields(row, ("id", "name")), "armModes": modes})
    if selected is None:
        raise ManagementError("The partition mode is unavailable")
    return partitions, selected


async def _find_key(request: _ManagementRequest, installation_id: str, reference: str, *, deadline: float | None = None) -> dict[str, Any]:
    snapshot = await request.read(q.KEY_DETAILS, expect_result=False, deadline=deadline)
    matches = [
        row for row, candidate in key_inventory_references(installation_id, _records(snapshot.get("keysList")))
        if candidate == reference
    ]
    if len(matches) != 1:
        raise ManagementError("The selected key or remote is unavailable")
    return matches[0]


async def _find_reminder(
    request: _ManagementRequest, installation_id: str, reference: str,
) -> dict[str, Any]:
    snapshot = await request.read(q.REMINDER_DETAILS, expect_result=False)
    if snapshot.get("legal") is not True:
        raise ManagementError("Conéctame reminder editing is unavailable")
    matches = [
        row for row in _records(snapshot.get("scheduleList"))
        if reminder_reference(installation_id, row.get("idSch")) == reference
    ]
    if len(matches) != 1:
        raise ManagementError("The selected Conéctame reminder is unavailable")
    return matches[0]


async def _confirm_reminder_members(
    request: _ManagementRequest, installation_id: str,
) -> Mapping[str, Mapping[str, Any]]:
    try:
        members = reminder_members(installation_id, await request.read(q.REMINDER_DETAILS, expect_result=False))
    except ManagementVerificationRequired as error:
        raise ManagementVerificationRequired(
            sms=error.reason == "sms_verification_required", operation_accepted=True,
        ) from None
    if members is None:
        raise ManagementError(_UNCONFIRMED)
    return members


def _has_battery_delivery(row: Mapping[str, Any]) -> bool:
    state = row.get("state")
    return type(state) is int and state in _BATTERY_TRACKING_STATES


def _delivery_event(row: Mapping[str, Any]) -> dict[str, Any]:
    """Keep only the published delivery statuses, incident codes and event time."""
    status = row.get("status")
    incident = row.get("incident")
    value = row.get("date")
    result: dict[str, Any] = {
        "status": status if isinstance(status, str) and status in _DELIVERY_EVENTS else None,
    }
    if status == "INCIDENT":
        result["incident"] = incident if incident in _DELIVERY_INCIDENTS else None
    if isinstance(value, str) and 10 <= len(value) <= 35:
        try:
            result["date"] = datetime.fromisoformat(value).isoformat()
        except ValueError:
            result["date"] = None
    return result


def _installation_user(row: Mapping[str, Any]) -> dict[str, Any]:
    """Project the official roster without login, contact or credential data."""
    user = _fields(row, ("alias", "role"))
    for source, target in (("appAccess", "app_access"), ("hasPin", "has_pin")):
        if type(row.get(source)) is bool:
            user[target] = row[source]
    if (permissions := row.get("armModesPermissions")) is not None:
        user["partitions"] = [
            {"id": partition.get("id"), "modes": [
                _mode_permissions(mode) for mode in _records(partition.get("armModes"))
            ]}
            for partition in _records(permissions)
            if isinstance(partition.get("id"), str) and valid_partition_id(partition["id"])
        ]
    return user


def _mode_permissions(mode: Mapping[str, Any]) -> dict[str, Any]:
    mode_id = mode.get("id")
    if not isinstance(mode_id, str) or not valid_partition_id(mode_id):
        raise ManagementError("Verisure returned an unidentified permission mode")
    result: dict[str, Any] = {"id": mode_id}
    permissions = mode.get("userPermissions")
    if isinstance(permissions, Mapping):
        for field in ("leaveState", "enterState"):
            result[field] = permissions[field] if type(permissions.get(field)) is bool else None
    return result


def _battery_tasks(payload: Mapping[str, Any], installation_id: str) -> dict[str, Any]:
    """Project the available instructions without entering the guided procedure."""
    items = []
    for row in _records(payload.get("DIYList")):
        item = _fields(row, ("alias", "name", "state", "remainingDays", "mediaType"))
        if _has_battery_delivery(row) and (identifier := maintenance_id(row.get("idMant"))) is not None:
            item["case_ref"] = battery_reference(installation_id, identifier)
        raw_steps = row.get("steps")
        if isinstance(raw_steps, list):
            item["steps"] = [
                {
                    **_fields(step, ("pos",)),
                    **{
                        field: text for field in ("advice", "text")
                        if isinstance(text := step.get(field), str) and len(text) <= 2048
                    },
                }
                for step in _records(raw_steps)
            ]
        items.append(item)
    result: dict[str, Any] = {"items": items}
    if isinstance(non_digital := payload.get("noDigitalDIYList"), list):
        result["non_digital_count"] = len(_records(non_digital))
    return result


def _appointment_list(payload: Mapping[str, Any], installation_id: str) -> dict[str, Any]:
    rows = _records(payload.get("maintenances"))
    counts = Counter(maintenance_id(row.get("id")) for row in rows)
    items = []
    for row in rows:
        item = _fields(row, ("date", "slot", "duration", "type", "suspended"))
        if (identifier := maintenance_id(row.get("id"))) is not None:
            item["appointment_ref"] = appointment_reference(installation_id, identifier)
            if (
                counts[identifier] == 1
                and (revision := appointment_revision(installation_id, row)) is not None
            ):
                item["revision"] = revision
        items.append(item)
    return {"items": items}


def _find_appointment(
    payload: Mapping[str, Any], installation_id: str, reference: str,
) -> tuple[str, dict[str, Any]] | None:
    matches = []
    for row in _records(payload.get("maintenances")):
        identifier = maintenance_id(row.get("id"))
        if identifier is None:
            raise ManagementError("Verisure returned an unidentified maintenance appointment")
        if appointment_reference(installation_id, identifier) == reference:
            matches.append((identifier, row))
    if len(matches) > 1:
        raise ManagementError("Verisure returned an ambiguous maintenance appointment")
    return matches[0] if matches else None


def _appointment_slots(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    availability = payload.get("maintenance")
    if not isinstance(availability, dict):
        raise ManagementError("Verisure returned no appointment availability")
    result = []
    for key in ("highPrio", "lowPrio"):
        rows = availability.get(key)
        if rows is None:
            continue
        for item in _records(rows):
            result.append({
                "date": appointment_date(item.get("date")),
                "slot": appointment_slot(item.get("slot")),
                "priority": "high" if key == "highPrio" else "low",
            })
    return result


def _same_appointment(row: Mapping[str, Any], intent: AppointmentIntent) -> bool:
    if row.get("date") != intent.date or intent.slot is None:
        return False
    try:
        return slot_clock(appointment_slot(row.get("slot"))) == slot_clock(intent.slot)
    except ManagementError:
        return False


def _unscheduled(row: Mapping[str, Any]) -> bool:
    return all(key in row and row[key] is None for key in ("date", "slot"))


def _comfort_device_ref(installation_id: str, zone: str) -> str:
    return sha256(f"comfort-v1\0{installation_id}\0{zone}".encode()).hexdigest()


class _ManagementRequest:
    """Bind the entire dialogue to one session and pace its HTTP requests."""

    def __init__(
        self, client: ManagementClient, headers: dict[str, str], token: str | None,
        context: ManagementContext, *, recheck_on_admission: bool = False,
    ) -> None:
        self._client = client
        self._headers = headers
        self._token = token
        self._context = context
        self._recheck_on_admission = recheck_on_admission

    @property
    def key_rename_scope(self) -> tuple[str, str, str]:
        """Bind challenges to one installation, panel and authenticated session."""
        assert isinstance(self._token, str)
        return self._context.installation_id, self._context.panel, sha256(self._token.encode()).hexdigest()

    async def _read_key_activity_root(self, query: q.Query, values: Mapping[str, Any],
                                      scope: KeyActivationScope, guard: Callable[[], None]) -> object:
        payload = await self._fetch_payload(query, values, deadline=scope.deadline, guard=guard)
        scope.require_time(monotonic())
        if isinstance(payload, Mapping):
            metadata = ordinary_otp_metadata(payload, query.root)
            if metadata is not None and metadata.get("auth-code") == "10001":
                raise ManagementVerificationRequired(sms=False)
        return private_result(payload, query.root, "The private key activity page is unavailable")

    async def _fetch_payload(
        self, query: q.Query, values: Mapping[str, Any], *, security: str | None = None,
        deadline: float | None = None, guard: Callable[[], None] | None = None,
    ) -> object:
        loop = asyncio.get_running_loop()
        remaining = self._client._next_management_request - loop.time()
        if remaining > 0:
            await asyncio.sleep(remaining)

        def require_current_request() -> None:
            if guard is not None:
                guard()
            if deadline is not None and monotonic() >= deadline:
                raise ManagementError("The key verification has expired")
            if self._client._get_current_credentials()[0] != self._token:
                raise MyVerisureAuthenticationError("Verisure session changed during management")

        require_current_request()
        variables = {"numinst": self._context.installation_id, "panel": self._context.panel, **values}
        declared = {field.split(":")[0] for field in query.declarations.split(", ")}
        options: dict[str, Any] = {}
        if query.response_limit is not None:
            options["response_limit"] = query.response_limit
        if self._recheck_on_admission and (deadline is not None or guard is not None):
            options["before_send"] = require_current_request
        try:
            payload = await self._client._execute_query_direct(
                query.document, {key: value for key, value in variables.items() if key in declared},
                self._headers if security is None else {**self._headers, "Security": security},
                **options,
            )
        finally:
            self._client._next_management_request = loop.time() + _POLL_SECONDS
        if self._client._get_current_credentials()[0] != self._token:
            raise MyVerisureAuthenticationError("Verisure session changed during management")
        if guard is not None:
            guard()
        return payload

    async def _fetch(
        self, query: q.Query, values: Mapping[str, Any], *, security: str | None = None,
        deadline: float | None = None, guard: Callable[[], None] | None = None,
    ) -> object:
        payload = await self._fetch_payload(query, values, security=security, deadline=deadline, guard=guard)
        if query is q.RENAME_KEY and isinstance(payload, dict) and (denial := _key_rename_denial(payload, query.root)):
            raise denial
        if isinstance(payload, Mapping):
            metadata = ordinary_otp_metadata(payload, query.root)
            if metadata is not None and metadata.get("auth-code") == "10001":
                kind = metadata.get("auth-type")
                raise ManagementVerificationRequired(sms=isinstance(kind, str) and kind.upper() == "OTP")
        data = payload.get("data") if isinstance(payload, dict) and "errors" not in payload else None
        return data.get(query.root) if isinstance(data, dict) else None

    async def _send(
        self, query: q.Query, values: Mapping[str, Any], *, security: str | None = None,
        deadline: float | None = None, guard: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        result = await self._fetch(query, values, security=security, deadline=deadline, guard=guard)
        if not isinstance(result, dict):
            raise ManagementError(_UNCONFIRMED)
        return result

    async def read_collection(self, query: q.Query) -> list[dict[str, Any]]:
        return _records(await self._fetch(query, {}))

    async def read(
        self, query: q.Query, *, expect_result: bool = True, deadline: float | None = None,
        guard: Callable[[], None] | None = None, **values: Any,
    ) -> dict[str, Any]:
        payload = await self._send(query, values, deadline=deadline, guard=guard)
        if expect_result and payload.get("res") != "OK":
            raise ManagementError(_UNCONFIRMED)
        return payload

    async def complete(
        self, query: q.Query, status: q.Query, *, status_values: Mapping[str, Any] | None = None,
        accept_immediate: bool = False, security: str | None = None, deadline: float | None = None, **values: Any,
    ) -> dict[str, Any]:
        initial = await self._send(query, values, security=security, deadline=deadline)
        return await self.wait_for_completion(
            initial, status, values if status_values is None else status_values, accept_immediate=accept_immediate,
        )

    async def wait_for_completion(
        self, initial: Mapping[str, Any], status: q.Query, values: Mapping[str, Any], *, accept_immediate: bool,
        guard: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        reference = initial.get("referenceId")
        if accept_immediate and initial.get("res") == "OK" and reference is None:
            return dict(initial)
        if initial.get("res") not in ("OK", "WAIT") or not isinstance(reference, str) or not 0 < len(reference) <= 256:
            raise ManagementError(_UNCONFIRMED)
        for counter in range(1, _MAX_POLLS + 1):
            result = await self._send(status, {
                **values, "referenceId": reference, "counter": counter,
            }, guard=guard)
            if result.get("res") == "OK":
                return result
            if result.get("res") != "WAIT":
                break
        raise ManagementError(_UNCONFIRMED)
