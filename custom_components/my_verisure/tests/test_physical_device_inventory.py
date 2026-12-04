"""Verify physical devices through Home Assistant's registry."""

import logging

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant.common import MockConfigEntry

from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.device import async_setup_device
from custom_components.my_verisure.device_inventory import async_track_physical_devices


def _snapshot(installation: str, *rows: dict) -> dict:
    return {"detailed_installation": {"installation": {
        "numinst": installation, "devices": list(rows),
    }}}


def _device(family: str, *, name: str = "Shared name", identity: str = "unit") -> dict:
    return {
        "id": identity, "id_service": "alarm", "type": family, "name": name,
        "is_active": False, "remote_use": None, "serial_number": "private-serial",
    }


async def test_registers_inventory_and_preserves_user_settings_on_partial_updates(hass):
    """Names, disabled remote access and incomplete responses cannot split or remove devices."""
    entry = MockConfigEntry(domain=DOMAIN, data={"installation_id": "first"})
    entry.add_to_hass(hass)
    await async_setup_device(hass, entry)
    coordinator = DataUpdateCoordinator(hass, logging.getLogger(__name__), name="test")
    registry = dr.async_get(hass)
    hub = registry.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    assert hub
    families = ("YP", "YR", "contact", "panel", "reader", "siren", "new_type")
    coordinator.async_set_updated_data(_snapshot("first", *map(_device, families)))
    async_track_physical_devices(hass, entry, coordinator)

    physical = [row for row in dr.async_entries_for_config_entry(registry, entry.entry_id)
                if row.via_device_id == hub.id]
    assert len(physical) == len(families)
    assert all(row.serial_number is None for row in physical)
    reader = next(row for row in physical if row.model == "reader")
    registry.async_update_device(reader.id, name_by_user="Local override")
    coordinator.async_set_updated_data(_snapshot("first", _device("reader", name="Remote rename")))
    current = registry.async_get(reader.id)
    assert current is not None
    assert current.name == "Remote rename"
    assert current.name_by_user == "Local override"
    assert len(dr.async_entries_for_config_entry(registry, entry.entry_id)) == len(families) + 1


async def test_late_devices_are_scoped_and_ambiguous_rows_are_ignored(hass):
    """A missing list at startup can recover independently for each installation."""
    registry = dr.async_get(hass)
    snapshots = []
    for installation in ("first", "second"):
        entry = MockConfigEntry(domain=DOMAIN, data={"installation_id": installation})
        entry.add_to_hass(hass)
        await async_setup_device(hass, entry)
        coordinator = DataUpdateCoordinator(
            hass, logging.getLogger(__name__), name="test",
        )
        async_track_physical_devices(hass, entry, coordinator)
        coordinator.async_set_updated_data(_snapshot("other", _device("foreign")))
        coordinator.async_set_updated_data(_snapshot(
            installation, _device("contact"), _device("contact"), _device("reader"),
        ))
        devices = dr.async_entries_for_config_entry(registry, entry.entry_id)
        assert len(devices) == 2  # Hub and the unambiguous reader
        snapshots.append(next(row.id for row in devices if row.model == "reader"))
    assert len(set(snapshots)) == 2


def test_malformed_inventory_rows_never_create_physical_devices():
    from custom_components.my_verisure.core.application.device_inventory import physical_inventory

    bad_list = {"detailed_installation": {"installation": {"numinst": "test", "devices": None}}}
    assert physical_inventory(bad_list, "test") == ()
    assert physical_inventory(_snapshot("test", None, {"type": "MG"}, {"id_service": "1", "type": "MG"}), "test") == ()


async def test_tracking_without_installation_hub_is_a_no_op(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={"installation_id": "test"})
    entry.add_to_hass(hass)
    coordinator = DataUpdateCoordinator(hass, logging.getLogger(__name__), name="test")
    coordinator.async_set_updated_data(_snapshot("test", _device("MG")))
    async_track_physical_devices(hass, entry, coordinator)
    assert not dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
