"""Exercise native Core reauthentication through both Verisure entry points."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry, ConfigEntryDisabler
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import TextSelectorType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.my_verisure.core.application.exceptions import MyVerisureConnectionError, MyVerisureError
from custom_components.my_verisure.core.application.models.auth import AuthResult
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.use_cases.interfaces.installation_use_case import InstallationUseCase
from custom_components.my_verisure.credential_recovery import CredentialRecoveryButton, credential_recovery_available, start_credential_recovery
from custom_components.my_verisure.management_websocket import async_setup_management_catalog, management_catalog
from .test_ha_lifecycle import _FakeAuthUseCase, _FakeRoot


@pytest.fixture
def recovery_entry(hass, enable_custom_integrations):
    entry = MockConfigEntry(domain=DOMAIN, title="Synthetic installation", data={
        "user": "synthetic-configured-login", "password": "synthetic-previous-password", "installation_id": "home-1",
    })
    entry.add_to_hass(hass)
    return entry


async def test_panel_and_native_button_open_one_core_repair_without_login(hass, hass_ws_client, hass_admin_user, recovery_entry):
    async_setup_management_catalog(hass)
    button = CredentialRecoveryButton(recovery_entry)
    button.hass = hass
    assert button.available and button.unique_id.startswith(recovery_entry.entry_id)
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    button.async_set_context(Context(user_id=hass_admin_user.id, parent_id="automation"))
    with pytest.raises(HomeAssistantError):
        await button.async_press()

    ws = await hass_ws_client(hass)
    with patch("custom_components.my_verisure.config_flow.build_my_verisure_composition_root") as transport:
        await ws.send_json_auto_id({"type": "my_verisure/credentials/recover", "config_entry_id": recovery_entry.entry_id})
        assert (await ws.receive_json())["success"]
        await hass.async_block_till_done()
        button.async_set_context(Context(user_id=hass_admin_user.id))
        await button.async_press()
        await hass.async_block_till_done()
        [flow] = list(recovery_entry.async_get_active_flows(hass, {SOURCE_REAUTH}))
        assert flow["step_id"] == "reauth_confirm"
        assert not transport.called
    assert management_catalog(hass, None)["entries"][0]["credential_recovery"] is True
    assert "synthetic-configured-login" not in repr(flow) and "synthetic-previous-password" not in repr(flow)


async def test_recovery_rejects_bad_actor_entry_and_supplied_secret(
    hass, hass_ws_client, hass_read_only_access_token, hass_admin_user, recovery_entry, caplog,
):
    async_setup_management_catalog(hass)
    guest = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    ws = await hass_ws_client(hass)
    msg = {"type": "my_verisure/credentials/recover", "config_entry_id": recovery_entry.entry_id}
    await guest.send_json_auto_id(msg)
    assert not (await guest.receive_json())["success"]
    for bad in [{"config_entry_id": None}, {"config_entry_id": "x" * 129}, {"password": "synthetic-extra-secret"},
                {"config_entry_id": "unrelated-entry"}]:
        await ws.send_json_auto_id({**msg, **bad})
        result = await ws.receive_json()
        assert not result["success"] and "synthetic-extra-secret" not in repr(result) + caplog.text
    other = MockConfigEntry(domain="another", data=recovery_entry.data)
    assert not credential_recovery_available(other)
    disabled = MockConfigEntry(domain=DOMAIN, data=recovery_entry.data, disabled_by=ConfigEntryDisabler.USER)
    assert not credential_recovery_available(disabled)
    assert not credential_recovery_available(None)
    with (patch.object(ConfigEntry, "async_get_active_flows", return_value=["active"]), pytest.raises(HomeAssistantError)):
        start_credential_recovery(hass, recovery_entry, hass_admin_user)
    hass_admin_user.is_active = False
    with pytest.raises(HomeAssistantError):
        start_credential_recovery(hass, recovery_entry, hass_admin_user)
    assert not list(recovery_entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


@pytest.mark.parametrize(("case", "expected"), [
    ("matches", None), ("other_installation", "installation_not_found"), ("changed_session", "authentication_required"),
    ("changed_entry", "authentication_required"), ("connection_error", "cannot_connect"),
    ("provider_error", "cannot_get_installations"), ("invalid_session", "authentication_required"),
])
async def test_fresh_entry_scope_is_checked_before_saving(hass, recovery_entry, case, expected):
    auth = _FakeAuthUseCase(AuthResult(True, "synthetic confirmation"))
    auth.login = AsyncMock(return_value=auth.result)
    root = _FakeRoot(auth, [])
    original = dict(recovery_entry.data)
    session = root.values["session"]
    session.get_current_hash_token = Mock(return_value="candidate-session")
    if case == "invalid_session":
        session.is_authenticated = False

    async def get_installations():
        assert recovery_entry.data["password"] == original["password"]
        if case == "changed_session":
            session.get_current_hash_token.return_value = "another-session"
        if case == "changed_entry":
            hass.config_entries.async_update_entry(recovery_entry, data={**original, "other_setting": "preserve"})
        if case == "connection_error":
            raise MyVerisureConnectionError("synthetic-private-reason")
        if case == "provider_error":
            raise MyVerisureError("synthetic-private-reason")
        return [SimpleNamespace(numinst="another" if case == "other_installation" else "home-1")]

    root.values[InstallationUseCase].get_installations = AsyncMock(side_effect=get_installations)
    with (
        patch("custom_components.my_verisure.config_flow.build_my_verisure_composition_root", return_value=root),
        patch.object(hass.config_entries, "async_reload", new=AsyncMock(return_value=True)) as reload_entry,
    ):
        form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_REAUTH, "entry_id": recovery_entry.entry_id})
        [(field, selector)] = list(form["data_schema"].schema.items())
        assert field.schema == "password" and selector.config["type"] == TextSelectorType.PASSWORD
        assert not callable(field.default)
        password = "synthetic-candidate-password"
        result = await hass.config_entries.flow.async_configure(form["flow_id"], {"password": password})
    auth.login.assert_awaited_once_with(original["user"], password)
    assert root.values[InstallationUseCase].get_installations.await_count == (case != "invalid_session")
    assert result["type"] == ("form" if expected else "abort")
    if expected:
        assert result["errors"] == {"base": expected}
        reload_entry.assert_not_awaited()
        session.async_restore_transaction_state.assert_awaited_once()
        assert recovery_entry.data["password"] == original["password"]
        if case == "changed_entry":
            assert recovery_entry.data["other_setting"] == "preserve"
    else:
        assert result["reason"] == "reauth_successful"
        reload_entry.assert_awaited_once_with(recovery_entry.entry_id)
        assert dict(recovery_entry.data) == {**original, "password": password}


async def test_closing_recovery_during_proof_discards_candidate_without_reloading(hass, recovery_entry):
    original = dict(recovery_entry.data)
    root = _FakeRoot(_FakeAuthUseCase(AuthResult(True, "synthetic confirmation")), [])
    session = root.values["session"]
    entered, finish = asyncio.Event(), asyncio.Event()

    async def get_installations():
        entered.set()
        await finish.wait()
        return [SimpleNamespace(numinst="home-1")]

    root.values[InstallationUseCase].get_installations = get_installations
    with (
        patch("custom_components.my_verisure.config_flow.build_my_verisure_composition_root", return_value=root),
        patch.object(hass.config_entries, "async_reload", new=AsyncMock(return_value=True)) as reload_entry,
    ):
        form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_REAUTH, "entry_id": recovery_entry.entry_id})
        pending = asyncio.create_task(hass.config_entries.flow.async_configure(form["flow_id"], {"password": "synthetic-unused"}))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            hass.config_entries.flow.async_abort(form["flow_id"])
        finally:
            finish.set()
        result = await pending
        assert result["type"] == "abort" and result["reason"] == "reauth_cancelled"
        reload_entry.assert_not_awaited()
    session.async_restore_transaction_state.assert_awaited_once()
    assert dict(recovery_entry.data) == original
