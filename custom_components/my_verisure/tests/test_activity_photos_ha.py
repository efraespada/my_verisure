"""Read a historical event thumbnail through the actual HA and provider adapters."""

# flake8: noqa: F811

import asyncio
from base64 import b64decode, b64encode
from io import BytesIO
from unittest.mock import Mock

from homeassistant.setup import async_setup_component
from PIL import Image, PngImagePlugin
import pytest

from custom_components.my_verisure.core.api.management_client import ManagementClient
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementAction as A
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import _call, admin, installation  # noqa:F401

_SCOPE = "X-My-Verisure-Scope"
_INSTANCE = "X-My-Verisure-Activity-Instance"
_EVENT = "X-My-Verisure-Activity-Event"
_RECEIPT = "X-My-Verisure-Activity-Receipt"
_ROOT = "xSGetThumbnail"
_SIGNAL = "8164012137"


def png():
    output = BytesIO()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Comment", "synthetic-marker")
    Image.new("RGB", (4, 3), "blue").save(output, "PNG", pnginfo=metadata)
    return b64encode(output.getvalue()).decode()


@pytest.fixture
async def photos(hass, installation, monkeypatch):
    entry, _, coordinator, _ = installation
    stored = coordinator.data["detailed_installation"]["installation"]
    stored["services"].append({"id_service": "506", "visible": True, "active": True})
    session = Mock(hash_token="session", get_current_session_data=Mock(return_value={"user": "synthetic-owner"}))
    client = ManagementClient(session)
    coordinator.composition_root.get.return_value = client
    calls = []
    image = png()
    state = {"images": [{"idSignal": _SIGNAL, "device": "YP", "img": 1, "alias": "test event",
                         "time": "2026-03-29 01:45:00"}]}

    async def execute(query, variables, headers, **options):
        assert headers["numinst"] == "test" and headers["panel"] == "SDVFAST"
        assert "Security" not in headers
        if query.startswith("query xSActV2"):
            calls.append("activity")
            return {"data": {"xSActV2": {"res": "OK", "reg": state["images"]}}}
        assert query == ("query mkGetThumbnail($numinst: String!, $panel: String!, $device: String, "
                         "$zoneId: String, $idSignal: String) { xSGetThumbnail(numinst: $numinst, device: $device, "
                         "panel: $panel, zoneId: $zoneId, idSignal: $idSignal) { idSignal deviceCode image } }")
        assert variables == {"numinst": "test", "panel": "SDVFAST", "device": "YP", "idSignal": _SIGNAL}
        assert options == {"response_limit": 3 * 1024 * 1024}
        calls.append("photo")
        if hook := state.get("hook"):
            await hook()
        return state.get("packet", {"data": {_ROOT: {"idSignal": _SIGNAL, "deviceCode": "YP06", "image": image}}})

    monkeypatch.setattr(client, "_execute_query_direct", execute)
    monkeypatch.setattr("custom_components.my_verisure.core.api.management_client._POLL_SECONDS", 0)
    assert await async_setup_component(hass, "http", {})
    assert await async_setup(hass, {})
    return entry, coordinator, session, stored, calls, state


async def read_activity(hass, admin, photos):
    entry, coordinator, *_ = photos
    response = await _call(hass, A.LIST_ACTIVITY, {"config_entry_id": entry.entry_id}, admin, response=True)
    catalog = management_catalog(hass, entry.entry_id)["selected"]
    current = catalog["history"]["sources"]["activity"]
    reference = current["photos"][0]["reference"]
    assert _SIGNAL not in repr(response) + repr(current)
    assert catalog["activity_photo_scope"] == coordinator.activity_photo_scope().binding
    headers = {
        _SCOPE: catalog["activity_photo_scope"], _INSTANCE: catalog["history"]["instance_id"],
        _EVENT: reference, _RECEIPT: str(current["receipt"]),
    }
    return f"/api/my_verisure/activity_photo/{entry.entry_id}", headers


async def test_exact_timeline_photo_uses_existing_observation_and_sanitizes_image(
    hass, hass_client, admin, photos, caplog,
):
    entry, coordinator, _, _, calls, _ = photos
    path, headers = await read_activity(hass, admin, photos)
    assert calls == ["activity"]
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    result = await response.json()
    assert result == {"entry_id": entry.entry_id, "scope": headers[_SCOPE], "instance": headers[_INSTANCE],
                      "reference": headers[_EVENT], "receipt": int(headers[_RECEIPT]), "picture": result["picture"]}
    assert result["picture"]["mime"] == "image/png"
    raw = b64decode(result["picture"]["image"], validate=True)
    with Image.open(BytesIO(raw)) as image:
        assert image.getpixel((1, 1)) == (0, 0, 255)
        assert "Comment" not in image.info
    assert calls == ["activity", "photo"]
    assert _SIGNAL not in caplog.text and b"synthetic-marker" not in raw
    assert result["picture"]["image"] not in repr(coordinator.management_history())


@pytest.mark.parametrize(("failure", "status"), [
    ("signal", 404), ("camera", 404), ("corrupt", 404), ("timeout", 404), ("challenge", 409), ("blocked", 503),
])
async def test_no_retry_or_capture_on_invalid_or_interrupted_read(hass, hass_client, admin, photos, failure, status):
    *_, calls, state = photos
    path, headers = await read_activity(hass, admin, photos)
    if failure in ("signal", "camera", "corrupt"):
        row = {"idSignal": _SIGNAL, "deviceCode": "YP06", "image": png()}
        key, value = {"signal": ("idSignal", "100"), "camera": ("deviceCode", "YR06"),
                      "corrupt": ("image", "AAAA")}[failure]
        row[key] = value
        state["packet"] = {"data": {_ROOT: row}}
    elif failure == "challenge":
        state["packet"] = challenge(_ROOT)
    else:
        async def hook():
            if failure == "timeout":
                raise TimeoutError("synthetic")
            raise MyVerisureServiceBlockedError("synthetic")
        state["hook"] = hook
    response = await (await hass_client()).post(path, headers=headers)
    assert response.status == status and response.headers["Cache-Control"] == "no-store"
    assert calls == ["activity", "photo"] and "synthetic" not in await response.text()


async def test_photo_requires_a_current_exact_selection_and_authenticated_admin(
    hass, hass_client, hass_read_only_access_token, hass_client_no_auth, admin, photos,
):
    *_, calls, _ = photos
    path, headers = await read_activity(hass, admin, photos)
    http = await hass_client()
    readonly = await hass_client(hass_read_only_access_token)
    anonymous = await hass_client_no_auth()
    assert (await readonly.post(path, headers=headers)).status == 403
    assert (await anonymous.post(path, headers=headers)).status == 401
    assert (await http.get(path, headers=headers)).status == 405
    for receipt in ("invalid", "9007199254740992"):
        assert (await http.post(path, headers={**headers, _RECEIPT: receipt})).status == 400
    for header, value in ((_SCOPE, "0" * 64), (_INSTANCE, "0" * 32), (_EVENT, "0" * 64), (_RECEIPT, "1234")):
        assert (await http.post(path, headers={**headers, header: value})).status == 404
    assert (await http.post(path, headers=headers, json={"numinst": "elsewhere"})).status == 400
    assert calls == ["activity"]
    await read_activity(hass, admin, photos)
    assert (await http.post(path, headers=headers)).status == 404
    assert calls == ["activity", "activity"]


@pytest.mark.parametrize("revoked", ["owner", "session", "actor", "expired"])
async def test_concurrent_or_revoked_read_cannot_publish_pixels(
    hass, hass_client, hass_admin_user, admin, photos, revoked,
):
    _, coordinator, session, stored, calls, state = photos
    path, headers = await read_activity(hass, admin, photos)
    http = await hass_client()
    entered, finish = asyncio.Event(), asyncio.Event()

    async def hook():
        entered.set()
        await finish.wait()
    state["hook"] = hook
    work = asyncio.create_task(http.post(path, headers=headers))
    try:
        await asyncio.wait_for(entered.wait(), 5)
        assert (await http.post(path, headers=headers)).status == 404
        if revoked == "owner":
            stored["role"] = "MEMBER"
        elif revoked == "session":
            session.hash_token = "new-session"
        elif revoked == "actor":
            hass_admin_user.is_active = False
        else:
            coordinator._history_results()._state.expire(now=hass.loop.time() + 301)
    finally:
        finish.set()
    response = await work
    assert response.status == 404 and calls == ["activity", "photo"]
    assert "image" not in await response.text()
