"""Private native Wi-Fi forms with bounded authority and single-use submission.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from typing import Any, TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
import probatio

from .core.api.exceptions import MyVerisureServiceBlockedError
from .core.application.management import ManagementAction, ManagementError, WifiNetwork
from .core.application.wifi_form import WifiFormScope
from .core.const import CONF_MANAGEMENT_ENABLED

if TYPE_CHECKING:
    from .coordinator import MyVerisureDataUpdateCoordinator


def _ssid_description(ssid: str) -> str:
    """HA renders description placeholders as Markdown; the SSID is plain text."""
    return "".join("\\" + character if character in r"\`*_{}[]()#+-.!<>|~" else character for character in ssid)


class WifiConfigFlow:
    """Own no network credentials, only one form lease and its expiry timer."""

    def __init__(self, hass: HomeAssistant, show_form: Callable[..., ConfigFlowResult], abort: Callable[..., ConfigFlowResult], on_expired: Callable[[], None] | None = None, entry: ConfigEntry | None = None) -> None:
        self._hass, self._show_form, self._abort = hass, show_form, abort
        self._scope: WifiFormScope | None = None
        self._timer: asyncio.TimerHandle | None = None
        self._ended = False
        self._read_done = False
        self._on_expired = on_expired
        self._entry_unsubscribe: Callable[[], None] | None = None
        self._close_handle: asyncio.Handle | None = None
        if entry is not None:
            @callback
            def changed() -> None:
                if entry.state is not ConfigEntryState.LOADED and self._close_handle is None:
                    # State callbacks iterate HA's listener list. Remove ours
                    # after that iteration so no other listener is skipped.
                    self._close_handle = self._hass.loop.call_soon(self._expire)
            self._entry_unsubscribe = entry.async_on_state_change(changed)

    @callback
    def close(self) -> None:
        self._scope = None
        self._ended = True
        if self._entry_unsubscribe is not None:
            self._entry_unsubscribe()
            self._entry_unsubscribe = None
        if self._close_handle is not None:
            self._close_handle.cancel()
            self._close_handle = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    @callback
    def _expire(self) -> None:
        self._close_handle = None
        self.close()
        if self._on_expired is not None:
            self._on_expired()

    def _admit(self, coordinator: MyVerisureDataUpdateCoordinator, has_input: bool) -> str | None:
        if coordinator.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True:
            self.close()
            return "management_disabled"
        if self._ended:
            return "wifi_form_expired"
        if self._scope is None and has_input:
            self.close()
            return "wifi_form_expired"
        try:
            context = coordinator.wifi_form_context()
            if self._scope is None:
                self._scope = WifiFormScope.open(context, coordinator.get_session_hash(), now=self._hass.loop.time(), generation=coordinator.wifi_form_generation())
                self._timer = self._hass.loop.call_at(self._scope.deadline, self._expire)
            self._scope.require(context, coordinator.get_session_hash(), now=self._hass.loop.time(), generation=coordinator.wifi_form_generation())
        except ManagementError:
            reason = "wifi_form_expired" if self._scope is not None else "wifi_installation_unavailable"
            self.close()
            return reason
        return None

    async def async_step(self, coordinator: MyVerisureDataUpdateCoordinator, step_id: str, user_input: Mapping[str, Any] | None) -> ConfigFlowResult:
        if reason := self._admit(coordinator, user_input is not None):
            return self._abort(reason=reason)
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                if set(user_input) != {"wifi_ssid", "wifi_passphrase", "wifi_confirm"}:
                    raise ValueError("Unsupported Wi-Fi fields")
                network = WifiNetwork(user_input["wifi_ssid"], user_input["wifi_passphrase"])
            except (TypeError, ValueError):
                errors["base"] = "wifi_invalid_network"
            else:
                if user_input["wifi_confirm"] is not True:
                    errors["wifi_confirm"] = "wifi_confirm_required"
                else:
                    scope = self._scope
                    self.close()
                    try:
                        response = await coordinator.async_manage_installation(
                            ManagementAction.SET_WIFI_CONFIGURATION, frozenset(), {"network": network}, wifi_scope=scope,
                        )
                        if not isinstance(response, Mapping) or set(response) != {"confirmed"} or response["confirmed"] is not True:
                            raise ManagementError("Wi-Fi confirmation is unavailable")
                    except MyVerisureServiceBlockedError:
                        return self._abort(reason="wifi_provider_blocked")
                    except asyncio.CancelledError:
                        raise
                    except Exception:
                        return self._abort(reason="wifi_change_unconfirmed")
                    return self._abort(reason="reconfigure_successful")
        return self._show_form(
            step_id=step_id,
            data_schema=probatio.Schema({
                probatio.Required("wifi_ssid"): TextSelector(),
                probatio.Required("wifi_passphrase"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                probatio.Required("wifi_confirm", default=False): bool,
            }), errors=errors,
        )

    async def async_read(self, coordinator: MyVerisureDataUpdateCoordinator, user_input: Mapping[str, Any] | None) -> ConfigFlowResult:
        """Return the bounded network name only in this private, expiring form."""
        if reason := self._admit(coordinator, user_input is not None):
            return self._abort(reason=reason)
        if user_input is not None or self._read_done:
            self.close()
            return self._abort(reason="wifi_read_closed" if user_input == {} else "wifi_form_expired")
        self._read_done = True
        scope = self._scope
        assert scope is not None
        try:
            response = await coordinator.async_manage_installation(ManagementAction.GET_WIFI_CONFIGURATION, frozenset(), {})
        except MyVerisureServiceBlockedError:
            self.close()
            return self._abort(reason="wifi_provider_blocked")
        except asyncio.CancelledError:
            self.close()
            raise
        except Exception:
            self.close()
            return self._abort(reason="wifi_read_unconfirmed")
        try:
            scope.require(coordinator.wifi_form_context(), coordinator.get_session_hash(), now=self._hass.loop.time(), generation=coordinator.wifi_form_generation())
            if self._ended:
                raise ManagementError("Private Wi-Fi form expired")
        except ManagementError:
            self.close()
            return self._abort(reason="wifi_form_expired")
        if (not isinstance(response, Mapping) or set(response) != {"ssid"}
            or not isinstance(ssid := response["ssid"], str) or not ssid.strip()
            or not ssid.isprintable() or len(ssid.encode()) > 32):
            self.close()
            return self._abort(reason="wifi_read_unconfirmed")
        return self._show_form(step_id="wifi_status", data_schema=probatio.Schema({}), description_placeholders={"ssid": _ssid_description(ssid)}, errors={})
