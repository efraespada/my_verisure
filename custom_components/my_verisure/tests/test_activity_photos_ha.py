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
from custom_components.my_verisure.core.application.activity_photos import ActivityPhotoOrigin, ActivityPhotoScope
from custom_components.my_verisure.core.application.exceptions import MyVerisureServiceBlockedError
from custom_components.my_verisure.core.application.management import ManagementAction as A, ManagementContext, ManagementError
from custom_components.my_verisure.core.tests.unit.test_inbox_read_state_client import challenge
from custom_components.my_verisure.integration import async_setup
from custom_components.my_verisure.management_websocket import management_catalog
from .test_management_services import _call, admin, installation  # noqa:F401

_SCOPE = "X-My-Verisure-Scope"
_INSTANCE = "X-My-Verisure-Activity-Instance"
_EVENT = "X-My-Verisure-Activity-Event"
_RECEIPT = "X-My-Verisure-Activity-Receipt"
_DETECTIONS = "X-My-Verisure-Activity-Detections"
_ROOT = "xSGetThumbnail"
_METADATA = "xSGetDetectionMetadata"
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
        if query.startswith("query mkGetDetectionMetadata"):
            assert query == ("query mkGetDetectionMetadata($numinst: String!, $zoneId: String, $idSignal: String) "
                             "{ xSGetDetectionMetadata(numinst: $numinst, zoneId: $zoneId, idSignal: $idSignal) "
                             "{ res status idSignal zoneId images { results { level type bbox { coordinateX coordinateY width height } } } } }")
            assert variables == {"numinst": "test", "idSignal": _SIGNAL}
            assert options == {"response_limit": 64 * 1024}
            calls.append("detections")
            if hook := state.get("detections_hook"):
                await hook()
            return state.get("detections_packet", {"data": {_METADATA: {"res": "OK", "status": "200", "idSignal": _SIGNAL,
                "zoneId": "YP06", "images": [{"results": [{"level": "HIGH_SCORING", "type": "person",
                                "bbox": {"coordinateX": 2, "coordinateY": 1.5, "width": 2, "height": 1}}]}]}}})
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


async def test_detections_are_explicit_and_follow_one_validated_still(hass, hass_client, admin, photos, caplog):
    entry, _, _, stored, calls, _ = photos
    path, headers = await read_activity(hass, admin, photos)
    http = await hass_client()
    include = {**headers, _DETECTIONS: "include"}
    assert management_catalog(hass, entry.entry_id)["selected"]["activity_photo_detections"] is False
    assert (await http.post(path, headers={**headers, _DETECTIONS: "42"})).status == 400
    assert (await http.post(path, headers=include)).status == 404
    assert calls == ["activity"]
    stored["services"].append({"id_service": "529", "visible": True, "active": True})
    assert management_catalog(hass, entry.entry_id)["selected"]["activity_photo_detections"] is True
    response = await http.post(path, headers=headers)
    assert response.status == 200 and "detections" not in (await response.json())["picture"]
    assert calls == ["activity", "photo"]
    response = await http.post(path, headers=include)
    assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
    assert (await response.json())["picture"]["detections"] == {"state": "reported", "boxes": [
        {"kind": "person", "left": 25, "top": 100 / 3, "width": 50, "height": 100 / 3},
    ]}
    assert calls == ["activity", "photo", "photo", "detections"]
    assert _SIGNAL not in caplog.text


async def test_photo_adapter_checks_detection_service_before_using_the_transport():
    context = ManagementContext("installation", "SDVFAST", "capabilities", {"506": {}})
    scope = ActivityPhotoScope.open(context, "session")
    client = ManagementClient(Mock())
    guard = Mock()
    with pytest.raises(ManagementError):
        await client.activity_photo(context, scope, ActivityPhotoOrigin(_SIGNAL, "YP06", 33, 330), guard,
                                    include_detections=True)
    guard.assert_not_called()


@pytest.mark.parametrize("failure", ["wrong_zone", "missing", "challenge", "paused", "timeout", "revoked", "bad_still"])
async def test_detection_read_failure_keeps_only_the_authorized_photo(hass, hass_client, admin, photos, failure):
    _, _, _, stored, calls, state = photos
    service = {"id_service": "529", "visible": True, "active": True}
    stored["services"].append(service)
    path, headers = await read_activity(hass, admin, photos)
    if failure == "bad_still":
        state["packet"] = {"data": {_ROOT: {"idSignal": _SIGNAL, "deviceCode": "YP06", "image": "AAAA"}}}
    elif failure == "wrong_zone":
        state["detections_packet"] = {"data": {_METADATA: {"res": "OK", "idSignal": _SIGNAL, "zoneId": "YP09"}}}
    elif failure == "missing":
        state["detections_packet"] = {"data": {_METADATA: {"status": "204"}}}
    elif failure == "challenge":
        state["detections_packet"] = challenge(root=_METADATA)
    else:
        async def hook():
            if failure == "paused":
                raise MyVerisureServiceBlockedError("synthetic")
            if failure == "timeout":
                raise TimeoutError
            service["active"] = False

        state["detections_hook"] = hook
    response = await (await hass_client()).post(path, headers={**headers, _DETECTIONS: "include"})
    assert calls == (["activity", "photo"] if failure == "bad_still" else ["activity", "photo", "detections"])
    if failure in ("revoked", "bad_still"):
        assert response.status == 404
        return
    assert response.status == 200
    outcome = {"challenge": "verification", "paused": "paused"}.get(failure, "unavailable")
    picture = (await response.json())["picture"]
    assert picture["image"] and picture["detections"] == {"state": outcome, "boxes": []}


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
