"""DataUpdateCoordinator for the My Verisure integration."""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine, Mapping
from contextlib import asynccontextmanager
from functools import wraps
from typing import Any, Concatenate, Dict, ParamSpec, TypeVar, cast
from datetime import timedelta
from pathlib import Path
from secrets import token_hex
from time import monotonic

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import STORAGE_DIR
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.components.persistent_notification import async_create

from .core.application.exceptions import MyVerisureAuthenticationError, MyVerisureError
from .core.api.exceptions import MyVerisureServiceBlockedError
from .core.api.device_manager import DeviceManager
from .core.api.alarm_client import AlarmClient
from .core.api.provider_request_gate import ProviderOperationState, get_provider_request_gate
from .push import HomeAssistantPush, async_reconcile_profile
from .notification_runtime import NotificationRuntime
from .core.dependency_injection.composition_root import (
    CompositionRoot,
    build_my_verisure_composition_root,
)
from .core.application.coordinator_authentication import CoordinatorAuthenticationPolicy
from .core.application.coordinator_alarm_commands import COMMANDS
from .core.application.translation_service import TranslationService
from .core.application.coordinator_failure import (
    CoordinatorFailureClassifier,
    CoordinatorFailureKind,
)
from .core.application.coordinator_snapshot import merge_alarm_snapshot
from .core.application.alarm_status_service import AlarmStatusService, KNOWN_PANEL_CODES
from .core.application.alarm_state import AlarmState, analyze_alarm_state
from .core.utils.jwt_utils import get_jwt_payload, is_jwt_expired
from .core.coordinator_snapshot_store import CoordinatorSnapshotStore
from .core.application.coordinator_refresh_effects import CoordinatorRefreshEffects
from .core.application.coordinator_camera_refresh import CoordinatorCameraRefresh
from .core.application.coordinator_notifications import CoordinatorNotificationService
from .core.application.coordinator_session_policy import (
    CoordinatorSessionPolicy,
    SessionAction,
)
from .core.application.installation_snapshot_service import InstallationSnapshotService
from .core.application.device_inventory import inventory_rows, physical_inventory
from .core.application.partitioned_installation_users import (
    PARTITIONED_USERS_UNAVAILABLE, PartitionedUser, PartitionedUsersRepository, PartitionedUsersScope,
)
from .core.application.legacy_installation_users import (
    LEGACY_USERS_UNAVAILABLE, LegacyUsersRepository, LegacyUsersScope, LegacyUsersView,
)
from .core.application.connected_camera_inventory import (
    CAMERA_INVENTORY_UNAVAILABLE, CameraFamily, CameraInventoryRepository, CameraInventoryScope,
)
from .core.application.smart_lock_status import (
    SMART_LOCK_STATUS_UNAVAILABLE, SmartLockStatus, SmartLockStatusRepository, SmartLockStatusScope, SmartLockTarget,
    smart_lock_targets,
)
from .core.application.smart_lock_settings import (
    SMART_LOCK_REVIEW_EXPIRED, SMART_LOCK_SETTINGS_UNAVAILABLE, SmartLockAutolockChange, SmartLockChange,
    SmartLockSettings, SmartLockSettingsRepository, SmartLockSettingsReview, SmartLockSettingsScope,
    lock_settings_baseline, valid_assistant_time,
)
from .core.application.sensor_suspensions import (
    SENSOR_SUSPENSIONS_UNAVAILABLE, SensorSuspensions, SensorSuspensionsRepository, SensorSuspensionsScope, suspension_targets,
)
from .core.application.activity_photos import (
    ACTIVITY_PHOTO_UNAVAILABLE, ActivityPhoto, ActivityPhotoRepository, ActivityPhotoScope, ActivityPhotoSelection,
)
from .core.application.system_information import (
    SYSTEM_INFORMATION_UNAVAILABLE, SystemInformation, SystemInformationRepository, SystemInformationScope,
)
from .core.application.comfort_observation import (
    COMFORT_UNAVAILABLE, ComfortObservation, ComfortRepository, ComfortScope,
)
from .core.application.comfort_thresholds import (
    COMFORT_REVIEW_EXPIRED, ComfortThresholdReview, ComfortThresholdReviewConflict,
)
from .core.application.maintenance_history import (
    MAINTENANCE_HISTORY_UNAVAILABLE, MaintenanceHistory, MaintenanceHistoryRepository, MaintenanceHistoryScope,
)
from .core.application.activity_export import ACTIVITY_EXPORT_UNAVAILABLE, ActivityExportRepository, ActivityExportScope
from .core.application.doorbell_routing import DOORBELL_UNAVAILABLE, DoorbellRouting, DoorbellRoutingRepository, DoorbellScope, doorbell_readers
from .core.application.reader_quick_locking import (
    QUICK_LOCKING_EXPIRED, QUICK_LOCKING_UNAVAILABLE, QuickLockingReview, QuickLockingSnapshot,
    ReaderQuickLocking, ReaderQuickLockingRepository, ReaderQuickLockingScope, quick_locking_targets,
)
from .core.application.svk_sound import (
    SVK_SOUND_EXPIRED, SVK_SOUND_UNAVAILABLE, SvkSoundLevels, SvkSoundRepository, SvkSoundReview,
    SvkSoundScope, SvkSoundSettings, SvkSoundSnapshot, svk_sound_targets,
)
from .core.application.conectame_status import (
    CONECTAME_STATUS_UNAVAILABLE, ConectameStatus, ConectameStatusRepository, ConectameStatusScope,
)
from .core.application.panel_exceptions import (
    PANEL_EXCEPTIONS_RECEIPT, PANEL_EXCEPTIONS_UNAVAILABLE, PanelExceptionsReceipt, PanelExceptionsView,
    bind_panel_exceptions, panel_exceptions_scope, panel_exceptions_view,
)
from .core.application.panel_power import (
    POWER_UNAVAILABLE, PanelPowerReceipt, bind_panel_power, panel_power_scope, panel_power_view,
)
from .core.application.installation_alias import (
    INSTALLATION_ALIAS_EXPIRED, INSTALLATION_ALIAS_UNAVAILABLE, InstallationAliasRepository,
    InstallationAliasReview, InstallationAliasScope, installation_alias_baseline,
)
from .core.application.contact_language import (
    CONTACT_LANGUAGE_EXPIRED, CONTACT_LANGUAGE_UNAVAILABLE, ContactCommunications, ContactLanguageRepository,
    ContactLanguageReview, ContactLanguageScope,
)
from .core.application.action_plan_overview import (
    ACTION_PLAN_UNAVAILABLE, ActionPlanOverview, ActionPlanRepository, ActionPlanScope,
)
from .core.application.long_term_schedule import (
    LONG_TERM_SCHEDULE_UNAVAILABLE, LongTermPeriod, LongTermScheduleRepository, LongTermScheduleScope,
)
from .core.application.incident_history import (
    INCIDENT_HISTORY_UNAVAILABLE, IncidentDetailObservation, IncidentDetailView, IncidentHistoryObservation,
    IncidentGallery, IncidentHistoryRepository, IncidentHistoryScope, IncidentHistoryView, IncidentSelections,
)
from .core.application.incident_occupancy_report import OCCUPANCY_REPORT_UNAVAILABLE
from .core.application.device_management_state import merge_confirmed_alias
from .device import installation_device_enabled
from .management_results import ManagementResults
from .panel_settings_results import PanelSettingsResults
from .routine_settings_results import RoutineSettingsResults
from .private_history_results import InboxReview, PrivateHistoryResults
from .contact_results import ContactResults
from .remote_revision_results import RemoteRevisionResults
from .core.application.invoices import (
    INVOICES_UNAVAILABLE, Invoice, InvoiceList, InvoiceRepository, InvoiceScope, InvoiceSelections,
)
from .core.application.contract_document import (
    CONTRACT_UNAVAILABLE, ContractAccess, ContractDialogue, ContractRepository, ContractVerificationView,
)
from .core.application.contact_states import ContactReadScope, contact_targets
from .core.application.remote_revision import (
    REPORT_UNAVAILABLE, RemoteRevisionRead, RemoteRevisionReportRead, RemoteRevisionReportRepository, RemoteRevisionScope,
)
from .core.application.inbox_read_state import InboxReadReceipt, InboxReadRequest, InboxReadScope, InboxReadStateRepository, InboxSelection
from .core.application.panel_settings_state import DELAY_ACTIONS
from .core.application.routine_settings_state import ROUTINE_ACTIONS
from .core.application.private_history_state import HISTORY_ACTIONS
from .core.application.protected_codewords import (
    CodewordRequest, CodewordsAuthority, CodewordsScope, CodewordsSnapshot,
    CodewordVerification, CodewordWriteAccepted, codewords_available,
)
from .core.application.protected_codewords_port import CodewordsRepository
from .core.application import protected_key_activation as key_activation_policy
from .core.application.protected_key_activation import (
    KeyActivationBaseline, KeyActivationRequest, KeyActivationResult, KeyActivationScope,
    KeyActivationSms,
)
from .core.application.protected_key_activation_port import ProtectedKeyRepository
from .core.application.key_assignment import KeyAssignmentRequest, KeyAssignmentResult, KeyAssignmentReview, KeyAssignmentSms
from .core.application.key_activity import KeyActivityPage, key_activity_available
from .core.application import key_tracking as key_tracking_policy
from .core.application.key_tracking import KeyTrackingBaseline, KeyTrackingRequest, KeyTrackingResult, KeyTrackingSms
from .core.application.protected_user_pin import (
    PinProtocol, PinUserCollection, UserPinAuthority, UserPinRequest,
    UserPinScope, UserPinVerification, user_pin_available,
)
from .core.application.protected_user_pin_port import PinProviderResult, UserPinRepository
from .core.application.user_pin import PinStatus, UserPinDispatch
from .core.application.user_pin_dialogue import UserPinDialogue
from .core.application.codewords_dialogue import CodewordsDialogue
from .core.application.trusted_terminals import TerminalAuthority, TerminalScope, terminals_available
from .core.application.trusted_terminals_port import TerminalsRepository
from .core.application.terminal_dialogue import TerminalDialogue
from .core.application.protected_visits import (
    VisitAuthority, VisitRequest, VisitScope, visits_available,
)
from .core.application.protected_visits_port import VisitRepository
from .core.application.battery_dialogue import BatteryDialogue
from .core.application.protected_batteries import BatteryAuthority, BatteryScope, batteries_available
from .core.application.protected_batteries_port import BatteryRepository
from .core.application.visit_dialogue import VisitDialogue
from .core.application.management import (
    DEVICE_ACTIONS, PARTITION_PANELS, WRITE_ACTIONS, ComfortThresholds, ManagementAction, ManagementContext, ManagementError,
    ManagementRepository,
)
from .core.application.management_access import (
    ManagementAccess, ManagementInterventionRequired, ManagementOrigin,
    ManagementVerificationRequired,
)
from .core.application.key_rename import KeyRenameVerificationRequired
from .core.application.wifi_form import WifiFormScope
from .core.application.wifi_signal import (
    WIFI_SIGNAL_UNAVAILABLE, WifiConnectionReceipt, WifiSignal, WifiSignalRepository, WifiSignalScope, bind_wifi_connection,
)
from .core.application.polling import normalize_scan_interval
from .core.use_cases.interfaces.auth_use_case import AuthUseCase
from .core.use_cases.interfaces.installation_use_case import InstallationUseCase
from .core.use_cases.interfaces.alarm_use_case import AlarmUseCase
from .core.use_cases.interfaces.get_installation_devices_use_case import GetInstallationDevicesUseCase
from .core.use_cases.interfaces.refresh_camera_images_use_case import RefreshCameraImagesUseCase
from .core.use_cases.interfaces.create_dummy_camera_images_use_case import CreateDummyCameraImagesUseCase
from .core.session_manager import SessionManager
from .core.file_manager import FileManager
from .core.const import (
    CONF_INSTALLATION_ID,
    CONF_MANAGEMENT_ENABLED,
    CONF_AUTOMATION_ACTIONS,
    CONF_USER,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
    CONF_SCAN_INTERVAL,
    CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL,
    CONF_DEV_MODE,
    CONF_PUSH_ENABLED,
)
from .core.log_utils import redact_sensitive_data, reset_dev_mode, set_dev_mode, should_log_detailed
from .core.application.models.alarm import AlarmStatus, ArmResult, DisarmResult
from .device_inventory import registry_identifier

_P = ParamSpec("_P")
_T = TypeVar("_T")


def _entry_operation(
    method: Callable[Concatenate[MyVerisureDataUpdateCoordinator, _P], Coroutine[Any, Any, _T]],
) -> Callable[Concatenate[MyVerisureDataUpdateCoordinator, _P], Coroutine[Any, Any, _T]]:
    """Track nested entry work so unload drains it before restoring credentials."""
    @wraps(method)
    async def wrapped(self: MyVerisureDataUpdateCoordinator, *args: _P.args, **kwargs: _P.kwargs) -> _T:
        if self.__dict__.get("_closing", False):
            raise MyVerisureError("Integration is unloading")
        task = asyncio.current_task()
        assert task is not None
        operations: dict[asyncio.Task[Any], int] = self.__dict__.setdefault("_operation_tasks", {})
        operations[task] = operations.get(task, 0) + 1
        try:
            return await method(self, *args, **kwargs)
        finally:
            if operations[task] == 1:
                operations.pop(task)
            else:
                operations[task] -= 1
    return wrapped


class MyVerisureDataUpdateCoordinator(DataUpdateCoordinator):
    """A My Verisure Data Update Coordinator."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        composition_root: CompositionRoot | None = None,
    ) -> None:
        """Initialize the My Verisure hub."""
        self.hass = hass
        self.config_entry = entry
        self.installation_id: str = cast(str, entry.data[CONF_INSTALLATION_ID])
        # HA constructs this coordinator in an executor; bind loop-owned locks
        # lazily when the first asynchronous operation runs.
        self._operation_state: ProviderOperationState | None = None
        self._contact_language_review: ContactLanguageReview | None = None
        self._installation_alias_review: InstallationAliasReview | None = None
        self._comfort_threshold_review: ComfortThresholdReview | None = None
        self._svk_sound_review: SvkSoundReview | None = None
        self._reader_quick_locking_review: QuickLockingReview | None = None
        self._smart_lock_settings_review: SmartLockSettingsReview | None = None
        
        project_root = Path(hass.config.path(STORAGE_DIR)) / f"my_verisure_{entry.entry_id}"
        session_file = project_root / "data" / "session.json"

        self._push_enabled = bool(entry.options.get(CONF_PUSH_ENABLED, False))
        self.composition_root = composition_root or build_my_verisure_composition_root(
            project_root=project_root,
            **({"push_enabled": True} if self._push_enabled else {}),
        )
        self._push = HomeAssistantPush(hass, self.composition_root, enabled=self._push_enabled,
            installation_id=self.installation_id, entry_id=entry.entry_id, options=dict(entry.options))
        self.notification_hub = self._push.hub
        self._login_lock = asyncio.Lock()

        self.auth_use_case = self.composition_root.get(cast(type[Any], AuthUseCase))
        self.installation_use_case = self.composition_root.get(cast(type[Any], InstallationUseCase))
        self.get_installation_devices_use_case = self.composition_root.get(
            cast(type[Any], GetInstallationDevicesUseCase)
        )
        self.alarm_use_case = self.composition_root.get(cast(type[Any], AlarmUseCase))
        self.snapshot_service = InstallationSnapshotService(
            self.installation_use_case,
            self.alarm_use_case,
        )
        self.refresh_camera_images_use_case = self.composition_root.get(
            cast(type[Any], RefreshCameraImagesUseCase)
        )
        self.create_dummy_camera_images_use_case = self.composition_root.get(
            cast(type[Any], CreateDummyCameraImagesUseCase)
        )
        self.coordinator_camera_refresh = CoordinatorCameraRefresh(
            self.refresh_camera_images_use_case
        )

        self.session_manager = self.composition_root.get(SessionManager)
        self._installation_auth_hash: str | None = None
        self._camera_refresh_lock = asyncio.Lock()
        username = self.config_entry.data.get(CONF_USER)
        password = self.config_entry.data.get(CONF_PASSWORD)
        if isinstance(username, str) and isinstance(password, str):
            self.session_manager.set_login_credentials(username, password)
        self.file_manager = self.composition_root.get(FileManager)
        self.snapshot_store = CoordinatorSnapshotStore(self.file_manager)
        self.refresh_effects = CoordinatorRefreshEffects(
            self.snapshot_store,
            self.async_set_updated_data,
            self.create_dummy_camera_images_use_case,
        )
        self.authentication_policy = CoordinatorAuthenticationPolicy(
            login=self.async_login,
            load_cache=self.async_load_alarm_info,
        )
        
        # Reference to alarm control panel for state updates
        self._alarm_control_panel = None
        self._button = None
        self._failure_classifier = CoordinatorFailureClassifier()
        self._translation_service = TranslationService(Path(__file__).parent / "translations")
        self.notifications = CoordinatorNotificationService(
            self.get_translation,
            lambda message, *, title, notification_id: async_create(
                self.hass,
                message,
                title=title,
                notification_id=notification_id,
            ),
        )
        self.session_policy = CoordinatorSessionPolicy()

        # Store session file path for later loading
        self.session_file = session_file

        self._dev_mode = bool(
            entry.options.get(CONF_DEV_MODE, entry.data.get(CONF_DEV_MODE, False))
        )

        # Get scan interval from config entry (options override data)
        scan_interval_minutes = normalize_scan_interval(
            entry.options.get(
                CONF_SCAN_INTERVAL,
                entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            )
        )
        
        LOGGER.info(
            "My Verisure coordinator: scan_interval=%s min (config default %s min)",
            scan_interval_minutes,
            DEFAULT_SCAN_INTERVAL,
        )
        scan_interval = timedelta(minutes=scan_interval_minutes)

        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=scan_interval,
        )
        self._notification_runtime = NotificationRuntime(self, self.notification_hub)

    def notification_diagnostics(self) -> dict[str, Any]:
        """Expose finite local health without issuing provider requests."""
        summary = self._push.diagnostics()
        from .core.api.notification_mapper import REQUEST_KINDS
        from .core.application.notification_verification import has_smart_notifications
        verification_kinds = {"photo_reported", "alarm_operation_reported", "security_incident_reported", "arm_reminder", "unprotected_home", "smart_disarm_notice"}
        summary["category_coverage"] = {
            request: {"source_known": True, "deliveries_observed": summary["coverage"].get(request, 0),
                      "verification_supported": kind in verification_kinds and (kind != "security_incident_reported" or request == "SMARTNOT"),
                      "entitled": has_smart_notifications(self.data) if request == "SMARTNOT" and self.data else None}
            for request, kind in REQUEST_KINDS.items()
        }
        return {**summary, "refresh": self._notification_runtime.diagnostics(),
                "last_state_sync": self._notification_runtime.last_state_sync}

    @_entry_operation
    async def async_login(self) -> bool:
        """Serialize authentication and commit the staged push address on success."""
        lock = getattr(self, "_login_lock", None)
        if lock is None:
            self._login_lock = lock = asyncio.Lock()
        async with lock:
            accepted = False
            try:
                accepted = await self._async_login_transaction()
                return accepted
            finally:
                push = getattr(self, "_push", None)
                finish = getattr(push, "async_finish_auth", None)
                if callable(finish):
                    await finish(accepted)

    async def _async_login_transaction(self) -> bool:
        """Login to My Verisure with improved error handling and caching."""
        try:
            push = getattr(self, "_push", None)
            if push is not None:
                await push.async_prepare()
            runtime = getattr(self, "_notification_runtime", None)
            if runtime is not None:
                runtime.activate()
            decision = self.session_policy.decide(self.session_manager)
            LOGGER.debug(
                "AUTH_FLOW[async_login]: action=%s, authenticated=%s, valid=%s, blocked=%s, has_cache=%s",
                decision.action,
                decision.authenticated,
                decision.valid,
                decision.blocked,
                bool(await self.async_load_alarm_info()),
            )
            if decision.action is SessionAction.SKIP_BLOCKED:
                LOGGER.warning(
                    "Login skipped: service temporarily blocked (cooldown active) - "
                    "will use cached data if available"
                )
                return False

            if decision.action is SessionAction.USE_VALID_SESSION:
                LOGGER.debug("Using existing valid session")
                return True

            if decision.action is SessionAction.UNAVAILABLE:
                LOGGER.warning(
                    "Cannot attempt session refresh (authenticated=%s, blocked=%s, valid=%s)",
                    decision.authenticated,
                    decision.blocked,
                    decision.valid,
                )
                return False

            LOGGER.info("Session invalid, attempting automatic refresh...")
            return await self.async_refresh_session()

        except MyVerisureServiceBlockedError:
            LOGGER.error("Service temporarily blocked during login")
            # Send service blocked notification
            await self.notifications.notify(
                title_key="notifications.service.blocked.title",
                message_key="notifications.service.blocked.message",
                notification_id="verisure_service_blocked",
            )
            return False
        except asyncio.CancelledError:
            raise
        except MyVerisureError:
            raise
        except Exception:
            LOGGER.error("Login failed")
            return False

    async def async_refresh_session(self) -> bool:
        """Try to refresh the session using saved session data."""
        try:
            # Try to load and validate session
            if await self.session_manager.ensure_authenticated(interactive=False):
                if self.session_manager.is_session_valid():
                    LOGGER.info("Session refreshed successfully")
                    return True
                LOGGER.warning("Loaded session is not valid")
                return False
            else:
                LOGGER.info("No session file found or failed to load")
                return False
                
        except asyncio.CancelledError:
            raise
        except MyVerisureError:
            raise
        except Exception:
            LOGGER.error("Session refresh failed")
            raise MyVerisureError("Session refresh failed") from None

    def _panel_capabilities_from_stored_data(
        self,
    ) -> tuple[str | None, str | None]:
        """Extract panel and capabilities from last coordinator payload if present."""
        payload = self.data or {}
        detailed = payload.get("detailed_installation")
        if not detailed or not isinstance(detailed, dict):
            return None, None
        inst = detailed.get("installation")
        if not isinstance(inst, dict):
            return None, None
        panel = inst.get("panel") or None
        caps = inst.get("capabilities") or None
        return panel, caps

    def _get_operation_state(self) -> ProviderOperationState:
        """Share ordering for one physical installation without exposing its ID."""
        state = self.__dict__.get("_operation_state")
        if state is None:
            namespace = hashlib.sha256(f"ES\0{self.installation_id}".encode()).hexdigest()
            state = get_provider_request_gate().get_operation_state(f"alarm:{namespace}")
            self._operation_state = state
        return state

    def _snapshot_after_obsolete_read(self) -> Dict[str, Any]:
        """Never return an older response to the DataUpdateCoordinator publisher."""
        if isinstance(self.data, dict) and self.data:
            return self.data
        raise UpdateFailed("Alarm state changed while reading; reconciliation required")

    async def _advance_state_generation(self) -> None:
        state = self._get_operation_state()
        async with state.publication_lock:
            state.generation += 1

    async def _apply_snapshot_while_locked(
        self, snapshot: Dict[str, Any], *, create_dummy_images: bool,
    ) -> None:
        """Drain the persistence task before its publication lock can be released.

        A cancelled to_thread waiter cannot stop an older filesystem write.
        Shield and own that operation so it cannot overtake the next snapshot.
        """
        publication = asyncio.create_task(self.refresh_effects.apply(
            snapshot, self.installation_id, create_dummy_images=create_dummy_images,
        ))
        publications = self.__dict__.setdefault("_publication_tasks", set())
        publications.add(publication)
        try:
            await self._await_owned_publication(publication)
        finally:
            publications.discard(publication)

    async def _await_owned_publication(self, publication: asyncio.Task[None]) -> None:
        """Keep cancellation from abandoning the worker behind a snapshot save."""
        try:
            await asyncio.shield(publication)
        except asyncio.CancelledError:
            while not publication.done():
                try:
                    await asyncio.shield(publication)
                except asyncio.CancelledError:
                    continue
                except Exception:
                    break
            if not publication.cancelled():
                publication.exception()
            raise

    async def _publish_current_snapshot(
        self, snapshot: Dict[str, Any], generation: int, auth_hash: str | None,
        *, create_dummy_images: bool, inventory_observed: bool = False,
    ) -> Dict[str, Any] | None:
        """Commit only a read from the still-current operation/session generation."""
        state = self._get_operation_state()
        async with state.publication_lock:
            if (
                generation != state.generation or state.lock.locked()
                or auth_hash != self.get_session_hash()
            ):
                return None
            state.generation += 1
            options = getattr(getattr(self, "config_entry", None), "options", {})
            diagnostic_session = auth_hash if options.get(CONF_MANAGEMENT_ENABLED) is True else None
            bind_panel_exceptions(snapshot, self.installation_id, diagnostic_session)
            bind_panel_power(snapshot, self.installation_id, diagnostic_session)
            bind_wifi_connection(snapshot, self.installation_id, diagnostic_session, self.wifi_form_generation())
            results = self.__dict__.get("_management_results")
            if inventory_observed and results is not None:
                results.reconcile(snapshot, self.config_entry.entry_id, self.installation_id)
            await self._apply_snapshot_while_locked(snapshot, create_dummy_images=create_dummy_images)
            runtime = getattr(self, "_notification_runtime", None)
            if runtime is not None:
                runtime.state_synchronized(snapshot)
            return snapshot

    @_entry_operation
    async def _async_refresh_alarm_only(self) -> Dict[str, Any]:
        """Refresh alarm status and merge into existing coordinator data."""
        tok = set_dev_mode(self._dev_mode)
        try:
            state = self._get_operation_state()
            if state.lock.locked():
                return self._snapshot_after_obsolete_read()
            generation = state.generation
            if not await self.async_login():
                raise UpdateFailed("Failed to login to My Verisure")

            panel, caps = await self._async_ensure_installation_context()
            if not panel or not caps:
                return await self._async_update_data()

            auth_hash = self.get_session_hash()
            LOGGER.info("Refreshing alarm state")
            alarm_status = await self.alarm_use_case.get_alarm_status(
                self.installation_id,
                panel=panel,
                capabilities=caps,
            )
            detailed_installation = (self.data or {}).get("detailed_installation")
            if not detailed_installation:
                return await self._async_update_data()

            result = merge_alarm_snapshot(
                installation_id=self.installation_id,
                alarm_status=alarm_status.dict(),
                detailed_installation=detailed_installation,
                timestamp=time.time(),
            )
            published = await self._publish_current_snapshot(
                result, generation, auth_hash,
                create_dummy_images=False,
            )
            if published is None:
                return self._snapshot_after_obsolete_read()
            LOGGER.info("Alarm state refreshed")
            return published
        finally:
            reset_dev_mode(tok)

    @_entry_operation
    async def async_refresh_current_alarm_state(self) -> Dict[str, Any] | None:
        """Reconcile a notification with native status only, without radio fallback.

        Permission renewal may perform its existing installation-context read.
        A superseded/in-flight operation returns None, never a cached snapshot
        masquerading as a new notification confirmation.
        """
        tok = set_dev_mode(self._dev_mode)
        try:
            state = self._get_operation_state()
            if state.lock.locked():
                return None
            generation = state.generation
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            panel, caps = await self._async_ensure_installation_context()
            if generation != state.generation or state.lock.locked():
                return None
            auth_hash = self.get_session_hash()
            reader = self.composition_root.get(AlarmClient)
            zones = await reader.get_current_alarm_status(self.installation_id, panel, caps)
            normalized = analyze_alarm_state({"data": zones})
            known = normalized.state != AlarmState.UNKNOWN
            status = AlarmStatus(
                success=known,
                message="Current panel state confirmed" if known else "Alarm status unknown",
                status=("OK" if normalized.state == AlarmState.DISARMED else "ALARM") if known else None,
                data=zones,
            )
            snapshot = merge_alarm_snapshot(
                installation_id=self.installation_id,
                alarm_status=status.dict(),
                detailed_installation=(self.data or {}).get("detailed_installation", {}),
                timestamp=time.time(),
            )
            return await self._publish_current_snapshot(
                snapshot, generation, auth_hash, create_dummy_images=False,
            )
        finally:
            reset_dev_mode(tok)

    @_entry_operation
    async def _async_update_data(self) -> Dict[str, Any]:
        """Update data via My Verisure API."""
        tok = set_dev_mode(self._dev_mode)
        try:
            try:
                state = self._get_operation_state()
                if state.lock.locked():
                    return self._snapshot_after_obsolete_read()
                generation = state.generation
                LOGGER.debug("AUTH_FLOW[update_data]: starting update cycle")
                authentication = await self.authentication_policy.authenticate()
                if not authentication.authenticated:
                    if authentication.cached_data:
                        LOGGER.warning("Login failed but using cached coordinator data")
                        if generation != state.generation:
                            return self._snapshot_after_obsolete_read()
                        return authentication.cached_data
                    raise UpdateFailed("Failed to login to My Verisure")

                LOGGER.info("Updating alarm and installation data")
                snapshot_auth_hash = self.get_session_hash()
                result = await self.snapshot_service.refresh(self.installation_id)
                if snapshot_auth_hash != self.get_session_hash():
                    raise MyVerisureError("Session changed while loading installation")
                self._installation_auth_hash = snapshot_auth_hash
                if should_log_detailed():
                    LOGGER.debug(
                        "Coordinator snapshot (redacted): %s",
                        redact_sensitive_data(result),
                    )

                published = await self._publish_current_snapshot(
                    result, generation, snapshot_auth_hash,
                    create_dummy_images=True, inventory_observed=True,
                )
                if published is None:
                    return self._snapshot_after_obsolete_read()
                LOGGER.info("Alarm and installation data updated")
                return published

            except asyncio.CancelledError:
                raise
            except Exception as ex:
                failure = self._failure_classifier.classify(ex)
                LOGGER.error("Coordinator update failed (%s)", failure.kind)
                if failure.kind is CoordinatorFailureKind.SERVICE_BLOCKED:
                    await self.notifications.notify(
                        title_key="notifications.service.blocked.title",
                        message_key="notifications.service.blocked.message",
                        notification_id="verisure_service_blocked",
                    )
                    cached_data = await self.async_load_alarm_info()
                    if cached_data:
                        LOGGER.warning("Service blocked but using cached coordinator data")
                        if generation != state.generation:
                            return self._snapshot_after_obsolete_read()
                        return cached_data
                    raise UpdateFailed("Service temporarily blocked") from None
                if failure.kind is CoordinatorFailureKind.AUTHENTICATION:
                    raise ConfigEntryAuthFailed from None
                if isinstance(ex, MyVerisureError):
                    raise
                raise UpdateFailed(failure.message) from None
        finally:
            reset_dev_mode(tok)

    def load_alarm_info(self) -> Dict[str, Any]:
        """Load the last saved data from coordinator data file."""
        return self.snapshot_store.load()

    async def async_load_alarm_info(self) -> Dict[str, Any]:
        """Load the last saved data without blocking the event loop."""
        return await asyncio.to_thread(self.load_alarm_info)

    def get_alarm_info_info(self) -> Dict[str, Any]:
        """Get information about the last saved data file."""
        return self.snapshot_store.metadata()

    async def _async_ensure_installation_context(self) -> tuple[str, str]:
        """Bind installation permissions to the current authenticated session."""
        current_hash = self.get_session_hash()
        if not current_hash:
            raise MyVerisureAuthenticationError("Authenticated session unavailable")
        panel, caps = self._panel_capabilities_from_stored_data()
        claims = get_jwt_payload(caps) if caps else None
        expired = bool(caps and claims is not None and is_jwt_expired(caps))
        if self._installation_auth_hash == current_hash and panel and caps and not expired:
            return panel, caps

        LOGGER.info("Refreshing installation permissions for the current session")
        detailed = await self.installation_use_case.get_installation_services(self.installation_id)
        panel = detailed.installation.panel
        caps = detailed.installation.capabilities
        if not panel or not caps:
            raise MyVerisureError("Installation context unavailable")
        if current_hash != self.get_session_hash():
            raise MyVerisureError("Session changed while loading installation permissions")
        self.data = {**(self.data or {}), "detailed_installation": detailed.dict()}
        self._installation_auth_hash = current_hash
        return panel, caps

    @callback
    def management_action_available(self, action: ManagementAction) -> bool:
        """Check the last known owner capabilities without requesting panel data."""
        panel, caps = self._panel_capabilities_from_stored_data()
        if not panel or not caps:
            return False
        try:
            context = ManagementContext.from_snapshot(self.data or {}, self.installation_id, panel, caps)
        except ManagementError:
            return False
        return context.supports(action, None)

    @_entry_operation
    async def async_manage_installation(
        self, action: ManagementAction, device_references: frozenset[tuple[str, str]],
        values: dict[str, Any], *, origin: ManagementOrigin = ManagementOrigin.INTERACTIVE,
        wifi_scope: WifiFormScope | None = None,
    ) -> dict[str, Any]:
        """Run an explicit management action under the installation's operation lock."""
        self._require_management_access(action, origin)
        if action is ManagementAction.LIST_KEYRING:
            self.keyring_form_context()
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            panel, caps = await self._async_ensure_installation_context()
            snapshot = self.data or {}
            context = ManagementContext.from_snapshot(snapshot, self.installation_id, panel, caps)
            if action is ManagementAction.SET_WIFI_CONFIGURATION:
                if not isinstance(wifi_scope, WifiFormScope):
                    raise ManagementError("Open a new private Wi-Fi form")
                wifi_scope.require(context, self.get_session_hash(), now=self.hass.loop.time(), generation=self.wifi_form_generation())
            device = None
            if action in DEVICE_ACTIONS:
                inventory = physical_inventory(snapshot, self.installation_id)
                matches = [
                    record for record in inventory
                    if registry_identifier(
                        self.config_entry.entry_id, self.installation_id, record,
                    ) in device_references
                ]
                if len(matches) != 1 or sum(record.code == matches[0].code for record in inventory) != 1:
                    raise ManagementError("Selected Verisure device is unavailable")
                device = matches[0]
            if action in WRITE_ACTIONS:
                await self._advance_state_generation()
            self._require_management_access(action, origin)
            repository = self.composition_root.get(cast(type[ManagementRepository], ManagementRepository))
            results = None
            intent = None
            panel_results = None
            panel_intent = None
            routine_results = None
            routine_intent = None
            history_results = None
            history_intent = None
            if device is not None:
                if not context.supports(action, device):
                    raise ManagementError("This management action is unavailable for the selected device or panel")
                results = self._device_results()
                reference = registry_identifier(self.config_entry.entry_id, self.installation_id, device)[1]
                intent = results.begin(reference, action, values)
            if action in DELAY_ACTIONS:
                if not context.supports(action, None):
                    raise ManagementError("This panel settings action is unavailable")
                panel_results = self._panel_results()
                panel_intent = panel_results.begin(context, action, values)
            if action in ROUTINE_ACTIONS:
                routine_results = self._routine_results()
                routine_intent = routine_results.begin(context, action, values)
            if action in HISTORY_ACTIONS:
                history_results = self._history_results()
                history_intent = history_results.begin(context, action, values)
                values = history_intent.values
            try:
                if action is ManagementAction.LIST_KEYRING:
                    self.keyring_form_context()
                if action is ManagementAction.SET_WIFI_CONFIGURATION:
                    # Invalidate other open Wi-Fi forms even if this dispatched
                    # attempt later ends ambiguously. No unrelated action ages it.
                    self._wifi_form_revision = self.wifi_form_generation() + 1
                if action is ManagementAction.GET_CONTACT_STATES:
                    response = await self._read_contact_states(repository, context, values)
                elif action is ManagementAction.GET_LAST_REMOTE_REVISION:
                    response = await self._read_last_remote_revision(repository, context, values)
                else:
                    response = await repository.execute(action, context, device, values)
                if action is ManagementAction.LIST_KEYRING:
                    current = self.keyring_form_context()
                    if (current.panel, current.capabilities) != (context.panel, context.capabilities):
                        raise ManagementError("The private key inventory lost its installation context")
                if history_results is not None and history_intent is not None:
                    async with state.publication_lock:
                        observation = None if getattr(self, "_closing", False) else history_results.confirm(history_intent, response)
                        if observation is None:
                            raise ManagementError("Private history result requires a new scoped read")
                        response = {**response, "observation": observation}
                        history_results.notify()
                if action is ManagementAction.SET_WIFI_CONFIGURATION:
                    assert wifi_scope is not None
                    async with state.publication_lock:
                        wifi_scope.require_result(self.wifi_form_context(), self.get_session_hash(), now=self.hass.loop.time(), generation=self.wifi_form_generation())
                if routine_results is not None and routine_intent is not None:
                    async with state.publication_lock:
                        if getattr(self, "_closing", False) or not routine_results.confirm(routine_intent, response):
                            raise ManagementError("Routine result requires reconciliation before another change")
                        if action in WRITE_ACTIONS:
                            state.generation += 1
                        routine_results.notify()
                if panel_results is not None and panel_intent is not None:
                    async with state.publication_lock:
                        if getattr(self, "_closing", False) or not panel_results.confirm(panel_intent, response):
                            raise ManagementError("Panel result requires reconciliation before another change")
                        if action in WRITE_ACTIONS:
                            state.generation += 1
                        panel_results.notify()
                if results is not None and intent is not None:
                    async with state.publication_lock:
                        if getattr(self, "_closing", False) or not results.confirm(intent, response):
                            raise ManagementError("Device result requires reconciliation before another change")
                        if action in WRITE_ACTIONS:
                            state.generation += 1
                        if action is ManagementAction.RENAME_DEVICE:
                            assert device is not None
                            updated = merge_confirmed_alias(self.data or {}, self.installation_id, device, response["alias"])
                            if updated is None:
                                raise ManagementError("Verisure confirmed the alias; refresh its inventory before another change")
                            try:
                                self.async_set_updated_data(updated)
                            except Exception:
                                raise ManagementError("Verisure confirmed the alias but HA could not publish it") from None
                        results.notify()
                return response
            except (KeyRenameVerificationRequired, ManagementVerificationRequired) as verification:
                if history_results is not None and history_intent is not None:
                    history_results.fail(history_intent)
                if routine_results is not None and routine_intent is not None:
                    routine_results.fail(routine_intent)
                if results is not None and intent is not None:
                    results.fail(intent)
                if panel_results is not None and panel_intent is not None:
                    panel_results.fail(panel_intent)
                if origin is ManagementOrigin.AUTOMATION:
                    if isinstance(verification, ManagementVerificationRequired):
                        raise ManagementInterventionRequired(
                            action, reason=verification.reason,
                            operation_accepted=verification.operation_accepted,
                        ) from None
                    raise ManagementInterventionRequired(action) from None
                raise
            except BaseException:
                if history_results is not None and history_intent is not None:
                    history_results.fail(history_intent)
                if routine_results is not None and routine_intent is not None:
                    routine_results.fail(routine_intent)
                if results is not None and intent is not None:
                    results.fail(intent)
                if panel_results is not None and panel_intent is not None:
                    panel_results.fail(panel_intent)
                raise

    @callback
    def wifi_form_generation(self) -> int:
        """Entry-owned network intent revision; no credentials or provider call."""
        return self.__dict__.get("_wifi_form_revision", 0)

    @callback
    def _private_owner_context(self, unavailable: str) -> ManagementContext:
        """Resolve current private authority locally without collecting credentials."""
        if (
            getattr(self, "_closing", False) or self.last_update_success is not True
            or self.config_entry.domain != DOMAIN or self.config_entry.state is not ConfigEntryState.LOADED
            or getattr(self.config_entry, "runtime_data", None) is not self
            or self.config_entry.data.get("installation_id") != self.installation_id
            or self.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True
        ):
            raise ManagementError(unavailable)
        panel, caps = self._panel_capabilities_from_stored_data()
        return ManagementContext.from_snapshot(self.data or {}, self.installation_id, panel, caps)

    def _private_installation_context(self, unavailable: str) -> ManagementContext:
        if not installation_device_enabled(self.hass, self.config_entry):
            raise ManagementError(unavailable)
        return self._private_owner_context(unavailable)

    @callback
    def partitioned_users_scope(self) -> PartitionedUsersScope | None:
        try:
            context = self._private_installation_context(PARTITIONED_USERS_UNAVAILABLE)
            return PartitionedUsersScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @_entry_operation
    async def async_partitioned_users(self, binding: str, user_allowed: Callable[[], bool]) -> list[PartitionedUser]:
        scope = self.partitioned_users_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(PARTITIONED_USERS_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.partitioned_users_scope() != scope:
                raise ManagementError(PARTITIONED_USERS_UNAVAILABLE)

        async def read() -> list[PartitionedUser]:
            repository = self.composition_root.get(cast(type[PartitionedUsersRepository], PartitionedUsersRepository))
            return await repository.partitioned_users(self._private_installation_context(PARTITIONED_USERS_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def legacy_users_scope(self) -> LegacyUsersScope | None:
        try:
            return LegacyUsersScope.open(self._private_installation_context(LEGACY_USERS_UNAVAILABLE), self.get_session_hash())
        except ManagementError:
            return None

    @_entry_operation
    async def async_read_legacy_users(self, binding: str, user_allowed: Callable[[], bool]) -> LegacyUsersView:
        """Recheck the current owner and exact scope around one paced private read."""
        scope = self.legacy_users_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(LEGACY_USERS_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.legacy_users_scope() != scope:
                raise ManagementError(LEGACY_USERS_UNAVAILABLE)

        async def read() -> LegacyUsersView:
            repository = self.composition_root.get(cast(type[LegacyUsersRepository], LegacyUsersRepository))
            return await repository.legacy_users(self._private_installation_context(LEGACY_USERS_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def camera_inventory_scope(self) -> CameraInventoryScope | None:
        try:
            return CameraInventoryScope.open(
                self._private_installation_context(CAMERA_INVENTORY_UNAVAILABLE), self.get_session_hash(),
            )
        except ManagementError:
            return None

    @_entry_operation
    async def async_connected_camera_inventory(self, binding: str, user_allowed: Callable[[], bool]) -> list[CameraFamily]:
        scope = self.camera_inventory_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.camera_inventory_scope() != scope:
                raise ManagementError(CAMERA_INVENTORY_UNAVAILABLE)

        async def read() -> list[CameraFamily]:
            repository = self.composition_root.get(cast(type[CameraInventoryRepository], CameraInventoryRepository))
            context = self._private_installation_context(CAMERA_INVENTORY_UNAVAILABLE)
            return await repository.connected_camera_inventory(context, scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def _registered_smart_locks(self) -> tuple[SmartLockTarget, ...]:
        registry = dr.async_get(self.hass)
        entry_id = self.config_entry.entry_id
        records = physical_inventory(self.data, self.installation_id)
        return tuple(target for target in smart_lock_targets(entry_id, self.installation_id, records)
                     if (device := registry.async_get_device_by_identifier((DOMAIN, target.reference), entry_id))
                     is not None and not device.disabled)

    @callback
    def smart_lock_status_scope(self) -> SmartLockStatusScope | None:
        try:
            context = self._private_installation_context(SMART_LOCK_STATUS_UNAVAILABLE)
            return SmartLockStatusScope.open(context, self.get_session_hash(), self._registered_smart_locks())
        except ManagementError:
            return None

    @_entry_operation
    async def async_smart_lock_status(self, binding: str, user_allowed: Callable[[], bool]) -> list[SmartLockStatus]:
        scope = self.smart_lock_status_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(SMART_LOCK_STATUS_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.smart_lock_status_scope() != scope:
                raise ManagementError(SMART_LOCK_STATUS_UNAVAILABLE)

        async def read() -> list[SmartLockStatus]:
            repository = self.composition_root.get(cast(type[SmartLockStatusRepository], SmartLockStatusRepository))
            return await repository.smart_lock_status(self._private_installation_context(SMART_LOCK_STATUS_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def smart_lock_settings_scope(self) -> SmartLockSettingsScope | None:
        try:
            context = self._private_installation_context(SMART_LOCK_SETTINGS_UNAVAILABLE)
            raw_locks = sum(row.get("type") == "DR" for row in inventory_rows(self.data, self.installation_id))
            return SmartLockSettingsScope.open(context, self.get_session_hash(), self._registered_smart_locks(), raw_locks == 1)
        except ManagementError:
            return None

    @_entry_operation
    async def async_smart_lock_settings(
        self, binding: str, reference: str, actor: str, user_allowed: Callable[[], bool], *,
        prepare: bool = False, prepare_autolock: bool = False, update: tuple[str, SmartLockChange] | None = None,
    ) -> tuple[SmartLockSettings, SmartLockSettingsReview | None, bool | None]:
        scope = self.smart_lock_settings_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)
        scope.target(reference)

        def guard() -> None:
            if not user_allowed() or self.smart_lock_settings_scope() != scope:
                raise ManagementError(SMART_LOCK_SETTINGS_UNAVAILABLE)

        async def read_or_change() -> tuple[SmartLockSettings, SmartLockSettingsReview | None, bool | None]:
            repository = self.composition_root.get(cast(type[SmartLockSettingsRepository], SmartLockSettingsRepository))
            context = self._private_installation_context(SMART_LOCK_SETTINGS_UNAVAILABLE)
            if update is None:
                self._smart_lock_settings_review = None
                snapshot = await repository.smart_lock_settings(
                    context, scope, reference, guard, include_calibration=prepare_autolock and scope.unique_installation_lock,
                )
                settings = snapshot.settings
                if prepare and context.panel in PARTITION_PANELS and valid_assistant_time(settings["hold_back_latch_time"]):
                    prepared_review = SmartLockSettingsReview(
                        token_hex(16), scope, reference, actor, lock_settings_baseline(settings), monotonic() + 300,
                        calibration_type=snapshot.calibration_type if snapshot.autolock_available(scope) else None,
                    )
                    self._smart_lock_settings_review = prepared_review
                    return settings, prepared_review, None
                return settings, None, None
            review = self._smart_lock_settings_review
            if review is None:
                raise ManagementError(SMART_LOCK_REVIEW_EXPIRED)
            token, change = update
            review.require(scope, reference, actor, token, monotonic())
            if isinstance(change, SmartLockAutolockChange) and review.calibration_type is None:
                raise ManagementError(SMART_LOCK_REVIEW_EXPIRED)
            self._smart_lock_settings_review = None

            def require_current_review() -> None:
                guard()
                if monotonic() >= review.deadline:
                    raise ManagementError(SMART_LOCK_REVIEW_EXPIRED)

            settings, changed = await repository.change_smart_lock_settings(context, review, change, require_current_review)
            return settings, None, changed

        return await self._async_read_private_installation(guard, read_or_change)

    @callback
    def sensor_suspensions_scope(self) -> SensorSuspensionsScope | None:
        try:
            context = self._private_installation_context(SENSOR_SUSPENSIONS_UNAVAILABLE)
            registry = dr.async_get(self.hass)
            entry = self.config_entry.entry_id
            records = physical_inventory(self.data, self.installation_id)
            targets = tuple(target for target in suspension_targets(entry, self.installation_id, records)
                            if (device := registry.async_get_device_by_identifier((DOMAIN, target.reference), entry))
                            is not None and not device.disabled)
            return SensorSuspensionsScope.open(context, self.get_session_hash(), targets)
        except ManagementError:
            return None

    @_entry_operation
    async def async_sensor_suspensions(
        self, binding: str, reference: str | None, user_allowed: Callable[[], bool],
    ) -> SensorSuspensions:
        scope = self.sensor_suspensions_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)
        target = scope.target(reference)

        def guard() -> None:
            if not user_allowed() or self.sensor_suspensions_scope() != scope:
                raise ManagementError(SENSOR_SUSPENSIONS_UNAVAILABLE)

        async def read() -> SensorSuspensions:
            repository = self.composition_root.get(cast(type[SensorSuspensionsRepository], SensorSuspensionsRepository))
            context = self._private_installation_context(SENSOR_SUSPENSIONS_UNAVAILABLE)
            return await repository.sensor_suspensions(context, scope, target, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def system_information_scope(self) -> SystemInformationScope | None:
        try:
            context = self._private_installation_context(SYSTEM_INFORMATION_UNAVAILABLE)
            return SystemInformationScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @callback
    def comfort_scope(self) -> ComfortScope | None:
        try:
            context = self._private_installation_context(COMFORT_UNAVAILABLE)
            return ComfortScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @callback
    def maintenance_history_scope(self) -> MaintenanceHistoryScope | None:
        try:
            context = self._private_installation_context(MAINTENANCE_HISTORY_UNAVAILABLE)
            return MaintenanceHistoryScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @callback
    def svk_sound_scope(self) -> SvkSoundScope | None:
        try:
            context = self._private_installation_context(SVK_SOUND_UNAVAILABLE)
            registry = dr.async_get(self.hass)
            entry_id = self.config_entry.entry_id
            targets = tuple(target for target in svk_sound_targets(entry_id, self.installation_id, self.data)
                            if (device := registry.async_get_device_by_identifier((DOMAIN, target.reference), entry_id))
                            is not None and not device.disabled)
            return SvkSoundScope.open(context, self.get_session_hash(), targets)
        except ManagementError:
            return None

    @callback
    def reader_quick_locking_scope(self) -> ReaderQuickLockingScope | None:
        try:
            context = self._private_installation_context(QUICK_LOCKING_UNAVAILABLE)
            entry = self.config_entry.entry_id
            inventory = physical_inventory(self.data, self.installation_id)
            registry = dr.async_get(self.hass)
            targets = tuple(target for target in quick_locking_targets(entry, self.installation_id, inventory)
                            if (device := registry.async_get_device_by_identifier((DOMAIN, target.reference), entry))
                            is not None and not device.disabled)
            return ReaderQuickLockingScope.open(context, self.get_session_hash(), targets)
        except ManagementError:
            return None

    @_entry_operation
    async def async_reader_quick_locking(
        self, binding: str, actor: str, user_allowed: Callable[[], bool], *,
        prepare: bool = False, update: tuple[str, bool] | None = None,
    ) -> tuple[ReaderQuickLocking, str | None, bool | None]:
        scope = self.reader_quick_locking_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(QUICK_LOCKING_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.reader_quick_locking_scope() != scope:
                raise ManagementError(QUICK_LOCKING_UNAVAILABLE)

        async def read_or_change() -> tuple[QuickLockingSnapshot, bool | None]:
            context = self._private_installation_context(QUICK_LOCKING_UNAVAILABLE)
            repository = self.composition_root.get(cast(type[ReaderQuickLockingRepository], ReaderQuickLockingRepository))
            if update is None:
                self._reader_quick_locking_review = None
                return await repository.reader_quick_locking(context, scope, guard), None
            review = self._reader_quick_locking_review
            if review is None:
                raise ManagementError(QUICK_LOCKING_EXPIRED)
            token, enabled = update
            review.require(scope, actor, token, monotonic())
            self._reader_quick_locking_review = None

            def require_current_review() -> None:
                guard()
                if monotonic() >= review.deadline:
                    raise ManagementError(QUICK_LOCKING_EXPIRED)

            return await repository.change_reader_quick_locking(context, review, enabled, require_current_review)

        snapshot, changed = await self._async_read_private_installation(guard, read_or_change)
        token = token_hex(16) if prepare and snapshot.settings else None
        if token is not None:
            self._reader_quick_locking_review = QuickLockingReview(token, scope, actor, snapshot.settings, monotonic() + 300)
        return snapshot.reading, token, changed

    @callback
    def doorbell_scope(self) -> DoorbellScope | None:
        try:
            context = self._private_installation_context(DOORBELL_UNAVAILABLE)
            if "508" not in context.services:
                return None
            registry = dr.async_get(self.hass)
            entry_id = self.config_entry.entry_id

            def enabled(reference: str) -> bool:
                device = registry.async_get_device_by_identifier((DOMAIN, reference), entry_id)
                return device is not None and not device.disabled

            readers = tuple(reference for reference in doorbell_readers(entry_id, self.installation_id, self.data) if enabled(reference))
            if not readers:
                return None
            keypads = tuple(target for target in svk_sound_targets(entry_id, self.installation_id, self.data) if enabled(target.reference))
            return DoorbellScope.open(context, self.get_session_hash(), readers, keypads)
        except ManagementError:
            return None

    @_entry_operation
    async def async_doorbell_routing(self, binding: str, user_allowed: Callable[[], bool]) -> DoorbellRouting:
        scope = self.doorbell_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(DOORBELL_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.doorbell_scope() != scope:
                raise ManagementError(DOORBELL_UNAVAILABLE)

        async def read() -> DoorbellRouting:
            repository = self.composition_root.get(cast(type[DoorbellRoutingRepository], DoorbellRoutingRepository))
            return await repository.doorbell_routing(self._private_installation_context(DOORBELL_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @_entry_operation
    async def async_svk_sound_levels(
        self, binding: str, reference: str, actor: str, user_allowed: Callable[[], bool],
        update: tuple[str, SvkSoundSettings] | None = None,
    ) -> tuple[SvkSoundLevels, str | None, bool | None]:
        scope = self.svk_sound_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(SVK_SOUND_UNAVAILABLE)
        scope.target(reference)

        def guard() -> None:
            if not user_allowed() or self.svk_sound_scope() != scope:
                raise ManagementError(SVK_SOUND_UNAVAILABLE)

        async def execute() -> tuple[SvkSoundSnapshot, bool | None]:
            repository = self.composition_root.get(cast(type[SvkSoundRepository], SvkSoundRepository))
            context = self._private_installation_context(SVK_SOUND_UNAVAILABLE)
            if update is None:
                self._svk_sound_review = None
                return await repository.svk_sound_levels(context, scope, reference, guard), None
            review = self._svk_sound_review
            if review is None:
                raise ManagementError(SVK_SOUND_EXPIRED)
            token, desired = update
            review.require(scope, reference, actor, token, monotonic())
            self._svk_sound_review = None

            def require_current_review() -> None:
                guard()
                if monotonic() >= review.deadline:
                    raise ManagementError(SVK_SOUND_EXPIRED)

            return await repository.change_svk_sound(context, review, desired, require_current_review)

        snapshot, changed = await self._async_read_private_installation(guard, execute)
        token = token_hex(16) if snapshot.editable else None
        if token is not None:
            self._svk_sound_review = SvkSoundReview(token, scope, reference, actor, snapshot.fingerprint(), monotonic() + 300)
        return snapshot.levels, token, changed

    @callback
    def conectame_status_scope(self) -> ConectameStatusScope | None:
        try:
            context = self._private_installation_context(CONECTAME_STATUS_UNAVAILABLE)
            return ConectameStatusScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @_entry_operation
    async def async_conectame_status(self, binding: str, user_allowed: Callable[[], bool]) -> ConectameStatus:
        scope = self.conectame_status_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(CONECTAME_STATUS_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.conectame_status_scope() != scope:
                raise ManagementError(CONECTAME_STATUS_UNAVAILABLE)

        async def read() -> ConectameStatus:
            repository = self.composition_root.get(cast(type[ConectameStatusRepository], ConectameStatusRepository))
            return await repository.conectame_status(self._private_installation_context(CONECTAME_STATUS_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def panel_exceptions_scope(self) -> str | None:
        try:
            context = self._private_installation_context(PANEL_EXCEPTIONS_UNAVAILABLE)
        except ManagementError:
            return None
        return panel_exceptions_scope(context, self.get_session_hash())

    @callback
    def read_panel_exceptions(self, binding: str, user_allowed: Callable[[], bool]) -> PanelExceptionsView:
        scope = self.panel_exceptions_scope()
        if scope is None or scope != binding or not user_allowed():
            raise ManagementError(PANEL_EXCEPTIONS_UNAVAILABLE)
        interval = self.update_interval or timedelta(minutes=DEFAULT_SCAN_INTERVAL)
        return panel_exceptions_view((self.data or {}).get(PANEL_EXCEPTIONS_RECEIPT), scope,
                                     time.time(), interval.total_seconds() + 60)

    @callback
    def management_panel_power(self) -> dict[str, str | float]:
        try:
            context = self._private_installation_context(POWER_UNAVAILABLE)
        except ManagementError:
            return {}
        scope = panel_power_scope(context, self.get_session_hash())
        interval = self.update_interval or timedelta(minutes=DEFAULT_SCAN_INTERVAL)
        return panel_power_view((self.data or {}).get("panel_power_receipt"), scope,
                                time.time(), interval.total_seconds() + 60)

    @callback
    def wifi_signal_scope(self) -> WifiSignalScope | None:
        try:
            context = self._private_installation_context(WIFI_SIGNAL_UNAVAILABLE)
            scope = WifiSignalScope.open(context, self.get_session_hash(), self.wifi_form_generation())
        except ManagementError:
            return None
        receipt = (self.data or {}).get("panel_wifi_receipt")
        interval = self.update_interval or timedelta(minutes=DEFAULT_SCAN_INTERVAL)
        if isinstance(receipt, WifiConnectionReceipt) and receipt.admits(scope, time.time(), interval.total_seconds() + 60):
            return scope
        return None

    @_entry_operation
    async def async_wifi_signal(self, binding: str, user_allowed: Callable[[], bool]) -> WifiSignal:
        scope = self.wifi_signal_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(WIFI_SIGNAL_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.wifi_signal_scope() != scope:
                raise ManagementError(WIFI_SIGNAL_UNAVAILABLE)

        async def read() -> WifiSignal:
            repository = self.composition_root.get(cast(type[WifiSignalRepository], WifiSignalRepository))
            context = self._private_installation_context(WIFI_SIGNAL_UNAVAILABLE)
            return await repository.wifi_signal(context, scope, guard)

        return await self._async_read_private_installation(guard, read)

    @_entry_operation
    async def async_system_information(self, binding: str, user_allowed: Callable[[], bool]) -> SystemInformation:
        scope = self.system_information_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(SYSTEM_INFORMATION_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.system_information_scope() != scope:
                raise ManagementError(SYSTEM_INFORMATION_UNAVAILABLE)

        async def read() -> SystemInformation:
            repository = self.composition_root.get(cast(type[SystemInformationRepository], SystemInformationRepository))
            return await repository.system_information(self._private_installation_context(SYSTEM_INFORMATION_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @_entry_operation
    async def async_comfort_observation(self, binding: str, user_allowed: Callable[[], bool]) -> ComfortObservation:
        scope = self.comfort_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(COMFORT_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.comfort_scope() != scope:
                raise ManagementError(COMFORT_UNAVAILABLE)

        async def read() -> ComfortObservation:
            repository = self.composition_root.get(cast(type[ComfortRepository], ComfortRepository))
            return await repository.comfort_observation(self._private_installation_context(COMFORT_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @_entry_operation
    async def async_comfort_thresholds(
        self, binding: str, target: str, actor: str, user_allowed: Callable[[], bool],
        update: tuple[str, ComfortThresholds] | None = None,
    ) -> tuple[ComfortThresholds, str | None, bool | None]:
        scope = self.comfort_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(COMFORT_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.comfort_scope() != scope:
                raise ManagementError(COMFORT_UNAVAILABLE)

        async def execute() -> tuple[ComfortThresholds, str | None, bool | None]:
            repository = self.composition_root.get(cast(type[ComfortRepository], ComfortRepository))
            context = self._private_installation_context(COMFORT_UNAVAILABLE)
            if update is None:
                self._comfort_threshold_review = None
                current = await repository.comfort_threshold_settings(context, scope, target, guard)
                guard()
                token = token_hex(16)
                self._comfort_threshold_review = ComfortThresholdReview(token, scope, target, actor, current, monotonic() + 300)
                return current, token, None
            review = getattr(self, "_comfort_threshold_review", None)
            if review is None:
                raise ComfortThresholdReviewConflict(COMFORT_REVIEW_EXPIRED)
            token, desired = update
            review.require(scope, target, actor, token, monotonic())
            self._comfort_threshold_review = None
            observed, changed = await repository.change_comfort_thresholds(context, review, desired, guard)
            return observed, None, changed

        return await self._async_read_private_installation(guard, execute)

    @_entry_operation
    async def async_maintenance_history(self, binding: str, user_allowed: Callable[[], bool]) -> MaintenanceHistory:
        scope = self.maintenance_history_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(MAINTENANCE_HISTORY_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.maintenance_history_scope() != scope:
                raise ManagementError(MAINTENANCE_HISTORY_UNAVAILABLE)

        async def read() -> MaintenanceHistory:
            repository = self.composition_root.get(cast(type[MaintenanceHistoryRepository], MaintenanceHistoryRepository))
            context = self._private_installation_context(MAINTENANCE_HISTORY_UNAVAILABLE)
            return await repository.maintenance_history(context, scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def installation_alias_scope(self) -> InstallationAliasScope | None:
        try:
            return InstallationAliasScope.open(
                self._private_installation_context(INSTALLATION_ALIAS_UNAVAILABLE), self.get_session_hash(),
            )
        except ManagementError:
            return None

    @_entry_operation
    async def async_installation_alias(
        self, binding: str, actor: str, user_allowed: Callable[[], bool], update: tuple[str, str] | None = None,
    ) -> tuple[str | None, str, bool | None]:
        scope = self.installation_alias_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.installation_alias_scope() != scope:
                raise ManagementError(INSTALLATION_ALIAS_UNAVAILABLE)

        async def execute() -> tuple[str | None, bool | None]:
            repository = self.composition_root.get(cast(type[InstallationAliasRepository], InstallationAliasRepository))
            context = self._private_installation_context(INSTALLATION_ALIAS_UNAVAILABLE)
            if update is None:
                self._installation_alias_review = None
                return await repository.read_installation_alias(context, scope, guard), None
            review = getattr(self, "_installation_alias_review", None)
            if review is None:
                raise ManagementError(INSTALLATION_ALIAS_EXPIRED)
            reference, alias = update
            review.require(scope, actor, reference, monotonic())
            self._installation_alias_review = None

            def require_current_review() -> None:
                guard()
                if monotonic() >= review.deadline:
                    raise ManagementError(INSTALLATION_ALIAS_EXPIRED)

            return await repository.change_installation_alias(context, review, alias, require_current_review)

        alias, changed = await self._async_read_private_installation(guard, execute)
        reference = token_hex(16)
        self._installation_alias_review = InstallationAliasReview(reference, scope, actor, installation_alias_baseline(alias), monotonic() + 300)
        return alias, reference, changed

    @callback
    def contact_language_scope(self) -> ContactLanguageScope | None:
        try:
            return ContactLanguageScope.open(
                self._private_installation_context(CONTACT_LANGUAGE_UNAVAILABLE), self.get_session_hash(),
            )
        except ManagementError:
            return None

    @_entry_operation
    async def async_contact_language(
        self, binding: str, actor: str, user_allowed: Callable[[], bool], update: tuple[str, str] | None = None,
    ) -> tuple[ContactCommunications, str | None, bool | None]:
        """Use a single-use HA actor review and one serialized provider dialogue."""
        scope = self.contact_language_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.contact_language_scope() != scope:
                raise ManagementError(CONTACT_LANGUAGE_UNAVAILABLE)

        async def execute() -> tuple[ContactCommunications, bool | None]:
            repository = self.composition_root.get(cast(type[ContactLanguageRepository], ContactLanguageRepository))
            context = self._private_installation_context(CONTACT_LANGUAGE_UNAVAILABLE)
            if update is None:
                self._contact_language_review = None
                return await repository.contact_languages(context, scope, guard), None
            review = getattr(self, "_contact_language_review", None)
            if review is None:
                raise ManagementError(CONTACT_LANGUAGE_EXPIRED)
            reference, choice = update
            review.require(scope, actor, reference, monotonic())
            self._contact_language_review = None

            def require_current_review() -> None:
                guard()
                if monotonic() >= review.deadline:
                    raise ManagementError(CONTACT_LANGUAGE_EXPIRED)

            return await repository.change_contact_language(context, review, choice, require_current_review)

        snapshot, changed = await self._async_read_private_installation(guard, execute)
        if snapshot.language is None or snapshot.language.current is None:
            return snapshot, None, changed
        reference = token_hex(16)
        self._contact_language_review = ContactLanguageReview(reference, scope, actor, snapshot.language.baseline(), monotonic() + 300)
        return snapshot, reference, changed

    @callback
    def action_plan_scope(self) -> ActionPlanScope | None:
        try:
            return ActionPlanScope.open(self._private_installation_context(ACTION_PLAN_UNAVAILABLE), self.get_session_hash())
        except ManagementError:
            return None

    @_entry_operation
    async def async_read_action_plan_overview(self, binding: str, user_allowed: Callable[[], bool]) -> ActionPlanOverview:
        """Recheck private installation authority around one paced plan read."""
        scope = self.action_plan_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(ACTION_PLAN_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.action_plan_scope() != scope:
                raise ManagementError(ACTION_PLAN_UNAVAILABLE)

        async def read() -> ActionPlanOverview:
            repository = self.composition_root.get(cast(type[ActionPlanRepository], ActionPlanRepository))
            return await repository.action_plan_overview(self._private_installation_context(ACTION_PLAN_UNAVAILABLE), scope, guard)

        return await self._async_read_private_installation(guard, read)

    @callback
    def long_term_schedule_scope(self) -> LongTermScheduleScope | None:
        try:
            return LongTermScheduleScope.open(
                self._private_installation_context(LONG_TERM_SCHEDULE_UNAVAILABLE), self.get_session_hash(),
            )
        except ManagementError:
            return None

    @_entry_operation
    async def async_read_long_term_schedule(self, binding: str, user_allowed: Callable[[], bool]) -> LongTermPeriod | None:
        """Check live authority around one private schedule-only read."""
        scope = self.long_term_schedule_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.long_term_schedule_scope() != scope:
                raise ManagementError(LONG_TERM_SCHEDULE_UNAVAILABLE)

        async def read() -> LongTermPeriod | None:
            repository = self.composition_root.get(cast(type[LongTermScheduleRepository], LongTermScheduleRepository))
            return await repository.long_term_schedule(
                self._private_installation_context(LONG_TERM_SCHEDULE_UNAVAILABLE), scope, guard,
            )

        return await self._async_read_private_installation(guard, read)

    @callback
    def contract_access(self) -> ContractAccess | None:
        try:
            access = ContractAccess.open(self._private_installation_context(CONTRACT_UNAVAILABLE), self.get_session_hash())
        except ManagementError:
            access = None
        dialogue = self.__dict__.get("_contract_dialogue")
        if dialogue is not None and dialogue.request.scope.access != access:
            self._end_contract_dialogue(dialogue)
        return access

    @callback
    def _end_contract_dialogue(self, dialogue: ContractDialogue | None = None) -> None:
        current = self.__dict__.get("_contract_dialogue")
        if current is None or dialogue is not None and current is not dialogue:
            return
        del self._contract_dialogue
        self._contract_expiry_timer.cancel()
        del self._contract_expiry_timer
        current.close()

    @_entry_operation
    async def async_contract_document(
        self, binding: str, actor: str, user_allowed: Callable[[], bool], *,
        command: str = "read", reference: str | None = None, value: str | None = None,
    ) -> bytes | ContractVerificationView | None:
        access = self.contract_access()
        if access is None or access.binding != binding or not user_allowed():
            raise ManagementError(CONTRACT_UNAVAILABLE)
        dialogue: ContractDialogue | None = self.__dict__.get("_contract_dialogue")
        if dialogue is not None and dialogue.actor != actor:
            raise ManagementError(CONTRACT_UNAVAILABLE)
        if command == "cancel":
            if dialogue is not None and dialogue.reference == reference:
                self._end_contract_dialogue(dialogue)
            return None
        if self._get_operation_state().lock.locked():
            raise ManagementError(CONTRACT_UNAVAILABLE)
        if command == "read":
            self._end_contract_dialogue(dialogue)
            dialogue = self._contract_dialogue = ContractDialogue(access, actor, self.hass.loop.time)
            self._contract_expiry_timer = self.hass.loop.call_at(
                dialogue.request.scope.deadline, self._end_contract_dialogue, dialogue,
            )
        elif dialogue is None or dialogue.reference != reference:
            raise ManagementError(CONTRACT_UNAVAILABLE)
        active = dialogue

        def guard() -> None:
            if (not user_allowed() or self.contract_access() != access
                    or self.__dict__.get("_contract_dialogue") is not active):
                raise ManagementError(CONTRACT_UNAVAILABLE)
            active.require_live()

        async def read() -> bytes | ContractVerificationView | None:
            repository = self.composition_root.get(cast(type[ContractRepository], ContractRepository))
            context = self._private_installation_context(CONTRACT_UNAVAILABLE)
            return await active.execute(command, value, context, repository, guard)

        try:
            result = await self._async_read_private_installation(guard, read)
        except BaseException:
            self._end_contract_dialogue(dialogue)
            raise
        if not isinstance(result, dict):
            self._end_contract_dialogue(dialogue)
        return result

    @callback
    def invoice_scope(self) -> InvoiceScope | None:
        try:
            scope = InvoiceScope.open(self._private_installation_context(INVOICES_UNAVAILABLE), self.get_session_hash())
        except ManagementError:
            scope = None
        selections = self.__dict__.get("_invoice_selections")
        if selections is not None:
            selections.synchronize(scope)
        return scope

    def _require_invoice_scope(self, binding: str) -> InvoiceScope:
        scope = self.invoice_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(INVOICES_UNAVAILABLE)
        return scope

    @_entry_operation
    async def async_read_invoices(self, binding: str, actor: str, user_allowed: Callable[[], bool]) -> InvoiceList:
        scope = self._require_invoice_scope(binding)

        def guard() -> None:
            if not user_allowed() or self.invoice_scope() != scope:
                raise ManagementError(INVOICES_UNAVAILABLE)

        async def read() -> tuple[list[Invoice], int]:
            repository = self.composition_root.get(cast(type[InvoiceRepository], InvoiceRepository))
            return await repository.invoices(self._private_installation_context(INVOICES_UNAVAILABLE), scope, guard)

        invoices, omitted = await self._async_read_private_installation(guard, read)
        selections = self.__dict__.get("_invoice_selections")
        if selections is None:
            selections = self._invoice_selections = InvoiceSelections()
        result = selections.publish(scope, actor, invoices, omitted, now=self.hass.loop.time())
        self._expire_invoice_selections()
        return result

    @_entry_operation
    async def async_read_invoice_document(
        self, binding: str, actor: str, reference: str, user_allowed: Callable[[], bool],
    ) -> bytes:
        scope = self._require_invoice_scope(binding)
        selections = self.__dict__.get("_invoice_selections")
        if selections is None:
            raise ManagementError(INVOICES_UNAVAILABLE)
        target = selections.require(scope, actor, reference, now=self.hass.loop.time())

        def guard() -> None:
            if not user_allowed() or self.invoice_scope() != scope:
                raise ManagementError(INVOICES_UNAVAILABLE)
            selections.require(scope, actor, reference, now=self.hass.loop.time())

        async def read() -> bytes:
            repository = self.composition_root.get(cast(type[InvoiceRepository], InvoiceRepository))
            return await repository.invoice_document(
                self._private_installation_context(INVOICES_UNAVAILABLE), scope, target, guard,
            )

        return await self._async_read_private_installation(guard, read)

    @callback
    def _expire_invoice_selections(self) -> None:
        if timer := self.__dict__.pop("_invoice_expiry_timer", None):
            timer.cancel()
        deadline = self._invoice_selections.expire(self.hass.loop.time())
        if deadline is not None:
            self._invoice_expiry_timer = self.hass.loop.call_at(deadline, self._expire_invoice_selections)

    def incident_history_scope(self) -> IncidentHistoryScope | None:
        try:
            scope = IncidentHistoryScope.open(
                self._private_installation_context(INCIDENT_HISTORY_UNAVAILABLE), self.get_session_hash(),
            )
        except ManagementError:
            scope = None
        selections = self.__dict__.get("_incident_selections")
        if selections is not None:
            selections.synchronize(scope)
        return scope

    @_entry_operation
    async def async_read_incident_history(self, binding: str, actor: str, user_allowed: Callable[[], bool]) -> IncidentHistoryView:
        """Return one transient roster after rechecking permissions around the read."""
        scope = self.incident_history_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)

        def guard() -> None:
            if not user_allowed() or self.incident_history_scope() != scope:
                raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)

        async def read() -> IncidentHistoryObservation:
            repository = self.composition_root.get(cast(type[IncidentHistoryRepository], IncidentHistoryRepository))
            return await repository.incident_history(self._private_installation_context(INCIDENT_HISTORY_UNAVAILABLE), scope, guard)

        observation = await self._async_read_private_installation(guard, read)
        selections = self._incident_selection_state()
        view = selections.publish(scope, actor, observation, now=self.hass.loop.time())
        self._expire_incident_selections()
        return view

    @_entry_operation
    async def async_read_incident_detail(
        self, binding: str, actor: str, reference: str, user_allowed: Callable[[], bool],
    ) -> IncidentDetailView:
        scope = self.incident_history_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        selections = self._incident_selection_state()

        def guard() -> None:
            if not user_allowed() or self.incident_history_scope() != scope:
                raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
            selections.require(scope, actor, reference, now=self.hass.loop.time())

        async def read() -> IncidentDetailObservation:
            number = selections.require(scope, actor, reference, now=self.hass.loop.time())
            repository = self.composition_root.get(cast(type[IncidentHistoryRepository], IncidentHistoryRepository))
            return await repository.incident_detail(
                self._private_installation_context(INCIDENT_HISTORY_UNAVAILABLE), scope, number, guard,
            )

        detail = await self._async_read_private_installation(guard, read)
        return selections.publish_detail(scope, actor, reference, detail, now=self.hass.loop.time())

    @_entry_operation
    async def async_read_incident_images(
        self, binding: str, actor: str, incident: str, photo: str, user_allowed: Callable[[], bool],
        *, include_detections: bool = False,
    ) -> IncidentGallery:
        scope = self.incident_history_scope()
        if scope is None or scope.binding != binding or include_detections and not scope.allows_detections:
            raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
        selections = self._incident_selection_state()

        def guard() -> None:
            current = self.incident_history_scope()
            if not user_allowed() or current is None or current != scope or include_detections and not current.allows_detections:
                raise ManagementError(INCIDENT_HISTORY_UNAVAILABLE)
            selections.require_photo(scope, actor, incident, photo, now=self.hass.loop.time())

        async def read() -> IncidentGallery:
            media_id = selections.require_photo(scope, actor, incident, photo, now=self.hass.loop.time())
            repository = self.composition_root.get(cast(type[IncidentHistoryRepository], IncidentHistoryRepository))
            return await repository.incident_images(
                self._private_installation_context(INCIDENT_HISTORY_UNAVAILABLE), scope, media_id, guard,
                include_detections=include_detections,
            )

        return await self._async_read_private_installation(guard, read)

    @_entry_operation
    async def async_download_incident_occupancy_report(
        self, binding: str, actor: str, incident: str, reference: str, user_allowed: Callable[[], bool],
    ) -> bytes:
        scope = self.incident_history_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(OCCUPANCY_REPORT_UNAVAILABLE)
        selections = self._incident_selection_state()

        def guard() -> None:
            if not user_allowed() or self.incident_history_scope() != scope:
                raise ManagementError(OCCUPANCY_REPORT_UNAVAILABLE)
            selections.require_report(scope, actor, incident, reference, now=self.hass.loop.time())

        async def download() -> bytes:
            report = selections.require_report(scope, actor, incident, reference, now=self.hass.loop.time())
            repository = self.composition_root.get(cast(type[IncidentHistoryRepository], IncidentHistoryRepository))
            return await repository.incident_occupancy_report(
                self._private_installation_context(OCCUPANCY_REPORT_UNAVAILABLE), scope, report, guard,
            )

        return await self._async_read_private_installation(guard, download)

    @callback
    def _incident_selection_state(self) -> IncidentSelections:
        selections = self.__dict__.get("_incident_selections")
        if selections is None:
            selections = self._incident_selections = IncidentSelections()
        return selections

    @callback
    def _expire_incident_selections(self) -> None:
        if timer := self.__dict__.pop("_incident_expiry_timer", None):
            timer.cancel()
        deadline = self._incident_selection_state().expire(self.hass.loop.time())
        if deadline is not None:
            self._incident_expiry_timer = self.hass.loop.call_at(deadline, self._expire_incident_selections)

    async def _async_read_private_installation(self, guard: Callable[[], None], read: Callable[[], Awaitable[_T]]) -> _T:
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            guard()
            result = await read()
            async with state.publication_lock:
                guard()
        return result

    @callback
    def keyring_form_context(self, *, rename: bool = False) -> ManagementContext:
        """Resolve the private inventory or the narrower alias-edit grant."""
        unavailable = "Private key configuration is unavailable" if rename else "Private key inventory is unavailable"
        context = self._private_owner_context(unavailable)
        action = ManagementAction.RENAME_KEY if rename else ManagementAction.LIST_KEYRING
        if not context.supports(action, None):
            raise ManagementError(unavailable)
        return context

    @callback
    def key_activation_context(self) -> tuple[ManagementContext, bool]:
        unavailable = "Private key activation is unavailable"
        context = self._private_owner_context(unavailable)
        rollout = key_activation_policy.key_activation_followup(context)
        if rollout is None:
            raise ManagementError(unavailable)
        return context, rollout

    @callback
    def publish_key_edit_devices(self, activation: frozenset[str], assignment: frozenset[str],
                                 activity: frozenset[str] = frozenset(), tracking: frozenset[str] = frozenset(), *,
                                 rename: frozenset[str] = frozenset()) -> None:
        token = self.get_session_hash()
        binding = hashlib.sha256(token.encode()).digest() if isinstance(token, str) and token else None
        self._key_edit_devices = (binding, time.monotonic() + 300,
                                  {"activation": activation, "assignment": assignment, "activity": activity,
                                   "tracking": tracking, "rename": rename})

    @callback
    def key_rename_device_available(self, device_id: object) -> bool:
        return self._key_edit_device_available(device_id, "rename")

    @callback
    def key_activation_device_available(self, device_id: object) -> bool:
        return self._key_edit_device_available(device_id, "activation")

    @callback
    def key_assignment_device_available(self, device_id: object) -> bool:
        return self._key_edit_device_available(device_id, "assignment")

    @callback
    def key_activity_device_available(self, device_id: object) -> bool:
        return self._key_edit_device_available(device_id, "activity")

    @callback
    def key_tracking_device_available(self, device_id: object) -> bool:
        return self._key_edit_device_available(device_id, "tracking")

    @callback
    def key_tracking_context(self) -> tuple[ManagementContext, bool]:
        unavailable = "The private key tracking change is unavailable"
        context = self._private_owner_context(unavailable)
        rollout = key_tracking_policy.key_tracking_followup(context)
        if rollout is None:
            raise ManagementError(unavailable)
        return context, rollout

    @callback
    def _key_activity_context(self) -> ManagementContext:
        unavailable = "The private key activity page is unavailable"
        context = self._private_owner_context(unavailable)
        if not key_activity_available(context):
            raise ManagementError(unavailable)
        return context

    @callback
    def key_activity_view(self) -> str | None:
        """Provide only a local display scope marker, independent of next-page cursors."""
        try:
            scope = KeyActivationScope.open(self._key_activity_context(), self.get_session_hash(), False, now=time.monotonic())
        except ManagementError:
            return None
        return hashlib.sha256(f"key-activity-view:{scope.binding}".encode()).hexdigest()

    def _key_edit_device_available(self, device_id: object, action: str) -> bool:
        if not isinstance(device_id, str):
            return False
        try:
            if action == "activity":
                self._key_activity_context()
            elif action == "tracking":
                self.key_tracking_context()
            elif action == "rename":
                self.keyring_form_context(rename=True)
            else:
                self.key_activation_context()
        except ManagementError:
            return False
        record = self.__dict__.get("_key_edit_devices")
        token = self.get_session_hash()
        return bool(record is not None and isinstance(token, str) and token
                    and hashlib.sha256(token.encode()).digest() == record[0]
                    and time.monotonic() < record[1] and device_id in record[2][action])

    @callback
    def open_key_activation_scope(self) -> KeyActivationScope:
        context, rollout = self.key_activation_context()
        return self._open_key_edit_scope(context, rollout, tracking=False)

    @callback
    def open_key_tracking_scope(self) -> KeyActivationScope:
        context, rollout = self.key_tracking_context()
        return self._open_key_edit_scope(context, rollout, tracking=True)

    def _open_key_edit_scope(self, context: ManagementContext, rollout: bool, *, tracking: bool) -> KeyActivationScope:
        token = self.get_session_hash()
        now = time.monotonic()
        previous = self.__dict__.get("_key_activation_scope")
        if previous is not None:
            try:
                previous.require_context(context, token)
                previous.require_time(now)
            except ManagementError:
                pass
            else:
                raise ManagementError("Close the existing private key review")
        scope = KeyActivationScope.open(context, token, rollout, now=now)
        self._key_activation_scope = scope
        self._key_scope_tracking = tracking
        return scope

    @callback
    def release_key_activation_scope(self, scope: KeyActivationScope) -> None:
        if self.__dict__.get("_key_activation_scope") is scope:
            self.__dict__.pop("_key_activation_scope", None)
            self.__dict__.pop("_key_scope_tracking", None)

    @callback
    def require_key_activation_scope(self, scope: KeyActivationScope) -> None:
        self._require_key_edit_scope(scope, tracking=False)

    @callback
    def require_key_tracking_scope(self, scope: KeyActivationScope) -> None:
        self._require_key_edit_scope(scope, tracking=True)

    def _require_key_edit_scope(self, scope: KeyActivationScope, *, tracking: bool) -> ManagementContext:
        if self.__dict__.get("_key_activation_scope") is not scope or self.__dict__.get("_key_scope_tracking") != tracking:
            raise ManagementError("Open a new private key review")
        context, rollout = self.key_tracking_context() if tracking else self.key_activation_context()
        if scope.legacy_tracking is not rollout:
            raise ManagementError("The key tracking rollout changed. Open a new review")
        scope.require_context(context, self.get_session_hash())
        scope.require_time(time.monotonic())
        return context

    @asynccontextmanager
    async def _key_edit_admission(
        self, scope: KeyActivationScope, target_guard: Callable[[], None], *, tracking: bool = False,
    ) -> AsyncIterator[tuple[ManagementContext, ProtectedKeyRepository, Callable[[], None]]]:
        def guard() -> None:
            self._require_key_edit_scope(scope, tracking=tracking)
            target_guard()

        guard()
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            context = self._require_key_edit_scope(scope, tracking=tracking)
            target_guard()
            repository = self.composition_root.get(cast(type[ProtectedKeyRepository], ProtectedKeyRepository))
            yield context, repository, guard
            guard()

    @_entry_operation
    async def async_key_activation_review(
        self, scope: KeyActivationScope, key_ref: str, target_guard: Callable[[], None],
    ) -> KeyActivationBaseline:
        async with self._key_edit_admission(scope, target_guard) as (context, repository, guard):
            return await repository.key_activation_review(context, scope, key_ref, guard)

    @_entry_operation
    async def async_key_activation_step(
        self, request: KeyActivationRequest, step: str, target_guard: Callable[[], None],
        verification: KeyActivationSms | None = None, value: object = None,
    ) -> KeyActivationResult | None:
        if (step not in ("apply", "send", "verify")
                or step != "apply" and not isinstance(verification, KeyActivationSms)):
            raise ManagementError("Open a new private key activation review")
        async with self._key_edit_admission(request.scope, target_guard) as (context, repository, guard):
            if step == "send":
                assert verification is not None
                await repository.key_activation_send_sms(context, request, verification, value, guard)
                return None
            await self._advance_state_generation()
            guard()
            self.publish_key_edit_devices(frozenset(), frozenset())
            if step == "apply":
                return await repository.key_activation_apply(context, request, guard)
            assert verification is not None
            return await repository.key_activation_verify(context, request, verification, value, guard)

    @_entry_operation
    async def async_key_assignment_review(
        self, scope: KeyActivationScope, key_ref: str, target_guard: Callable[[], None],
    ) -> KeyAssignmentReview:
        async with self._key_edit_admission(scope, target_guard) as (context, repository, guard):
            return await repository.key_assignment_review(context, scope, key_ref, guard)

    @_entry_operation
    async def async_key_assignment_step(
        self, request: KeyAssignmentRequest, step: str, target_guard: Callable[[], None],
        verification: KeyAssignmentSms | None = None, value: object = None,
    ) -> KeyAssignmentResult | None:
        if (step not in ("apply", "send", "verify")
                or step != "apply" and not isinstance(verification, KeyAssignmentSms)):
            raise ManagementError("Open a new private key assignment review")
        async with self._key_edit_admission(request.scope, target_guard) as (context, repository, guard):
            if step == "send":
                assert verification is not None
                await repository.key_assignment_send_sms(context, request, verification, value, guard)
                return None
            await self._advance_state_generation()
            guard()
            self.publish_key_edit_devices(frozenset(), frozenset())
            if step == "apply":
                return await repository.key_assignment_apply(context, request, guard)
            assert verification is not None
            return await repository.key_assignment_verify(context, request, verification, value, guard)

    @_entry_operation
    async def async_key_tracking_review(self, scope: KeyActivationScope, key_ref: str,
                                        target_guard: Callable[[], None]) -> KeyTrackingBaseline:
        async with self._key_edit_admission(scope, target_guard, tracking=True) as (context, repository, guard):
            return await repository.key_tracking_review(context, scope, key_ref, guard)

    @_entry_operation
    async def async_key_tracking_step(
        self, request: KeyTrackingRequest, step: str, target_guard: Callable[[], None],
        proof: KeyTrackingSms | None = None, value: object = None,
    ) -> KeyTrackingResult | None:
        if step not in ("apply", "send", "verify") or step != "apply" and not isinstance(proof, KeyTrackingSms):
            raise ManagementError("Open a new private key tracking review")
        async with self._key_edit_admission(request.scope, target_guard, tracking=True) as (context, repository, guard):
            if step == "send":
                assert proof is not None
                await repository.key_tracking_send_sms(context, request, proof, value, guard)
                return None
            await self._advance_state_generation()
            guard()
            self.publish_key_edit_devices(frozenset(), frozenset())
            if step == "apply":
                return await repository.key_tracking_apply(context, request, guard)
            assert proof is not None
            return await repository.key_tracking_verify(context, request, proof, value, guard)

    @_entry_operation
    async def async_key_activity(self, key_ref: str, page: KeyActivityPage,
                                 target_guard: Callable[[], None]) -> dict[str, Any]:
        self._key_activity_context()
        target_guard()
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            context = self._key_activity_context()
            scope = KeyActivationScope.open(context, self.get_session_hash(), False, now=time.monotonic())

            def guard() -> None:
                target_guard()
                scope.require_context(self._key_activity_context(), self.get_session_hash())
                scope.require_time(time.monotonic())

            repository = self.composition_root.get(cast(type[ProtectedKeyRepository], ProtectedKeyRepository))
            result = await repository.key_activity(context, scope, key_ref, page, guard)
            guard()
            return result

    @callback
    def codewords_form_context(self) -> ManagementContext:
        """Resolve current private scope locally; do not reveal any codeword."""
        context = self._private_owner_context("Private codeword configuration is unavailable")
        if not codewords_available(context):
            raise ManagementError("Private codeword configuration is unavailable")
        return context

    @callback
    def terminals_form_context(self) -> ManagementContext:
        context = self._private_owner_context("Private terminal inventory is unavailable")
        if not terminals_available(context):
            raise ManagementError("Private terminal inventory is unavailable")
        return context

    @callback
    def _terminal_authority(self) -> TerminalAuthority:
        authority = self.__dict__.get("_terminals_authority")
        if authority is None:
            authority = TerminalAuthority()
            self._terminals_authority = authority
        return authority

    @callback
    def open_terminal_scope(self) -> TerminalScope:
        return self._terminal_authority().open(self.terminals_form_context(), self.get_session_hash(), now=self.hass.loop.time())

    @callback
    def require_terminal_scope(self, scope: TerminalScope) -> None:
        self._terminal_authority().require(scope, self.terminals_form_context(), self.get_session_hash(), now=self.hass.loop.time())

    @callback
    def release_terminal_scope(self, scope: TerminalScope) -> None:
        authority = self.__dict__.get("_terminals_authority")
        if authority is not None:
            authority.release(scope)

    @_entry_operation
    async def async_terminal_dialogue(self, dialogue: TerminalDialogue, command: str, value: object = None) -> None:
        """One read/SMS step, sharing the installation lock without a background poll."""
        if not isinstance(dialogue, TerminalDialogue):
            raise ManagementError("Open a new private terminal form")
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        try:
            self.require_terminal_scope(dialogue.scope)
            async with state.lock:
                if not await self.async_login():
                    raise MyVerisureAuthenticationError("Authenticated session unavailable")
                context = self.terminals_form_context()

                def guard() -> None:
                    self.require_terminal_scope(dialogue.scope)
                    dialogue.require_live()

                guard()
                repository = self.composition_root.get(cast(type[TerminalsRepository], TerminalsRepository))
                await dialogue.execute(command, context, repository, guard, value)
                async with state.publication_lock:
                    guard()
        except BaseException:
            dialogue.close()
            self.release_terminal_scope(dialogue.scope)
            raise

    @callback
    def battery_form_context(self) -> ManagementContext:
        context = self._private_owner_context('Private battery observations are unavailable')
        if not batteries_available(context):
            raise ManagementError('Private battery observations are unavailable')
        return context

    @callback
    def _battery_authority(self) -> BatteryAuthority:
        authority = self.__dict__.get('_batteries_authority')
        if authority is None:
            authority = BatteryAuthority()
            self._batteries_authority = authority
        return authority

    @callback
    def open_battery_scope(self) -> BatteryScope:
        return self._battery_authority().open(self.battery_form_context(), self.get_session_hash(), now=self.hass.loop.time())

    @callback
    def require_battery_scope(self, scope: BatteryScope) -> None:
        self._battery_authority().require(scope, self.battery_form_context(), self.get_session_hash(), now=self.hass.loop.time())

    @callback
    def release_battery_scope(self, scope: BatteryScope) -> None:
        authority = self.__dict__.get('_batteries_authority')
        if authority is not None:
            authority.release(scope)

    @_entry_operation
    async def async_battery_dialogue(self, dialogue: BatteryDialogue, command: str, value: object = None) -> None:
        if not isinstance(dialogue, BatteryDialogue):
            raise ManagementError('Open a new private battery form')
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError('Another panel operation is already in progress')
        try:
            self.require_battery_scope(dialogue.scope)
            async with state.lock:
                if command not in ('select', 'back') and not await self.async_login():
                    raise MyVerisureAuthenticationError('Authenticated session unavailable')
                context = self.battery_form_context()

                def guard() -> None:
                    self.require_battery_scope(dialogue.scope)
                    dialogue.require_live()

                guard()
                repository = self.composition_root.get(cast(type[BatteryRepository], BatteryRepository))
                await dialogue.execute(command, context, repository, guard, value)
                async with state.publication_lock:
                    self.require_battery_scope(dialogue.scope)
        except BaseException:
            dialogue.close()
            self.release_battery_scope(dialogue.scope)
            raise

    @callback
    def visit_form_context(self) -> ManagementContext:
        context = self._private_owner_context("Private maintenance is unavailable")
        if not visits_available(context):
            raise ManagementError("Private maintenance is unavailable")
        return context

    @callback
    def _visit_authority(self) -> VisitAuthority:
        authority = self.__dict__.get("_visits_authority")
        if authority is None:
            authority = VisitAuthority()
            self._visits_authority = authority
        return authority

    @callback
    def open_visit_scope(self) -> VisitScope:
        return self._visit_authority().open(
            self.visit_form_context(), self.get_session_hash(), now=self.hass.loop.time(),
        )

    @callback
    def require_visit_scope(self, scope: VisitScope) -> None:
        self._visit_authority().require(
            scope, self.visit_form_context(), self.get_session_hash(), now=self.hass.loop.time(),
        )

    @callback
    def release_visit_scope(self, scope: VisitScope) -> None:
        authority = self.__dict__.get("_visits_authority")
        if authority is not None:
            authority.release(scope)

    @callback
    def async_add_visit_scope_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Notify only private visit adapters when a competing intent revokes them."""
        listeners = self.__dict__.setdefault("_visit_scope_listeners", set())
        listeners.add(listener)

        @callback
        def remove() -> None:
            listeners.discard(listener)
        return remove

    @callback
    def _notify_visit_scopes(self) -> None:
        for listener in tuple(self.__dict__.get("_visit_scope_listeners", ())):
            listener()

    @_entry_operation
    async def async_visit_dialogue(self, dialogue: VisitDialogue, command: str, value: object = None) -> None:
        """One shared lock/login per remote chain; local review performs no login."""
        if not isinstance(dialogue, VisitDialogue):
            raise ManagementError("Open a new private maintenance form")
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        try:
            self.require_visit_scope(dialogue.scope)
            async with state.lock:
                if command not in ("back", "prepare_schedule", "prepare_cancel"):
                    if not await self.async_login():
                        raise MyVerisureAuthenticationError("Authenticated session unavailable")
                context = self.visit_form_context()

                def guard() -> None:
                    self.require_visit_scope(dialogue.scope)
                    dialogue.require_live()

                async def before_write(packet: VisitRequest) -> None:
                    guard()
                    self._visit_authority().claim(
                        packet.scope, context, self.get_session_hash(), now=self.hass.loop.time(),
                    )
                    self._notify_visit_scopes()
                    await self._advance_state_generation()
                    guard()

                guard()
                repository = self.composition_root.get(cast(type[VisitRepository], VisitRepository))
                await dialogue.execute(command, context, repository, guard, before_write, value)
                async with state.publication_lock:
                    self.require_visit_scope(dialogue.scope)
        except BaseException:
            if dialogue.state not in ("unconfirmed", "intervention_required", "closed"):
                dialogue.close()
            self.release_visit_scope(dialogue.scope)
            raise

    @callback
    def user_pin_form_context(self) -> ManagementContext:
        """Private PIN shares the fresh loaded-entry owner gate, with its own panels."""
        context = self._private_owner_context("Private user PIN configuration is unavailable")
        if not user_pin_available(context):
            raise ManagementError("Private user PIN configuration is unavailable")
        return context

    @callback
    def _pins_authority(self) -> UserPinAuthority:
        authority = self.__dict__.get("_user_pin_authority")
        if authority is None:
            authority = UserPinAuthority()
            self._user_pin_authority = authority
        return authority

    @callback
    def user_pin_form_generation(self) -> int:
        return self._pins_authority().generation

    @callback
    def open_user_pin_scope(self, protocol: PinProtocol = PinProtocol.DEFAULT) -> UserPinScope:
        """The trusted private flow selects one fixed observed protocol."""
        return self._pins_authority().open(self.user_pin_form_context(), self.get_session_hash(),
                                           protocol, now=self.hass.loop.time())

    @callback
    def require_user_pin_scope(self, scope: UserPinScope) -> None:
        self._pins_authority().require(scope, self.user_pin_form_context(), self.get_session_hash(),
                                       scope.protocol, now=self.hass.loop.time())

    @callback
    def release_user_pin_scope(self, scope: UserPinScope) -> None:
        authority = self.__dict__.get("_user_pin_authority")
        if authority is not None:
            authority.release(scope)

    @_entry_operation
    async def async_user_pin_call(self, request: UserPinRequest, *, step: str = "request",
                                  verification: UserPinVerification | None = None,
                                  value: object = None) -> PinProviderResult | None:
        """Internal private-flow port; never an ordinary service/automation handler."""
        if (not isinstance(request, UserPinRequest) or step not in ("request", "send", "verify")
                or step != "request" and not isinstance(verification, UserPinVerification)):
            raise ManagementError("Open a new private user PIN form")
        self.require_user_pin_scope(request.scope)
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            context = self.user_pin_form_context()
            self.require_user_pin_scope(request.scope)
            if request.phase == "write" and step != "send":
                await self._advance_state_generation()
                self._pins_authority().claim(request.scope, context, self.get_session_hash(),
                                              request.scope.protocol, now=self.hass.loop.time())
            repository = self.composition_root.get(cast(type[UserPinRepository], UserPinRepository))
            guard = lambda: self.require_user_pin_scope(request.scope)
            if step == "request":
                result = await repository.user_pin_request(context, request, guard)
            elif step == "send":
                assert verification is not None
                await repository.user_pin_send_sms(context, request, verification, value, guard)
                result = None
            else:
                assert verification is not None
                result = await repository.user_pin_verify(context, request, verification, value, guard)
            expected = UserPinDispatch if request.phase == "write" else PinStatus if request.phase == "status" else PinUserCollection
            if (step != "send" and (not isinstance(result, expected)
                    or isinstance(result, PinUserCollection) and result.protocol is not request.scope.protocol)):
                raise ManagementError("The private user PIN reply is unavailable")
            async with state.publication_lock:
                guard()
                return result

    @_entry_operation
    async def async_user_pin_dialogue(self, dialogue: UserPinDialogue, command: str, value: object = None) -> None:
        """One login and lock for each uninterrupted private PIN chain."""
        if not isinstance(dialogue, UserPinDialogue):
            raise ManagementError("Open a new private user PIN form")
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        try:
            self.require_user_pin_scope(dialogue.scope)
            async with state.lock:
                if not await self.async_login():
                    raise MyVerisureAuthenticationError("Authenticated session unavailable")
                context = self.user_pin_form_context()

                def guard() -> None:
                    self.require_user_pin_scope(dialogue.scope)
                    dialogue.require_live()

                async def before_write(packet: UserPinRequest) -> None:
                    guard()
                    await self._advance_state_generation()
                    self._pins_authority().claim(packet.scope, context, self.get_session_hash(),
                                                  packet.scope.protocol, now=self.hass.loop.time())
                    guard()

                guard()
                repository = self.composition_root.get(cast(type[UserPinRepository], UserPinRepository))
                await dialogue.execute(command, context, repository, guard, before_write, value)
                async with state.publication_lock:
                    self.require_user_pin_scope(dialogue.scope)
        except BaseException:
            if dialogue.state not in ("unconfirmed", "closed"):
                dialogue.close()
            raise

    @callback
    def _words_authority(self) -> CodewordsAuthority:
        authority = self.__dict__.get("_codewords_authority")
        if authority is None:
            authority = CodewordsAuthority()
            self._codewords_authority = authority
        return authority

    @callback
    def codewords_form_generation(self) -> int:
        return self._words_authority().generation

    @callback
    def open_codewords_scope(self) -> CodewordsScope:
        return self._words_authority().open(self.codewords_form_context(), self.get_session_hash(), now=self.hass.loop.time())

    @callback
    def require_codewords_scope(self, scope: CodewordsScope) -> None:
        self._words_authority().require(scope, self.codewords_form_context(), self.get_session_hash(), now=self.hass.loop.time())

    @callback
    def release_codewords_scope(self, scope: CodewordsScope) -> None:
        authority = self.__dict__.get("_codewords_authority")
        if authority is not None:
            authority.release(scope)

    @_entry_operation
    async def async_codeword_call(self, request: CodewordRequest, *, step: str = "request", verification: CodewordVerification | None = None, value: object = None) -> CodewordsSnapshot | CodewordWriteAccepted | None:
        """The administrator REST flow is the only adapter for this private port."""
        if not isinstance(request, CodewordRequest) or step not in ("request", "send", "verify") or step != "request" and not isinstance(verification, CodewordVerification):
            raise ManagementError("Open a new private codeword form")
        self.require_codewords_scope(request.scope)
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            context = self.codewords_form_context()
            self.require_codewords_scope(request.scope)
            if request.phase == "write" and step != "send":
                await self._advance_state_generation()
                self._words_authority().claim(request.scope, context, self.get_session_hash(), now=self.hass.loop.time())
            repository = self.composition_root.get(cast(type[CodewordsRepository], CodewordsRepository))
            guard = lambda: self.require_codewords_scope(request.scope)
            if step == "request":
                result = await repository.codeword_request(context, request, guard)
            elif step == "send":
                assert verification is not None
                await repository.codeword_send_sms(context, request, verification, value, guard)
                result = None
            else:
                assert verification is not None
                result = await repository.codeword_verify(context, request, verification, value, guard)
            if step != "send" and not isinstance(result, CodewordWriteAccepted if request.phase == "write" else CodewordsSnapshot):
                raise ManagementError("The private codeword reply is unavailable")
            async with state.publication_lock:
                guard()
                return result

    @_entry_operation
    async def async_codewords_dialogue(self, dialogue: CodewordsDialogue, command: str, value: object = None) -> None:
        """Keep one logical private step serialized, including its readback chain."""
        if not isinstance(dialogue, CodewordsDialogue):
            raise ManagementError("Open a new private codeword form")
        self.require_codewords_scope(dialogue.scope)
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            context = self.codewords_form_context()

            def guard() -> None:
                self.require_codewords_scope(dialogue.scope)
                dialogue.require_live()

            async def before_write(packet: CodewordRequest) -> None:
                guard()
                await self._advance_state_generation()
                self._words_authority().claim(packet.scope, context, self.get_session_hash(), now=self.hass.loop.time())
                guard()

            guard()
            repository = self.composition_root.get(cast(type[CodewordsRepository], CodewordsRepository))
            await dialogue.execute(command, context, repository, guard, before_write, value)
            async with state.publication_lock:
                self.require_codewords_scope(dialogue.scope)

    @callback
    def wifi_form_context(self) -> ManagementContext:
        """Use current entry ownership and cached permissions without a query."""
        if (
            getattr(self, "_closing", False) or self.last_update_success is not True
            or self.config_entry.domain != DOMAIN or self.config_entry.state is not ConfigEntryState.LOADED
            or getattr(self.config_entry, "runtime_data", None) is not self
            or self.config_entry.data.get("installation_id") != self.installation_id
        ):
            raise ManagementError("Private Wi-Fi configuration is unavailable")
        self._require_management_access(ManagementAction.SET_WIFI_CONFIGURATION, ManagementOrigin.INTERACTIVE)
        panel, caps = self._panel_capabilities_from_stored_data()
        if not panel or not caps:
            raise ManagementError("Private Wi-Fi configuration is unavailable")
        context = ManagementContext.from_snapshot(self.data or {}, self.installation_id, panel, caps)
        if not context.supports(ManagementAction.SET_WIFI_CONFIGURATION, None):
            raise ManagementError("Private Wi-Fi configuration is unavailable")
        return context

    @callback
    def _panel_settings_scope(self) -> tuple[object, object, object]:
        """Revoke current settings when owner capabilities or session disappear."""
        panel, caps = self._panel_capabilities_from_stored_data()
        if not panel or not caps:
            return None, None, None
        try:
            context = ManagementContext.from_snapshot(self.data or {}, self.installation_id, panel, caps)
        except ManagementError:
            return None, None, None
        if not context.supports(ManagementAction.GET_ENTRY_EXIT_DELAYS, None):
            return None, None, None
        return self.installation_id, panel, self.get_session_hash()

    @callback
    def _panel_results(self) -> PanelSettingsResults:
        """Own the panel result lifecycle separately from device identities."""
        results = self.__dict__.get("_panel_settings_results")
        if results is None:
            results = PanelSettingsResults(self.hass, self._panel_settings_scope, self.async_update_listeners, lambda: getattr(self, "_closing", False))
            self._panel_settings_results = results
        return results

    @callback
    def management_panel_settings(self) -> dict[str, Any]:
        """Read shared settings without creating a runtime or provider request."""
        results = self.__dict__.get("_panel_settings_results")
        return results.view() if results is not None else {}

    @callback
    def _routine_settings_scope(self) -> tuple[ManagementContext | None, object]:
        if (
            getattr(self, "_closing", False) or self.last_update_success is not True
            or self.config_entry.domain != DOMAIN or self.config_entry.state is not ConfigEntryState.LOADED
            or getattr(self.config_entry, "runtime_data", None) is not self
            or self.config_entry.data.get("installation_id") != self.installation_id
            or self.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True
        ):
            return None, None
        panel, caps = self._panel_capabilities_from_stored_data()
        if not panel or not caps:
            return None, None
        try:
            context = ManagementContext.from_snapshot(self.data or {}, self.installation_id, panel, caps)
        except ManagementError:
            return None, None
        if not context.supports(ManagementAction.LIST_ROUTINES, None):
            return None, None
        return context, self.get_session_hash()

    @callback
    def _routine_results(self) -> RoutineSettingsResults:
        results = self.__dict__.get("_routine_settings_results")
        if results is None:
            results = RoutineSettingsResults(self.hass, self._routine_settings_scope, self.async_update_listeners, lambda: getattr(self, "_closing", False))
            self._routine_settings_results = results
        return results

    @callback
    def management_routines(self) -> dict[str, Any]:
        results = self.__dict__.get("_routine_settings_results")
        return results.view() if results is not None else {}

    @callback
    def _private_history_scope(self) -> tuple[ManagementContext | None, object]:
        if (
            getattr(self, "_closing", False) or self.last_update_success is not True
            or self.config_entry.domain != DOMAIN or self.config_entry.state is not ConfigEntryState.LOADED
            or getattr(self.config_entry, "runtime_data", None) is not self
            or self.config_entry.data.get("installation_id") != self.installation_id
            or self.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True
        ):
            return None, None
        panel, caps = self._panel_capabilities_from_stored_data()
        if not panel or not caps:
            return None, None
        try:
            context = ManagementContext.from_snapshot(self.data or {}, self.installation_id, panel, caps)
        except ManagementError:
            return None, None
        if not any(context.supports(action, None) for action in HISTORY_ACTIONS):
            return None, None
        return context, self.get_session_hash()

    @callback
    def _history_results(self) -> PrivateHistoryResults:
        results = self.__dict__.get("_private_history_results")
        if results is None:
            results = PrivateHistoryResults(self.hass, self._private_history_scope, self.async_update_listeners, lambda: getattr(self, "_closing", False))
            self._private_history_results = results
        return results

    @callback
    def management_history(self) -> dict[str, Any]:
        results = self.__dict__.get("_private_history_results")
        return results.view() if results is not None else {}

    @callback
    def activity_photo_scope(self, *, include_detections: bool = False) -> ActivityPhotoScope | None:
        try:
            context = self._private_installation_context(ACTIVITY_PHOTO_UNAVAILABLE)
            scope = ActivityPhotoScope.open(context, self.get_session_hash())
            return None if include_detections and not scope.allows_detections else scope
        except ManagementError:
            return None

    @_entry_operation
    async def async_activity_photo(
        self, binding: str, selection: ActivityPhotoSelection, user_allowed: Callable[[], bool],
        *, include_detections: bool = False,
    ) -> ActivityPhoto:
        scope = self.activity_photo_scope(include_detections=include_detections)
        if scope is None or scope.binding != binding:
            raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)
        history = self._history_results()
        origin = history.activity_photo(selection)

        def guard() -> None:
            if (not user_allowed() or self.activity_photo_scope(include_detections=include_detections) != scope
                    or history.activity_photo(selection) != origin):
                raise ManagementError(ACTIVITY_PHOTO_UNAVAILABLE)

        async def read() -> ActivityPhoto:
            repository = self.composition_root.get(cast(type[ActivityPhotoRepository], ActivityPhotoRepository))
            context = self._private_installation_context(ACTIVITY_PHOTO_UNAVAILABLE)
            return await repository.activity_photo(context, scope, origin, guard, include_detections=include_detections)

        return await self._async_read_private_installation(guard, read)

    @callback
    def activity_export_scope(self) -> ActivityExportScope | None:
        try:
            context = self._private_installation_context(ACTIVITY_EXPORT_UNAVAILABLE)
            return ActivityExportScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @_entry_operation
    async def async_activity_export(
        self, binding: str, instance: str, receipt: int, user_allowed: Callable[[], bool],
    ) -> bytes:
        scope = self.activity_export_scope()
        if scope is None or scope.binding != binding:
            raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)
        history = self._history_results()
        page = history.activity_export(instance, receipt)

        def guard() -> None:
            if (not user_allowed() or self.activity_export_scope() != scope
                    or history.activity_export(instance, receipt) != page):
                raise ManagementError(ACTIVITY_EXPORT_UNAVAILABLE)

        async def read() -> bytes:
            repository = self.composition_root.get(cast(type[ActivityExportRepository], ActivityExportRepository))
            context = self._private_installation_context(ACTIVITY_EXPORT_UNAVAILABLE)
            return await repository.activity_export(context, scope, page, self.hass.config.language, guard)

        return await self._async_read_private_installation(guard, read)

    def _contact_scope(self) -> ContactReadScope | None:
        try:
            context = self._private_owner_context("Current contact status is unavailable")
            records = physical_inventory(self.data, self.installation_id)
            targets = contact_targets(self.config_entry.entry_id, self.installation_id, records)
            return ContactReadScope.open(context, self.get_session_hash(), targets)
        except ManagementError:
            return None

    @callback
    def _contact_results(self) -> ContactResults:
        results = self.__dict__.get("_contact_observations")
        if results is None:
            results = ContactResults(self.hass, self._contact_scope, self.async_update_listeners)
            self._contact_observations = results
        return results

    @callback
    def management_contacts(self) -> dict[str, Any]:
        return self._contact_results().view()

    def _remote_revision_scope(self) -> RemoteRevisionScope | None:
        try:
            context = self._private_owner_context("Current remote inspection date is unavailable")
            return RemoteRevisionScope.open(context, self.get_session_hash())
        except ManagementError:
            return None

    @callback
    def _remote_revision_results(self) -> RemoteRevisionResults:
        results = self.__dict__.get("_remote_revision_observation")
        if results is None:
            results = RemoteRevisionResults(self.hass, self._remote_revision_scope, self.async_update_listeners)
            self._remote_revision_observation = results
        return results

    @callback
    def management_remote_revision(self) -> dict[str, Any]:
        return self._remote_revision_results().view()

    @callback
    def remote_revision_report_reference(self) -> str | None:
        target = self._remote_revision_results().report()
        if target is None or not installation_device_enabled(self.hass, self.config_entry):
            return None
        return target[2]

    @_entry_operation
    async def async_remote_revision_report(self, reference: str, user_allowed: Callable[[], bool]) -> tuple[str, bytes]:
        """Use the already verified live date without another provider date lookup."""
        results = self._remote_revision_results()
        target = results.report()
        if target is None or target[2] != reference:
            raise ManagementError(REPORT_UNAVAILABLE)
        scope, day, _ = target

        def guard() -> None:
            if not user_allowed() or not installation_device_enabled(self.hass, self.config_entry) or results.report() != target:
                raise ManagementError(REPORT_UNAVAILABLE)

        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            guard()
            context = self._private_owner_context(REPORT_UNAVAILABLE)
            repository = self.composition_root.get(cast(type[RemoteRevisionReportRepository], RemoteRevisionReportRepository))
            content = await repository.remote_revision_report(context, RemoteRevisionReportRead(scope, day, guard))
            async with state.publication_lock:
                guard()
        return day.isoformat(), content

    async def _read_last_remote_revision(
        self, repository: ManagementRepository, context: ManagementContext, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        if values:
            raise ManagementError("Remote inspection does not accept a report identifier or changes")
        results = self._remote_revision_results()
        scope = results.begin()
        try:
            intent = RemoteRevisionRead(scope, self._remote_revision_scope)
            response = await repository.execute(ManagementAction.GET_LAST_REMOTE_REVISION, context, None, {"revision_read": intent})
            state = self._get_operation_state()
            async with state.publication_lock:
                received = results.confirm(scope, response)
        except BaseException:
            results.fail(scope)
            raise
        return {**response, "observed_at": received}

    async def _read_contact_states(
        self, repository: ManagementRepository, context: ManagementContext, values: Mapping[str, Any],
    ) -> dict[str, Any]:
        if values:
            raise ManagementError("Contact status does not accept a device or changes")
        results = self._contact_results()
        scope = results.begin()
        try:
            response = await repository.execute(ManagementAction.GET_CONTACT_STATES, context, None, {"contact_scope": scope})
            state = self._get_operation_state()
            async with state.publication_lock:
                received = results.confirm(scope, response)
        except BaseException:
            results.fail(scope)
            raise
        return {**response, "observed_at": received}

    @callback
    def inbox_review_available(self) -> bool:
        context, session = self._private_history_scope()
        return bool(context is not None and session and context.supports(ManagementAction.LIST_INBOX, None))

    @callback
    def open_inbox_review(self, selection: InboxSelection) -> InboxReview:
        context, session = self._private_history_scope()
        previous = self.__dict__.get("_inbox_review")
        now = time.monotonic()
        if previous is not None:
            try:
                self.require_inbox_review(previous)
            except ManagementError:
                self.release_inbox_review(previous)
            else:
                raise ManagementError("Another private inbox review is already open")
        if context is None:
            raise ManagementError("The private inbox is unavailable")
        page, item = self._history_results().inbox_message(selection)
        scope = InboxReadScope.open(context, session, now=now)
        review = InboxReview(selection, InboxReadRequest.from_review(scope, page, item), item["title"] or "", item["occurred_at"])
        self._inbox_review = review
        return review

    @callback
    def require_inbox_review(self, review: InboxReview) -> ManagementContext:
        context, session = self._private_history_scope()
        if context is None or self.__dict__.get("_inbox_review") is not review:
            raise ManagementError("Open a new private inbox review")
        review.request.scope.require_context(context, session)
        review.request.scope.require_time(time.monotonic())
        self._history_results().inbox_message(review.selection)
        return context

    @callback
    def release_inbox_review(self, review: InboxReview) -> None:
        review.close()
        if self.__dict__.get("_inbox_review") is review:
            self.__dict__.pop("_inbox_review", None)

    @_entry_operation
    async def async_inbox_read_step(
        self, review: InboxReview, step: str, user_guard: Callable[[], None], value: object = None,
    ) -> InboxReadReceipt | None:
        if step not in ("apply", "send", "verify"):
            raise ManagementError("Open a new private inbox review")

        def guard() -> None:
            user_guard()
            self.require_inbox_review(review)

        guard()
        state = self._get_operation_state()
        if state.lock.locked():
            raise ManagementError("Another panel operation is already in progress")
        async with state.lock:
            if not await self.async_login():
                raise MyVerisureAuthenticationError("Authenticated session unavailable")
            await self._async_ensure_installation_context()
            guard()
            if step == "apply":
                if review.dialogue is not None:
                    raise ManagementError("Open a new private inbox review")
                repository = self.composition_root.get(cast(type[InboxReadStateRepository], InboxReadStateRepository))
                review.dialogue = repository.inbox_read_state_client(self.require_inbox_review(review), review.request, guard)
            dialogue = review.dialogue
            if dialogue is None:
                raise ManagementError("Open a new private inbox review")
            if step == "send":
                await dialogue.send_sms(value)
                return None
            try:
                result = await dialogue.submit() if step == "apply" else await dialogue.verify(value)
                guard()
            except BaseException:
                self._history_results().finish_inbox_change(review.request, None)
                raise
            if result is not None:
                self._history_results().finish_inbox_change(review.request, result.page)
            return result

    @callback
    def _device_results(self) -> ManagementResults:
        """Lazily own result state and its expiry timer in this entry."""
        results = self.__dict__.get("_management_results")
        if results is None:
            results = ManagementResults(self.hass, self.get_session_hash, self.async_update_listeners, lambda: getattr(self, "_closing", False))
            self._management_results = results
        return results

    @callback
    def management_device_settings(self, reference: str) -> dict[str, Any]:
        """Read shared observations without starting polling or a new runtime."""
        results = self.__dict__.get("_management_results")
        return results.view(reference) if results is not None else {}

    @callback
    def _require_management_access(self, action: ManagementAction, origin: ManagementOrigin) -> None:
        """Use current entry settings at admission and again before dispatch."""
        options = self.config_entry.options
        ManagementAccess.from_settings(
            options.get(CONF_MANAGEMENT_ENABLED), options.get(CONF_AUTOMATION_ACTIONS, []),
        ).require(action, origin)

    @_entry_operation
    async def _async_execute_alarm_command(self, command_name: str) -> ArmResult | DisarmResult:
        """Execute one alarm command and apply HA-side effects."""
        command = COMMANDS[command_name]
        tok = set_dev_mode(self._dev_mode)
        command_started = False
        try:
            state = self._get_operation_state()
            async with state.lock:
                await self._advance_state_generation()
                try:
                    if not await self.async_login():
                        raise MyVerisureAuthenticationError("Authenticated session unavailable")
                    panel, caps = await self._async_ensure_installation_context()
                    operation = getattr(self.alarm_use_case, command.operation)
                    kwargs: dict[str, Any] = {"panel": panel, "capabilities": caps}
                    if command.auto_arm_perimeter:
                        kwargs["auto_arm_perimeter_with_internal"] = self.config_entry.options.get(
                            CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL,
                            self.config_entry.data.get(CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL, False),
                        )
                    command_started = True
                    result = await operation(self.installation_id, **kwargs)
                    await self._async_apply_command_state(result)
                    command_started = False
                except (asyncio.CancelledError, Exception):
                    if command_started:
                        command_started = False
                        await self._async_apply_command_state(ArmResult(False, "Command not confirmed"))
                    raise
                finally:
                    await self._advance_state_generation()
            if result.success:
                if result.confirmed_state not in KNOWN_PANEL_CODES:
                    # Preserve support for other configured modes without
                    # guessing a raw panel code. A failed follow-up read must
                    # not turn an already confirmed command into a failed one.
                    try:
                        await self._async_refresh_alarm_only()
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        LOGGER.warning("Command confirmed; panel state refresh unavailable")
                await self.notifications.notify(
                    title_key="notifications.title.success",
                    message_key=command.success_key,
                    notification_id=f"{command.notification_id}_success",
                )
            else:
                await self.notifications.notify(
                    title_key="notifications.title.error",
                    message_key=command.error_key,
                    notification_id=f"{command.notification_id}_error",
                    message_args={"message": "Alarm operation was rejected"},
                )
            return result
        except MyVerisureError:
            if command_started:
                await self._async_apply_command_state(ArmResult(False, "Command not confirmed"))
            raise
        except Exception:
            if command_started:
                await self._async_apply_command_state(ArmResult(False, "Command not confirmed"))
            LOGGER.error("Failed to execute alarm command %s", command_name)
            await self.notifications.notify(
                title_key="notifications.title.error",
                message_key=command.exception_key,
                notification_id=f"{command.notification_id}_exception",
                message_args={"error": "Alarm operation failed"},
            )
            result_type = DisarmResult if command_name == "disarm" else ArmResult
            return result_type(success=False, message="Alarm operation failed")
        finally:
            reset_dev_mode(tok)

    async def _async_apply_command_state(self, result: ArmResult | DisarmResult) -> None:
        """Publish the panel's completion response without another radio request."""
        code = result.confirmed_state if result.success else None
        data = AlarmStatusService.from_panel_code(code)
        known = code in KNOWN_PANEL_CODES
        status = AlarmStatus(
            success=known,
            message="Panel state confirmed" if known else "Alarm status unknown",
            status=("OK" if code == "D" else "ALARM") if known else None,
            data=data,
        )
        snapshot = merge_alarm_snapshot(
            installation_id=self.installation_id,
            alarm_status=status.dict(),
            detailed_installation=(self.data or {}).get("detailed_installation", {}),
            timestamp=time.time(),
        )
        state = self._get_operation_state()
        async with state.publication_lock:
            state.generation += 1
            power = (self.data or {}).get("panel_power_receipt")
            if isinstance(power, PanelPowerReceipt):
                snapshot["panel_power_receipt"] = power
            wifi = (self.data or {}).get("panel_wifi_receipt")
            if isinstance(wifi, WifiConnectionReceipt):
                snapshot["panel_wifi_receipt"] = wifi
            exceptions = (self.data or {}).get(PANEL_EXCEPTIONS_RECEIPT)
            if isinstance(exceptions, PanelExceptionsReceipt):
                snapshot[PANEL_EXCEPTIONS_RECEIPT] = exceptions
            await self._apply_snapshot_while_locked(snapshot, create_dummy_images=False)
            runtime = getattr(self, "_notification_runtime", None)
            if runtime is not None:
                runtime.state_synchronized(snapshot)
                if known:
                    runtime.command_completed(snapshot, result.reference_id)

    async def async_arm_away(self) -> ArmResult:
        """Arm the alarm in away mode."""
        return cast(ArmResult, await self._async_execute_alarm_command("arm_away"))

    async def async_arm_home(self) -> ArmResult:
        """Arm the alarm in home mode."""
        return cast(ArmResult, await self._async_execute_alarm_command("arm_home"))

    async def async_arm_night(self) -> ArmResult:
        """Arm the alarm in night mode."""
        return cast(ArmResult, await self._async_execute_alarm_command("arm_night"))

    async def async_disarm(self) -> DisarmResult:
        """Disarm the alarm."""
        return cast(DisarmResult, await self._async_execute_alarm_command("disarm"))

    @_entry_operation
    async def async_refresh_camera_images(self, camera_identifier: str | None = None) -> None:
        """Refresh camera images."""
        if self._camera_refresh_lock.locked():
            raise MyVerisureError("Camera image refresh already running")
        tok = set_dev_mode(self._dev_mode)
        try:
            async with self._camera_refresh_lock:
                if not await self.async_login():
                    raise MyVerisureAuthenticationError("Authenticated session unavailable")
                if camera_identifier is None:
                    result = await self.coordinator_camera_refresh.run(self.installation_id)
                else:
                    result = await self.coordinator_camera_refresh.run(
                        self.installation_id, camera_identifier=camera_identifier
                    )
                if result.failed_refreshes:
                    raise MyVerisureError("Camera images could not all be refreshed")
                self.async_update_listeners()
        except asyncio.CancelledError:
            raise
        except MyVerisureError:
            raise
        except Exception:
            LOGGER.error("Failed to refresh camera images")
            raise MyVerisureError("Camera image refresh failed") from None
        finally:
            reset_dev_mode(tok)

    async def get_translation(self, key: str, **kwargs: object) -> str:
        """Resolve one localized notification string."""
        return await self._translation_service.get(
            self.hass.config.language,
            key,
            **kwargs,
        )

    def has_valid_session(self) -> bool:
        """Check if we have a valid session."""
        try:
            return self.session_manager.is_session_valid()
        except Exception:
            return False

    def get_session_hash(self) -> str | None:
        """Get the current session hash token."""
        try:
            return self.session_manager.get_current_hash_token()
        except Exception:
            return None

    def can_operate_without_login(self) -> bool:
        """Check if the coordinator can operate without requiring login."""
        return self.has_valid_session()

    async def async_load_session(self) -> bool:
        """Load session data asynchronously."""
        tok = set_dev_mode(self._dev_mode)
        try:
            await self.session_manager.async_load_session_from_disk()
            await async_reconcile_profile(
                self.composition_root.get(DeviceManager), self.session_manager
            )
            return (
                self.session_manager.is_session_valid()
                or self.session_manager.can_attempt_refresh()
            )
        except Exception:
            LOGGER.error("Error loading session")
            return False
        finally:
            reset_dev_mode(tok)

    def register_alarm_control_panel(self, alarm_panel) -> None:
        """Register the alarm control panel for state updates."""
        self._alarm_control_panel = alarm_panel
        LOGGER.debug("Alarm control panel registered with coordinator")

    def clear_alarm_transition_state(self) -> None:
        """Clear the transition state of the registered alarm control panel."""
        if self._alarm_control_panel and hasattr(self._alarm_control_panel, 'clear_transition_state'):
            self._alarm_control_panel.clear_transition_state()
            LOGGER.debug("Cleared alarm control panel transition state")

    def register_button(self, button) -> None:
        """Register the button for state updates."""
        self._button = button
        LOGGER.debug("Button registered with coordinator")

    def clear_button_executing_state(self) -> None:
        """Clear the executing state of the registered button."""
        if self._button and hasattr(self._button, 'clear_executing_state'):
            self._button.clear_executing_state()
            LOGGER.debug("Cleared button executing state")

    async def async_cleanup(self) -> None:
        """Cancel scheduled coordinator work and release entry-local references."""
        self._closing = True
        self._contact_language_review = None
        self._installation_alias_review = None
        self._comfort_threshold_review = None
        self._svk_sound_review = None
        self._reader_quick_locking_review = None
        self._smart_lock_settings_review = None
        owner = self.__dict__.get("_cleanup_task")
        if owner is None:
            owner = asyncio.create_task(self._async_cleanup_owned(), name="my_verisure_entry_cleanup")
            self._cleanup_task = owner
        await self._await_owned_publication(owner)

    async def _async_cleanup_owned(self) -> None:
        try:
            runtime = getattr(self, "_notification_runtime", None)
            if runtime is not None:
                await runtime.async_close()
        finally:
            operations = tuple(self.__dict__.get("_operation_tasks", {}))
            for operation in operations:
                operation.cancel()
            await asyncio.gather(*operations, return_exceptions=True)
            try:
                push = getattr(self, "_push", None)
                if push is not None:
                    await push.async_stop()
            finally:
                await self.async_shutdown()
                for publication in tuple(self.__dict__.get("_publication_tasks", ())):
                    await self._await_owned_publication(publication)
                results = self.__dict__.get("_management_results")
                if results is not None:
                    results.close()
                panel_results = self.__dict__.get("_panel_settings_results")
                if panel_results is not None:
                    panel_results.close()
                routine_results = self.__dict__.get("_routine_settings_results")
                if routine_results is not None:
                    routine_results.close()
                history_results = self.__dict__.get("_private_history_results")
                if history_results is not None:
                    history_results.close()
                if timer := self.__dict__.pop("_incident_expiry_timer", None):
                    timer.cancel()
                self.__dict__.pop("_incident_selections", None)
                if timer := self.__dict__.pop("_invoice_expiry_timer", None):
                    timer.cancel()
                self.__dict__.pop("_invoice_selections", None)
                self._end_contract_dialogue()
                contacts = self.__dict__.get("_contact_observations")
                if contacts is not None:
                    contacts.close()
                remote_revision = self.__dict__.get("_remote_revision_observation")
                if remote_revision is not None:
                    remote_revision.close()
                inbox_review = self.__dict__.get("_inbox_review")
                if inbox_review is not None:
                    if inbox_review.abort_flow is not None:
                        inbox_review.abort_flow()
                    self.release_inbox_review(inbox_review)
                self._alarm_control_panel = None
                self._button = None
                LOGGER.debug("Coordinator cleanup completed")
