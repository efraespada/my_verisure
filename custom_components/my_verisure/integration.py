"""Home Assistant integration for My Verisure."""

from __future__ import annotations

import asyncio
from functools import partial

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from .core.const import DOMAIN, LOGGER
from .core.application.exceptions import MyVerisureError
from .coordinator import MyVerisureDataUpdateCoordinator
from .device import async_setup_device
from .device_inventory import async_track_physical_devices
from .management_services import async_setup_management_services, async_unload_management_services
from .management_websocket import async_setup_management_catalog
from .management_panel import async_setup_management_panel
from .remote_revision_download import RemoteRevisionDownload
from .connected_camera_inventory_view import ConnectedCameraInventoryView
from .smart_lock_status_view import SmartLockStatusView
from .smart_lock_settings_view import SmartLockSettingsView
from .sensor_suspensions_view import SensorSuspensionsView
from .activity_photo_view import ActivityPhotoView
from .system_information_view import SystemInformationView
from .comfort_view import ComfortThresholdsView, ComfortView
from .maintenance_history_view import MaintenanceHistoryView
from .activity_export_view import ActivityExportView
from .svk_sound_view import SvkSoundView
from .doorbell_routing_view import DoorbellRoutingView
from .reader_quick_locking_view import ReaderQuickLockingView
from .conectame_status_view import ConectameStatusView
from .installation_alias_view import InstallationAliasView
from .contact_language_view import ContactLanguageView
from .action_plan_overview_read import ActionPlanOverviewRead
from .legacy_users_read import LegacyUsersRead
from .partitioned_users_view import PartitionedUsersView
from .keyring_read import KeyActivityRead, KeyringRead
from .long_term_schedule_read import LongTermScheduleRead
from .incident_history_read import IncidentDetailRead, IncidentHistoryRead, IncidentImagesRead, IncidentOccupancyReportDownload
from .invoices_view import InvoiceDocumentView, InvoiceListView
from .contract_document_view import ContractDocumentView
from .wifi_signal_view import WifiSignalView
from .panel_exceptions_view import PanelExceptionsView
from .services import async_setup_services, async_unload_services

PLATFORMS: list[Platform] = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.SENSOR,
    Platform.CAMERA,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.TEXT,
    Platform.SWITCH,
    Platform.SELECT,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up My Verisure from a config entry."""
    LOGGER.info("Setting up My Verisure integration")

    coordinator = await hass.async_add_executor_job(
        partial(MyVerisureDataUpdateCoordinator, hass, entry)
    )

    try:
        # Load session asynchronously
        await coordinator.async_load_session()

        # Check if we have a session (even if expired or empty)
        if coordinator.get_session_hash() is None:
            LOGGER.info("No session found — will attempt authentication on first update")
        elif not coordinator.has_valid_session():
            LOGGER.info("Session expired — automatic refresh will be attempted on updates")
        else:
            LOGGER.info("Valid session found — integration ready")

        # Try to load cached data before attempting first refresh
        cached_data = await coordinator.async_load_alarm_info()

        try:
            await coordinator.async_config_entry_first_refresh()
        except asyncio.CancelledError:
            raise
        except ConfigEntryAuthFailed:
            LOGGER.error("Authentication failed - invalid credentials")
            raise
        except MyVerisureError:
            raise
        except Exception:
            # If first refresh fails but we have cached data, use it and continue
            if cached_data:
                LOGGER.warning(
                    "First refresh failed; using cached data and retrying later"
                )
                coordinator.data = cached_data
            else:
                LOGGER.error("First refresh failed and no cached data is available")
                raise

        entry.runtime_data = coordinator

        hass.data.setdefault(DOMAIN, {})

        # Set up the device
        await async_setup_device(hass, entry)

        # Set up all platforms for this device/entry
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        async_track_physical_devices(hass, entry, coordinator)

        # Attach consumers before accepting fresh public events. Startup backlog
        # must not be replayed as new activity when platforms become ready.
        notification_hub = getattr(coordinator, "notification_hub", None)
        if notification_hub is not None:
            notification_hub.activate()

        # Set up services (only once)
        if not hass.data[DOMAIN].get("services_setup"):
            await async_setup_services(hass)
            async_setup_management_services(hass)
            hass.data[DOMAIN]["services_setup"] = True

        # Update options
        entry.async_on_unload(entry.add_update_listener(update_listener))

        return True

    except BaseException:
        await coordinator.async_cleanup()
        raise


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the My Verisure component."""
    hass.data.setdefault(DOMAIN, {})
    async_setup_management_catalog(hass)
    hass.http.register_view(RemoteRevisionDownload(hass))
    hass.http.register_view(KeyringRead(hass))
    hass.http.register_view(KeyActivityRead(hass))
    hass.http.register_view(LegacyUsersRead(hass))
    hass.http.register_view(PartitionedUsersView(hass))
    hass.http.register_view(LongTermScheduleRead(hass))
    hass.http.register_view(ActionPlanOverviewRead(hass))
    hass.http.register_view(ContactLanguageView(hass))
    hass.http.register_view(InstallationAliasView(hass))
    hass.http.register_view(ConnectedCameraInventoryView(hass))
    hass.http.register_view(SmartLockStatusView(hass))
    hass.http.register_view(SmartLockSettingsView(hass))
    hass.http.register_view(SensorSuspensionsView(hass))
    hass.http.register_view(ActivityPhotoView(hass))
    hass.http.register_view(SystemInformationView(hass))
    hass.http.register_view(ComfortView(hass))
    hass.http.register_view(ComfortThresholdsView(hass))
    hass.http.register_view(MaintenanceHistoryView(hass))
    hass.http.register_view(ActivityExportView(hass))
    hass.http.register_view(SvkSoundView(hass))
    hass.http.register_view(DoorbellRoutingView(hass))
    hass.http.register_view(ReaderQuickLockingView(hass))
    hass.http.register_view(ConectameStatusView(hass))
    hass.http.register_view(IncidentHistoryRead(hass))
    hass.http.register_view(InvoiceListView(hass))
    hass.http.register_view(InvoiceDocumentView(hass))
    hass.http.register_view(ContractDocumentView(hass))
    hass.http.register_view(WifiSignalView(hass))
    hass.http.register_view(PanelExceptionsView(hass))
    hass.http.register_view(IncidentDetailRead(hass))
    hass.http.register_view(IncidentImagesRead(hass))
    hass.http.register_view(IncidentOccupancyReportDownload(hass))
    await async_setup_management_panel(hass)
    return True


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options update."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload My Verisure config entry."""
    LOGGER.info("Unloading My Verisure integration")

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        return False

    coordinator = getattr(entry, "runtime_data", None)
    if isinstance(coordinator, MyVerisureDataUpdateCoordinator):
        await coordinator.async_cleanup()
    entry.runtime_data = None

    # Each coordinator owns its composition root; no global dependency graph
    # needs to be cleared during entry unload.

    remaining_entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.entry_id != entry.entry_id
    ]
    if not remaining_entries:
        await async_unload_services(hass)
        async_unload_management_services(hass)
        hass.data.pop(DOMAIN, None)

    return True
