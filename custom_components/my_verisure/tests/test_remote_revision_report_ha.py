"""Exercise the shared native link and the authenticated binary report endpoint."""

# Shared fixture names are intentionally shadowed by fixture parameters.
# flake8: noqa: F811

import asyncio
from base64 import b64encode
from datetime import datetime
from unittest.mock import Mock

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntryDisabler
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from multidict import CIMultiDict

from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.const import DOMAIN
from custom_components.my_verisure.core.tests.unit.test_remote_revision import INVENTED_PDF
from custom_components.my_verisure.remote_revision_entities import RemoteRevisionReportButton
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from .test_remote_revision_ha import A, _call, _discover, admin, challenge, installation, remote_revision_fixture  # noqa:F401

REPORT = "xSGetRemoteRevisionReport"
HEADER = "X-My-Verisure-Observation"


@pytest.fixture
async def report_fixture(hass, monkeypatch, remote_revision_fixture):
    entry, coordinator, client, stored, calls, behavior = remote_revision_fixture
    monkeypatch.setattr(dt_util, "now", lambda: datetime(2026, 12, 3, 10, tzinfo=dt_util.UTC))
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    path = f"/api/my_verisure/remote_revision_report/{entry.entry_id}"
    date_transport = client._execute_query_direct

    async def execute(query, variables, headers):
        if REPORT not in query:
            return await date_transport(query, variables, headers)
        calls.append((query, variables))
        assert query == "query xSGetRemoteRevisionReport($numinst: String!, $uploadDate: String!) { xSGetRemoteRevisionReport(numinst: $numinst, uploadDate: $uploadDate) { data } }"
        assert variables == {"numinst": "test", "uploadDate": "2026-09-10"}
        assert "Security" not in headers
        if hook := behavior.get("report_hook"):
            await hook()
        return behavior.get("report_packet", {"data": {REPORT: {"data": b64encode(INVENTED_PDF).decode()}}})

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    return entry, coordinator, client, stored, calls, behavior, path


def reference(hass, entry):
    return management_catalog(hass, entry.entry_id)["selected"]["remote_revision_report_ref"]


async def read_date(hass, entry, admin):
    await _call(hass, A, {"config_entry_id": entry.entry_id}, admin, response=True)
    return reference(hass, entry)


@pytest.mark.parametrize("language, name", [("en", "Remote inspection report"), ("es", "Informe de revisión remota")])
async def test_shared_download_scope_and_no_redundant_provider_read(hass, hass_client, admin, report_fixture, language, name, monkeypatch):
    entry, coordinator, _, _, calls, _, path = report_fixture
    assert reference(hass, entry) is None
    [button] = _discover(hass, entry, RemoteRevisionReportButton)
    assert not button.available
    ref = await read_date(hass, entry, admin)
    assert button.available and isinstance(ref, str)
    hass.config.language = language
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.remote_revision_entities.async_create", notify)
    button.async_set_context(admin)
    await button.async_press()
    args, kwargs = notify.call_args
    assert f"/my-verisure?config_entry_id={entry.entry_id}#remote-inspection" in args[1]
    assert ref not in args[1] and kwargs["title"] == name
    assert len(calls) == 1
    http = await hass_client()
    response = await http.post(path, headers={HEADER: ref})
    assert response.status == 200 and await response.read() == INVENTED_PDF
    assert response.content_type == "application/pdf"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Content-Disposition"] == 'attachment; filename="my-verisure-remote-inspection-2026-09-10.pdf"'
    assert len(calls) == 2 and coordinator.async_login.await_count == 1
    assert "%%EOF" not in repr(management_catalog(hass, entry.entry_id))


async def test_http_and_native_require_current_administrator(hass, hass_client, hass_client_no_auth, hass_read_only_access_token,
                                                            hass_read_only_user, admin, report_fixture, monkeypatch):
    entry, _, _, _, calls, _, path = report_fixture
    ref = await read_date(hass, entry, admin)
    [button] = _discover(hass, entry, RemoteRevisionReportButton)
    notify = Mock()
    monkeypatch.setattr("custom_components.my_verisure.remote_revision_entities.async_create", notify)
    for context in (None, Context(), Context(user_id=admin.user_id, parent_id="child"),
                    Context(user_id="absent"), Context(user_id=hass_read_only_user.id)):
        button._context = context
        with pytest.raises(HomeAssistantError):
            await button.async_press()
    owner = await hass.auth.async_get_user(admin.user_id)
    assert owner is not None
    owner.is_active = False
    button.async_set_context(admin)
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    unauth = await hass_client_no_auth()
    assert (await unauth.post(path, headers={HEADER: ref})).status == 401
    non_admin = await hass_client(hass_read_only_access_token)
    assert (await non_admin.post(path, headers={HEADER: ref})).status == 403
    notify.assert_not_called()
    assert len(calls) == 1


async def test_only_exact_live_observation_is_accepted(hass, hass_client, admin, report_fixture):
    entry, coordinator, _, _, calls, behavior, path = report_fixture
    http = await hass_client()
    arbitrary = "a" * 32
    assert (await http.post(path, headers={HEADER: arbitrary})).status == 404
    ref = await read_date(hass, entry, admin)
    for params in ({}, {"headers": {HEADER: "invented-raw"}}, {"headers": CIMultiDict([(HEADER, ref), (HEADER, ref)])},
                   {"headers": {HEADER: ref}, "json": {"uploadDate": "2026-09-10"}}):
        assert (await http.post(path, **params)).status == 400
    assert (await http.post(path + "?uploadDate=2026-09-10", headers={HEADER: ref})).status == 400
    assert (await http.post(path.replace(entry.entry_id, "absent"), headers={HEADER: ref})).status == 404
    assert (await http.get(path, headers={HEADER: ref})).status == 405
    current = await read_date(hass, entry, admin)
    assert current != ref
    assert (await http.post(path, headers={HEADER: ref})).status == 404
    assert (await http.post(path, headers={HEADER: arbitrary})).status == 404
    results = coordinator._remote_revision_results()
    assert results._timer is not None
    results._timer.cancel()
    results._timer = Mock(when=Mock(return_value=hass.loop.time()))
    assert reference(hass, entry) is None
    assert (await http.post(path, headers={HEADER: current})).status == 404
    for report_date in ("2026-09-03", "2026-12-04", None):
        behavior["payload"]["lastRemoteRevision"]["date"] = report_date
        assert await read_date(hass, entry, admin) is None
    assert len(calls) == 5


@pytest.mark.parametrize("revoked", ["owner", "session", "device", "admin"])
async def test_late_block_or_concurrent_download_cannot_release_report(hass, hass_client, hass_admin_user, admin, report_fixture, revoked):
    entry, coordinator, _, stored, calls, behavior, path = report_fixture
    ref = await read_date(hass, entry, admin)
    ready, release = asyncio.Event(), asyncio.Event()

    async def pause():
        ready.set()
        await release.wait()

    behavior["report_hook"] = pause
    http = await hass_client()
    sending = asyncio.create_task(http.post(path, headers={HEADER: ref}))
    await ready.wait()
    try:
        assert (await http.post(path, headers={HEADER: ref})).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "session":
            coordinator.get_session_hash.return_value = "another-session"
        elif revoked == "device":
            registry = dr.async_get(hass)
            device = registry.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
            assert device is not None
            registry.async_update_device(device.id, disabled_by=DeviceEntryDisabler.USER)
            assert reference(hass, entry) is None
        else:
            hass_admin_user.is_active = False
    finally:
        release.set()
    response = await sending
    assert response.status == 404 and INVENTED_PDF not in await response.read()
    assert len(calls) == 2


@pytest.mark.parametrize("failure, expected", [("challenge", 409), ("absent", 404), ("pause", 503), ("timeout", 404)])
async def test_verification_failed_payload_and_backoff_have_no_automatic_poll_or_retry(hass, hass_client, admin, report_fixture, failure, expected):
    entry, _, _, _, calls, behavior, path = report_fixture
    ref = await read_date(hass, entry, admin)
    if failure == "challenge":
        behavior["report_packet"] = challenge(REPORT)
    elif failure == "absent":
        behavior["report_packet"] = {"data": {REPORT: {"data": None}}}
    else:
        async def fail():
            if failure == "pause":
                raise MyVerisureServiceBlockedError("synthetic pause")
            raise TimeoutError("synthetic timeout")
        behavior["report_hook"] = fail
    http = await hass_client()
    response = await http.post(path, headers={HEADER: ref})
    assert response.status == expected and response.headers["Cache-Control"] == "no-store"
    assert len(calls) == 2
