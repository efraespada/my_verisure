"""Register the bundled administrator panel without provider activity.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

import json
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

_STATIC = "/my_verisure_frontend"
_PANEL = "my-verisure"
_DATA_STATIC = "my_verisure_frontend_registered"
_FILES = Path(__file__).parent / "frontend"


async def async_setup_management_panel(hass: HomeAssistant) -> None:
    """Use component lifetime; entry reloads do not recreate paths or tasks."""
    if "frontend" not in hass.config.components:
        return
    if not hass.data.get(_DATA_STATIC):
        await hass.http.async_register_static_paths([StaticPathConfig(_STATIC, str(_FILES), False)])
        hass.data[_DATA_STATIC] = True
    if frontend.async_panel_exists(hass, _PANEL):
        panel = hass.data[frontend.DATA_PANELS][_PANEL]
        if (panel.config or {}).get("_panel_custom", {}).get("name") != "my-verisure-panel":
            raise ValueError("My Verisure panel path is already owned by another component")
        return
    version = await hass.async_add_executor_job(_version)
    # Keep HA's Configure/options and private reconfiguration entry points.
    # Associating this partial panel with the integration replaces Configure.
    await panel_custom.async_register_panel(
        hass, frontend_url_path=_PANEL, webcomponent_name="my-verisure-panel",
        sidebar_title="My Verisure", sidebar_icon="mdi:shield-home-outline",
        module_url=f"{_STATIC}/panel.js?v={version}", require_admin=True,
    )


def _version() -> str:
    return str(json.loads((_FILES / "version.json").read_text(encoding="utf-8"))["sha256"])
