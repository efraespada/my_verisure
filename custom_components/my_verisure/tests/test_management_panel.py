"""Verify local panel registration, isolation and bundle delivery.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from unittest.mock import AsyncMock, patch

from homeassistant.components import frontend
from homeassistant.setup import async_setup_component
import pytest

from custom_components.my_verisure.management_panel import async_setup_management_panel


async def test_headless_component_does_not_create_frontend_tasks(hass):
    await async_setup_management_panel(hass)
    assert not frontend.async_panel_exists(hass, "my-verisure")


async def test_panel_is_admin_only_and_registration_is_idempotent(hass):
    assert await async_setup_component(hass, "http", {})
    hass.config.components.add("frontend")
    with patch.object(hass.http, "async_register_static_paths", new_callable=AsyncMock) as paths:
        await async_setup_management_panel(hass)
        await async_setup_management_panel(hass)
        assert paths.await_count == 1
        config = paths.call_args.args[0][0]
        assert config.url_path == "/my_verisure_frontend" and config.cache_headers is False
        panel = hass.data[frontend.DATA_PANELS]["my-verisure"]
        assert panel.require_admin is True
        # A domain configuration panel replaces HA's native Configure/options
        # entry point. This settings slice must preserve that private flow.
        assert panel.config_panel_domain is None
        assert panel.config["_panel_custom"]["name"] == "my-verisure-panel"
        assert panel.config["_panel_custom"]["module_url"].startswith("/my_verisure_frontend/panel.js?v=")
        frontend.async_remove_panel(hass, "my-verisure")
        await async_setup_management_panel(hass)
        assert paths.await_count == 1


async def test_frontend_assets_are_served_without_account_data(hass, hass_client):
    assert await async_setup_component(hass, "http", {})
    hass.config.components.add("frontend")
    await async_setup_management_panel(hass)
    client = await hass_client()
    response = await client.get("/my_verisure_frontend/panel.js")
    assert response.status == 200
    assert "my-verisure-panel" in await response.text()


async def test_panel_does_not_replace_another_component(hass):
    assert await async_setup_component(hass, "http", {})
    hass.config.components.add("frontend")
    frontend.async_register_built_in_panel(hass, "other", frontend_url_path="my-verisure")
    with pytest.raises(ValueError, match="already owned"):
        await async_setup_management_panel(hass)
