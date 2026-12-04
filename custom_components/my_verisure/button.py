"""Button entities for My Verisure integration."""

import logging
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .core.const import DOMAIN
from .coordinator import MyVerisureDataUpdateCoordinator
from .device import get_device_info
from .core.application.management import ManagementAction
from .management_entities import DeviceManagementEntity, async_discover_controls
from .panel_management_entities import PanelManagementEntity, async_discover_panel_controls
from .routine_management_entities import (
    ConectameEditorButton, LegacyProgramEditorButton, RoutineManagementEntity, SmartRoutineEditorButton, async_discover_routine_controls,
)
from .history_management_entities import async_discover_history_reads
from .contact_entities import ContactReadButton, async_discover_contact_controls
from .remote_revision_entities import RemoteRevisionButton, RemoteRevisionReportButton, async_discover_remote_revision
from .legacy_users_entities import async_discover_legacy_users
from .partitioned_users_entities import PartitionedUsersButton
from .invoices_entities import InvoicesButton
from .contract_document_entities import ContractDocumentButton
from .wifi_signal_entities import WifiSignalButton
from .connected_camera_inventory_entities import ConnectedCameraInventoryButton
from .smart_lock_status_entities import async_discover_smart_lock_status
from .smart_lock_settings_entities import SmartLockSettingsButton
from .sensor_suspensions_entities import SensorSuspensionsButton
from .system_information_entities import SystemInformationButton
from .comfort_entities import ComfortButton
from .maintenance_history_entities import MaintenanceHistoryButton
from .svk_sound_entities import async_discover_svk_sound
from .doorbell_routing_entities import DoorbellRoutingButton
from .reader_quick_locking_entities import ReaderQuickLockingButton
from .credential_recovery import CredentialRecoveryButton, credential_recovery_available
from .conectame_status_entities import ConectameStatusButton
from .panel_exceptions_entities import PanelExceptionsButton
from .panel_power_entities import PanelPowerButton
from .installation_alias_entities import InstallationAliasButton
from .contact_language_entities import ContactLanguageButton
from .action_plan_entities import ActionPlanOverviewButton
from .long_term_schedule_entities import LongTermScheduleButton
from .private_installation_entities import async_discover_private_device_links, async_discover_private_installation_link
from .keyring import async_discover_key_controls


class RoutineReadButton(RoutineManagementEntity, ButtonEntity):
    """Read one entitled source explicitly, through the shared admin action."""

    read_control = True

    async def async_press(self) -> None:
        await self.execute({"variant": self.source})


class PanelDelayReadButton(PanelManagementEntity, ButtonEntity):
    """Explicitly read panel times through the shared administrator action."""

    read_control = True

    async def async_press(self) -> None:
        await self.execute({})

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"observation": self.coordinator.management_panel_settings().get("read", {})}


class DeviceProgramButton(DeviceManagementEntity, ButtonEntity):
    """Read participation through the same scoped action used by the panel."""

    controls = {"read_program": ManagementAction.GET_SENSOR_MODES}

    async def async_press(self) -> None:
        await self.execute({})

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the program read even when no write controls are permitted."""
        settings = self.coordinator.management_device_settings(self.reference)
        return {"settings": {key: settings[key] for key in ("partial_day", "partial_night", "total") if key in settings}}

_LOGGER = logging.getLogger(__name__)


class RefreshCameraImagesButton(CoordinatorEntity, ButtonEntity):
    """Button entity for refreshing camera images."""

    def __init__(
        self,
        coordinator: MyVerisureDataUpdateCoordinator,
        installation_id: str,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the refresh camera images button."""
        super().__init__(coordinator)
        self._coordinator = coordinator
        self._installation_id = installation_id
        self._attr_name = "Refresh Camera Images"
        self._attr_unique_id = f"{config_entry.entry_id}_refresh_camera_images"
        self._attr_device_info = get_device_info(config_entry)
        # Track if button is currently executing
        self._is_executing = False

    async def async_press(self) -> None:
        """Handle the button press."""
        if self._is_executing:
            _LOGGER.warning("Button is already executing, ignoring press")
            return
            
        _LOGGER.warning("Refreshing camera images...")
        
        # Set executing state
        self._is_executing = True
        self.async_write_ha_state()
        
        try:
            await self.hass.services.async_call(
                DOMAIN,
                "refresh_camera_images",
                {"installation_id": self._installation_id},
                blocking=True,
                context=self._context,
            )
            _LOGGER.debug("Camera images refresh service called successfully")
        except Exception:
            _LOGGER.error("Failed to refresh camera images")
            raise
        finally:
            self._is_executing = False
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Button is available only if coordinator is working and not currently executing
        return self.coordinator.last_update_success and not self._is_executing

    @property
    def extra_state_attributes(self):
        """Return additional state attributes."""
        return {
            "action": "refresh_camera_images",
            "description": "Refresh images from all Verisure cameras",
            "is_executing": self._is_executing,
        }

    def clear_executing_state(self) -> None:
        """Clear the executing state and update the entity."""
        self._is_executing = False
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        # Register with coordinator for state updates
        self._coordinator.register_button(self)
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Verisure button entities."""
    coordinator: MyVerisureDataUpdateCoordinator = config_entry.runtime_data
    if credential_recovery_available(config_entry):
        async_add_entities([CredentialRecoveryButton(config_entry)])
    async_discover_controls(hass, config_entry, async_add_entities, DeviceProgramButton)
    async_discover_panel_controls(hass, config_entry, async_add_entities, PanelDelayReadButton)
    async_discover_routine_controls(hass, config_entry, async_add_entities, RoutineReadButton)
    async_discover_routine_controls(hass, config_entry, async_add_entities, ConectameEditorButton)
    async_discover_routine_controls(hass, config_entry, async_add_entities, SmartRoutineEditorButton)
    async_discover_routine_controls(hass, config_entry, async_add_entities, LegacyProgramEditorButton)
    async_discover_history_reads(hass, config_entry, async_add_entities)
    async_discover_contact_controls(hass, config_entry, async_add_entities, ContactReadButton)
    async_discover_remote_revision(hass, config_entry, async_add_entities, RemoteRevisionButton)
    async_discover_remote_revision(hass, config_entry, async_add_entities, RemoteRevisionReportButton)
    async_discover_legacy_users(config_entry, async_add_entities)
    async_discover_private_installation_link(config_entry, async_add_entities, PartitionedUsersButton)
    async_discover_private_installation_link(config_entry, async_add_entities, InvoicesButton)
    async_discover_private_installation_link(config_entry, async_add_entities, ContractDocumentButton)
    async_discover_private_installation_link(config_entry, async_add_entities, WifiSignalButton)
    async_discover_private_installation_link(config_entry, async_add_entities, LongTermScheduleButton)
    async_discover_private_installation_link(config_entry, async_add_entities, ActionPlanOverviewButton)
    async_discover_private_installation_link(config_entry, async_add_entities, ContactLanguageButton)
    async_discover_private_installation_link(config_entry, async_add_entities, InstallationAliasButton)
    async_discover_private_installation_link(config_entry, async_add_entities, ConnectedCameraInventoryButton)
    async_discover_smart_lock_status(config_entry, async_add_entities)
    async_discover_private_device_links(config_entry, async_add_entities, SmartLockSettingsButton)
    async_discover_private_device_links(config_entry, async_add_entities, SensorSuspensionsButton,
                                        installation_without_devices=True)
    async_discover_private_installation_link(config_entry, async_add_entities, SystemInformationButton)
    async_discover_private_installation_link(config_entry, async_add_entities, ComfortButton)
    async_discover_private_installation_link(config_entry, async_add_entities, MaintenanceHistoryButton)
    async_discover_svk_sound(config_entry, async_add_entities)
    async_discover_private_device_links(config_entry, async_add_entities, DoorbellRoutingButton)
    async_discover_private_device_links(config_entry, async_add_entities, ReaderQuickLockingButton)
    async_discover_private_installation_link(config_entry, async_add_entities, ConectameStatusButton)
    async_discover_private_installation_link(config_entry, async_add_entities, PanelPowerButton)
    async_discover_private_installation_link(config_entry, async_add_entities, PanelExceptionsButton)
    async_discover_key_controls(hass, config_entry, async_add_entities)
    
    # Wait for coordinator data to be available
    if not coordinator.data:
        _LOGGER.warning("Coordinator data not available yet")
        return

    buttons = []
    
    # Get installation ID from coordinator data
    installation_id = coordinator.data.get("installation_id")
    if installation_id:
        # Create refresh camera images button
        refresh_button = RefreshCameraImagesButton(
            coordinator, installation_id, config_entry
        )
        buttons.append(refresh_button)
        _LOGGER.info("Created refresh camera images button")

    if buttons:
        async_add_entities(buttons)
        _LOGGER.info("Added %d Verisure button entities", len(buttons))
    else:
        _LOGGER.info("No button entities created")
