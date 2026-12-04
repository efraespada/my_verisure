"""Home Assistant options flow coverage."""

import json
from pathlib import Path

import probatio
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.my_verisure.core.const import (
    CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL,
    CONF_AUTOMATION_ACTIONS,
    CONF_DEV_MODE,
    CONF_PUSH_ENABLED,
    CONF_NOTIFICATION_OBSERVATION,
    CONF_PUSH_STATE_REFRESH,
    CONF_EXTERNAL_PHOTO_UPDATES,
    CONF_ADVANCED_EVENT_BUS,
    CONF_INSTALLATION_ID,
    CONF_MANAGEMENT_ENABLED,
    CONF_SCAN_INTERVAL,
    CONF_USER,
    DOMAIN,
)


@pytest.mark.homeassistant
@pytest.mark.asyncio
async def test_options_flow_persists_scan_and_runtime_options(
    hass, enable_custom_integrations
):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Existing",
        data={
            CONF_INSTALLATION_ID: "home-1",
            CONF_USER: "[REDACTED]",
            "password": "[REDACTED]",
            CONF_SCAN_INTERVAL: 15,
        },
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_SCAN_INTERVAL: 5,
            CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL: True,
            CONF_DEV_MODE: True,
            CONF_PUSH_ENABLED: True,
        },
    )

    assert result["type"] == "create_entry"
    assert result["data"] == {
        CONF_SCAN_INTERVAL: 5,
        CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL: True,
        CONF_DEV_MODE: True,
        CONF_PUSH_ENABLED: True,
        CONF_NOTIFICATION_OBSERVATION: True,
        CONF_PUSH_STATE_REFRESH: False,
        CONF_EXTERNAL_PHOTO_UPDATES: False,
        CONF_ADVANCED_EVENT_BUS: False,
        CONF_MANAGEMENT_ENABLED: False,
        CONF_AUTOMATION_ACTIONS: [],
    }


async def test_automation_options_start_with_no_write_grants(hass, enable_custom_integrations):
    from custom_components.my_verisure.core.application.management_access import AUTOMATION_WRITE_ACTIONS

    entry = MockConfigEntry(domain=DOMAIN, data={CONF_INSTALLATION_ID: "test"})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    defaults = result["data_schema"]({})
    assert defaults[CONF_AUTOMATION_ACTIONS] == []
    option = next(key for key in result["data_schema"].schema if key.schema == CONF_AUTOMATION_ACTIONS)
    selector = result["data_schema"].schema[option]
    assert selector.config["multiple"] is True
    assert selector.config["custom_value"] is False
    assert selector.config["translation_key"] == "automation_management_actions"
    assert set(selector.config["options"]) == {action.value for action in AUTOMATION_WRITE_ACTIONS}
    assert dict(entry.options) == {}


async def test_automation_opt_in_is_persisted_restored_and_explicitly_revocable(hass, enable_custom_integrations):
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_INSTALLATION_ID: "test"}, options={"unrelated_option": "keep"},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    saved = await hass.config_entries.options.async_configure(result["flow_id"], {
        CONF_MANAGEMENT_ENABLED: True,
        CONF_AUTOMATION_ACTIONS: ["rename_key", "rename_device", "rename_key"],
    })
    assert saved["type"] == "create_entry"
    assert saved["data"][CONF_AUTOMATION_ACTIONS] == ["rename_device", "rename_key"]
    assert saved["data"]["unrelated_option"] == "keep"
    reopened = await hass.config_entries.options.async_init(entry.entry_id)
    assert reopened["data_schema"]({})[CONF_AUTOMATION_ACTIONS] == ["rename_device", "rename_key"]
    revoked = await hass.config_entries.options.async_configure(reopened["flow_id"], {CONF_AUTOMATION_ACTIONS: []})
    assert revoked["data"][CONF_AUTOMATION_ACTIONS] == []
    assert revoked["data"][CONF_MANAGEMENT_ENABLED] is True


@pytest.mark.parametrize("stored", [None, "rename_key", ["unknown"], ["list_keys"], ["send_key_rename_sms"]])
async def test_malformed_stored_automation_permissions_show_no_grants(hass, enable_custom_integrations, stored):
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_INSTALLATION_ID: "test"}, options={CONF_AUTOMATION_ACTIONS: stored},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["data_schema"]({})[CONF_AUTOMATION_ACTIONS] == []
    assert entry.options[CONF_AUTOMATION_ACTIONS] == stored


@pytest.mark.parametrize("selected", ["rename_key", ["unknown"], ["list_keys"], ["confirm_key_rename"], [False]])
async def test_options_reject_unlisted_automation_actions(hass, enable_custom_integrations, selected):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_INSTALLATION_ID: "test"})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    with pytest.raises(probatio.Invalid):
        await hass.config_entries.options.async_configure(result["flow_id"], {CONF_AUTOMATION_ACTIONS: selected})
    assert dict(entry.options) == {}


async def test_oversized_automation_selection_is_recoverable_without_persisting(hass, enable_custom_integrations):
    from custom_components.my_verisure.core.application.management_access import AUTOMATION_WRITE_ACTIONS

    entry = MockConfigEntry(domain=DOMAIN, data={CONF_INSTALLATION_ID: "test"})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    rejected = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_AUTOMATION_ACTIONS: ["rename_key"] * (len(AUTOMATION_WRITE_ACTIONS) + 1)},
    )
    assert rejected["type"] == "form"
    assert rejected["errors"] == {"base": "invalid_automation_actions"}
    assert dict(entry.options) == {}
    recovered = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_AUTOMATION_ACTIONS: []},
    )
    assert recovered["type"] == "create_entry"
    assert recovered["data"][CONF_AUTOMATION_ACTIONS] == []


@pytest.mark.parametrize("path", ["strings.json", "translations/en.json", "translations/es.json"])
def test_automation_choices_and_intervention_have_complete_translations(path):
    from custom_components.my_verisure.core.application.management_access import AUTOMATION_WRITE_ACTIONS

    resource = json.loads((Path(__file__).parents[1] / path).read_text())
    labels = resource["selector"]["automation_management_actions"]["options"]
    assert set(labels) == {action.value for action in AUTOMATION_WRITE_ACTIONS}
    assert all(isinstance(label, str) and label for label in labels.values())
    assert resource["options"]["step"]["init"]["data"][CONF_AUTOMATION_ACTIONS]
    assert resource["options"]["error"]["invalid_automation_actions"]
    assert resource["exceptions"]["management_intervention_required"]["message"]
