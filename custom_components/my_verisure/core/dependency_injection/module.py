"""Dependency injection module for My Verisure integration."""

import logging
from typing import cast


from injector import Module, provider, singleton

from ..api.auth_client import AuthClient
from ..api.native_profile import ProfileContext
from ..application.photo_notifications import PhotoNotifications
from ..api.installation_client import InstallationClient
from ..api.alarm_client import AlarmClient
from ..api.camera_client import CameraClient
from ..repositories.interfaces.auth_repository import AuthRepository
from ..repositories.interfaces.installation_repository import InstallationRepository
from ..repositories.interfaces.alarm_repository import AlarmRepository
from ..repositories.interfaces.camera_repository import CameraRepository
from ..repositories.implementations.auth_repository_impl import AuthRepositoryImpl
from ..repositories.implementations.installation_repository_impl import InstallationRepositoryImpl
from ..repositories.implementations.alarm_repository_impl import AlarmRepositoryImpl
from ..repositories.implementations.camera_repository_impl import CameraRepositoryImpl
from ..use_cases.interfaces.auth_use_case import AuthUseCase
from ..use_cases.interfaces.installation_use_case import InstallationUseCase
from ..use_cases.interfaces.alarm_use_case import AlarmUseCase
from ..use_cases.interfaces.get_installation_devices_use_case import GetInstallationDevicesUseCase
from ..use_cases.interfaces.refresh_camera_images_use_case import RefreshCameraImagesUseCase
from ..use_cases.interfaces.create_dummy_camera_images_use_case import CreateDummyCameraImagesUseCase
from ..use_cases.implementations.auth_use_case_impl import AuthUseCaseImpl
from ..use_cases.implementations.installation_use_case_impl import InstallationUseCaseImpl
from ..use_cases.implementations.alarm_use_case_impl import AlarmUseCaseImpl
from ..use_cases.implementations.get_installation_devices_use_case_impl import GetInstallationDevicesUseCaseImpl
from ..use_cases.implementations.refresh_camera_images_use_case_impl import RefreshCameraImagesUseCaseImpl
from ..use_cases.implementations.create_dummy_camera_images_use_case_impl import CreateDummyCameraImagesUseCaseImpl
from ..config_manager import ConfigManager
from ..log_manager import LogManager
from ..api.device_manager import DeviceManager
from ..api.management_client import ManagementClient
from ..application.management import ManagementRepository
from ..application.legacy_installation_users import LegacyUsersRepository
from ..application.partitioned_installation_users import PartitionedUsersRepository
from ..application.connected_camera_inventory import CameraInventoryRepository
from ..application.reader_quick_locking import ReaderQuickLockingRepository
from ..application.smart_lock_status import SmartLockStatusRepository
from ..application.smart_lock_settings import SmartLockSettingsRepository
from ..application.sensor_suspensions import SensorSuspensionsRepository
from ..application.activity_photos import ActivityPhotoRepository
from ..application.system_information import SystemInformationRepository
from ..application.comfort_observation import ComfortRepository
from ..application.maintenance_history import MaintenanceHistoryRepository
from ..application.activity_export import ActivityExportRepository
from ..application.doorbell_routing import DoorbellRoutingRepository
from ..application.svk_sound import SvkSoundRepository
from ..application.conectame_status import ConectameStatusRepository
from ..application.installation_alias import InstallationAliasRepository
from ..application.contact_language import ContactLanguageRepository
from ..application.action_plan_overview import ActionPlanRepository
from ..application.long_term_schedule import LongTermScheduleRepository
from ..application.incident_history import IncidentHistoryRepository
from ..application.invoices import InvoiceRepository
from ..application.contract_document import ContractRepository
from ..application.wifi_signal import WifiSignalRepository
from ..application.remote_revision import RemoteRevisionReportRepository
from ..application.protected_codewords_port import CodewordsRepository
from ..application.protected_user_pin_port import UserPinRepository
from ..application.protected_key_activation_port import ProtectedKeyRepository
from ..application.inbox_read_state import InboxReadStateRepository
from ..application.trusted_terminals_port import TerminalsRepository
from ..application.protected_visits_port import VisitRepository
from ..application.protected_batteries_port import BatteryRepository
from ..file_manager import FileManager
from ..session_manager import SessionManager
from ..application.auth_session_persistence import AuthSessionPersistence
from ..application.camera_placeholders import CameraPlaceholderStore
from ..camera_placeholder_store import LocalCameraPlaceholderStore

logger = logging.getLogger(__name__)


class MyVerisureModule(Module):
    """My Verisure dependency injection module."""

    def __init__(
        self,
        session_manager: SessionManager,
        file_manager: FileManager,
        push_enabled: bool = False,
    ) -> None:
        """Initialize the module with entry-scoped managers."""
        self._session_manager = session_manager
        self._file_manager = file_manager
        self._push_enabled = push_enabled

    @singleton
    @provider
    def provide_session_manager(self) -> SessionManager:
        """Provide the session manager owned by this composition root."""
        return self._session_manager

    @singleton
    @provider
    def provide_file_manager(self) -> FileManager:
        """Provide the file manager owned by this composition root."""
        return self._file_manager

    @singleton
    @provider
    def provide_log_manager(self, file_manager: FileManager) -> LogManager:
        """Provide LogManager with the graph-owned file manager."""
        return LogManager(file_manager=file_manager)

    @singleton
    @provider
    def provide_config_manager(self, file_manager: FileManager) -> ConfigManager:
        """Provide ConfigManager with the graph-owned file manager."""
        return ConfigManager(file_manager=file_manager)

    @singleton
    @provider
    def provide_device_manager(self, file_manager: FileManager, profile: ProfileContext) -> DeviceManager:
        """Provide DeviceManager with the graph-owned file manager."""
        return DeviceManager(file_manager=file_manager, profile_context=profile)

    @singleton
    @provider
    def provide_auth_session_persistence(
        self, session_manager: SessionManager
    ) -> AuthSessionPersistence:
        """Provide the graph-owned authenticated-session persistence policy."""
        return AuthSessionPersistence(session_manager)

    @singleton
    @provider
    def provide_auth_client(
        self,
        session_manager: SessionManager,
        device_manager: DeviceManager,
    ) -> AuthClient:
        """Provide AuthClient with graph-owned managers."""
        return AuthClient(
            session_manager=session_manager,
            device_manager=device_manager,
        )


    @singleton
    @provider
    def provide_installation_client(
        self, session_manager: SessionManager, device_manager: DeviceManager
    ) -> InstallationClient:
        """Provide InstallationClient with the graph-owned session manager."""
        return InstallationClient(session_manager=session_manager, device_manager=device_manager)

    @singleton
    @provider
    def provide_alarm_client(self, session_manager: SessionManager, profile: ProfileContext) -> AlarmClient:
        """Provide AlarmClient with the graph-owned session manager."""
        return AlarmClient(session_manager=session_manager, profile_context=profile)

    @singleton
    @provider
    def provide_management_client(
        self, session_manager: SessionManager, profile: ProfileContext,
    ) -> ManagementRepository:
        """Bind the management port to the authenticated provider adapter."""
        return ManagementClient(session_manager, profile)

    @singleton
    @provider
    def provide_partitioned_users_repository(self, management: ManagementRepository) -> PartitionedUsersRepository:
        return cast(PartitionedUsersRepository, management)

    @provider
    def provide_legacy_users_repository(self, management: ManagementRepository) -> LegacyUsersRepository:
        return cast(LegacyUsersRepository, management)

    @singleton
    @provider
    def provide_camera_inventory_repository(self, management: ManagementRepository) -> CameraInventoryRepository:
        return cast(CameraInventoryRepository, management)

    @singleton
    @provider
    def provide_smart_lock_status_repository(self, management: ManagementRepository) -> SmartLockStatusRepository:
        return cast(SmartLockStatusRepository, management)

    @provider
    def provide_smart_lock_settings_repository(self, management: ManagementRepository) -> SmartLockSettingsRepository:
        return cast(SmartLockSettingsRepository, management)

    @provider
    def provide_sensor_suspensions_repository(self, management: ManagementRepository) -> SensorSuspensionsRepository:
        return cast(SensorSuspensionsRepository, management)

    @provider
    def provide_reader_quick_locking_repository(self, management: ManagementRepository) -> ReaderQuickLockingRepository:
        return cast(ReaderQuickLockingRepository, management)

    @provider
    def provide_activity_photo_repository(self, management: ManagementRepository) -> ActivityPhotoRepository:
        return cast(ActivityPhotoRepository, management)

    @provider
    def provide_activity_export_repository(self, management: ManagementRepository) -> ActivityExportRepository:
        return cast(ActivityExportRepository, management)

    @singleton
    @provider
    def provide_system_information_repository(self, management: ManagementRepository) -> SystemInformationRepository:
        return cast(SystemInformationRepository, management)

    @provider
    def provide_comfort_repository(self, management: ManagementRepository) -> ComfortRepository:
        return cast(ComfortRepository, management)

    @provider
    def provide_maintenance_history_repository(self, management: ManagementRepository) -> MaintenanceHistoryRepository:
        return cast(MaintenanceHistoryRepository, management)

    @singleton
    @provider
    def provide_svk_sound_repository(self, management: ManagementRepository) -> SvkSoundRepository:
        return cast(SvkSoundRepository, management)

    @singleton
    @provider
    def provide_doorbell_routing_repository(self, management: ManagementRepository) -> DoorbellRoutingRepository:
        return cast(DoorbellRoutingRepository, management)

    @singleton
    @provider
    def provide_conectame_status_repository(self, management: ManagementRepository) -> ConectameStatusRepository:
        return cast(ConectameStatusRepository, management)

    @singleton
    @provider
    def provide_installation_alias_repository(self, management: ManagementRepository) -> InstallationAliasRepository:
        return cast(InstallationAliasRepository, management)

    @singleton
    @provider
    def provide_contact_language_repository(self, management: ManagementRepository) -> ContactLanguageRepository:
        return cast(ContactLanguageRepository, management)

    @singleton
    @provider
    def provide_action_plan_repository(self, management: ManagementRepository) -> ActionPlanRepository:
        return cast(ActionPlanRepository, management)

    @singleton
    @provider
    def provide_long_term_schedule_repository(self, management: ManagementRepository) -> LongTermScheduleRepository:
        return cast(LongTermScheduleRepository, management)

    @singleton
    @provider
    def provide_incident_history_repository(self, management: ManagementRepository) -> IncidentHistoryRepository:
        return cast(IncidentHistoryRepository, management)

    @singleton
    @provider
    def provide_invoice_repository(self, management: ManagementRepository) -> InvoiceRepository:
        return cast(InvoiceRepository, management)

    @singleton
    @provider
    def provide_contract_repository(self, management: ManagementRepository) -> ContractRepository:
        return cast(ContractRepository, management)

    @singleton
    @provider
    def provide_wifi_signal_repository(self, management: ManagementRepository) -> WifiSignalRepository:
        return cast(WifiSignalRepository, management)

    @singleton
    @provider
    def provide_remote_revision_report_repository(self, management: ManagementRepository) -> RemoteRevisionReportRepository:
        return cast(RemoteRevisionReportRepository, management)

    @singleton
    @provider
    def provide_codewords_repository(self, management: ManagementRepository) -> CodewordsRepository:
        """Private credentials reuse the exact existing session and request pacing."""
        return cast(CodewordsRepository, management)

    @singleton
    @provider
    def provide_terminals_repository(self, management: ManagementRepository) -> TerminalsRepository:
        """Private terminal reads reuse the existing entry's paced client."""
        return cast(TerminalsRepository, management)

    @singleton
    @provider
    def provide_visit_repository(self, management: ManagementRepository) -> VisitRepository:
        return cast(VisitRepository, management)

    @singleton
    @provider
    def provide_battery_repository(self, management: ManagementRepository) -> BatteryRepository:
        return cast(BatteryRepository, management)

    @singleton
    @provider
    def provide_user_pin_repository(self, management: ManagementRepository) -> UserPinRepository:
        """Private PIN shares the existing entry's session, pacing and admission."""
        return cast(UserPinRepository, management)

    @singleton
    @provider
    def provide_protected_key_repository(self, management: ManagementRepository) -> ProtectedKeyRepository:
        return cast(ProtectedKeyRepository, management)

    @singleton
    @provider
    def provide_inbox_read_state_repository(self, management: ManagementRepository) -> InboxReadStateRepository:
        return cast(InboxReadStateRepository, management)

    @singleton
    @provider
    def provide_camera_client(
        self, session_manager: SessionManager, file_manager: FileManager,
        profile: ProfileContext, notifications: PhotoNotifications,
    ) -> CameraClient:
        """Provide CameraClient with graph-owned managers."""
        return CameraClient(
            session_manager=session_manager, file_manager=file_manager,
            profile_context=profile, notifications=notifications if self._push_enabled else None,
        )

    @singleton
    @provider
    def provide_auth_repository(self, auth_client: AuthClient) -> AuthRepository:
        """Provide AuthRepository instance."""
        return AuthRepositoryImpl(auth_client)

    @singleton
    @provider
    def provide_installation_repository(
        self, installation_client: InstallationClient, file_manager: FileManager
    ) -> InstallationRepository:
        """Provide InstallationRepository with graph-owned file storage."""
        return InstallationRepositoryImpl(
            installation_client, file_manager=file_manager
        )

    @singleton
    @provider
    def provide_alarm_repository(self, alarm_client: AlarmClient) -> AlarmRepository:
        """Provide AlarmRepository instance."""
        return AlarmRepositoryImpl(alarm_client)

    @singleton
    @provider
    def provide_camera_repository(self, camera_client: CameraClient) -> CameraRepository:
        """Provide CameraRepository instance."""
        return CameraRepositoryImpl(camera_client)

    @singleton
    @provider
    def provide_auth_use_case(
        self,
        auth_repository: AuthRepository,
        session_persistence: AuthSessionPersistence,
    ) -> AuthUseCase:
        """Provide AuthUseCase with explicit session persistence policy."""
        return AuthUseCaseImpl(
            auth_repository,
            session_persistence,
        )

    @singleton
    @provider
    def provide_installation_use_case(self, installation_repository: InstallationRepository) -> InstallationUseCase:
        """Provide InstallationUseCase instance."""
        return InstallationUseCaseImpl(installation_repository)

    @singleton
    @provider
    def provide_alarm_use_case(self, alarm_repository: AlarmRepository, installation_repository: InstallationRepository) -> AlarmUseCase:
        """Provide AlarmUseCase instance."""
        return AlarmUseCaseImpl(alarm_repository, installation_repository)

    @singleton
    @provider
    def provide_get_installation_devices_use_case(self, installation_repository: InstallationRepository) -> GetInstallationDevicesUseCase:
        """Provide GetInstallationDevicesUseCase instance."""
        return GetInstallationDevicesUseCaseImpl(installation_repository)

    @singleton
    @provider
    def provide_refresh_camera_images_use_case(self, camera_repository: CameraRepository, installation_repository: InstallationRepository) -> RefreshCameraImagesUseCase:
        """Provide RefreshCameraImagesUseCase instance."""
        return RefreshCameraImagesUseCaseImpl(camera_repository, installation_repository)

    @singleton
    @provider
    def provide_create_dummy_camera_images_use_case(
        self,
        installation_repository: InstallationRepository,
        placeholder_store: CameraPlaceholderStore,
    ) -> CreateDummyCameraImagesUseCase:
        """Provide dummy image use case with graph-owned file storage."""
        return CreateDummyCameraImagesUseCaseImpl(
            installation_repository, placeholder_store=placeholder_store
        )

    @singleton
    @provider
    def provide_camera_placeholder_store(
        self, file_manager: FileManager,
    ) -> CameraPlaceholderStore:
        """Own the local camera storage adapter for this entry."""
        return LocalCameraPlaceholderStore(file_manager)

    @singleton
    @provider
    def provide_profile_context(self) -> ProfileContext:
        return ProfileContext()

    @singleton
    @provider
    def provide_photo_notifications(self) -> PhotoNotifications:
        return PhotoNotifications()
