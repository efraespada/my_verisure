"""Verify the bounded projection of detections attached to one historical still."""

import pytest

from custom_components.my_verisure.core.application.activity_detections import activity_detections
from custom_components.my_verisure.core.application.management import ManagementError

_SIGNAL = "1001"
_ZONE = "YP06"
_SIZE = (100, 50)
_BOX = {"coordinateX": "12.5", "coordinateY": 25, "width": 30, "height": "20"}
_RESULT = {"level": "HIGH_SCORING", "type": "person", "bbox": _BOX}
_PAYLOAD = {"res": "OK", "status": "200", "idSignal": _SIGNAL, "zoneId": _ZONE}


def project(images, **changes):
    return activity_detections({**_PAYLOAD, "images": images, **changes}, _SIGNAL, _ZONE, _SIZE)


def test_detection_projection_clips_the_first_frame_and_discards_low_scores_and_provider_fields():
    payload = [{"id": "test-frame", "results": [_RESULT, {"level": "LOW_SCORING"}, {
        **_RESULT, "type": ["malformed"], "bbox": {"coordinateX": 95, "coordinateY": 10, "width": 20, "height": 20},
    }]}, {"results": [{"type": "vehicle from another frame"}]}]
    assert project(payload) == {
        "state": "reported", "boxes": [
            {"kind": "person", "left": 0.0, "top": 30.0, "width": 27.5, "height": 40.0},
            {"kind": "unknown", "left": 85.0, "top": 0.0, "width": 15.0, "height": 40.0},
        ],
    }
    assert project([{"results": [{**_RESULT, "type": "<literal>"}]}])["boxes"][0]["kind"] == "unknown"


def test_verified_empty_differs_from_provider_no_content():
    assert project(None, status="204") == {"state": "unavailable", "boxes": []}
    for images in ([], [{"results": []}], [{"results": [{"level": "LOW_SCORING"}]}]):
        assert project(images) == {"state": "empty", "boxes": []}


@pytest.mark.parametrize("changes", [{"res": "KO"}, {"idSignal": 1001}, {"idSignal": "other"}, {"zoneId": "YP07"}])
def test_other_or_unsuccessful_records_fail_closed(changes):
    with pytest.raises(ManagementError):
        project([], **changes)


@pytest.mark.parametrize("detector", [None, "YP", "YP00-invalid"])
def test_a_matching_family_alone_does_not_authorize_an_overlay(detector):
    with pytest.raises(ManagementError):
        activity_detections({**_PAYLOAD, "images": []}, _SIGNAL, detector, _SIZE)


@pytest.mark.parametrize("images", [None, [None] * 17, [None], [{}], [{"results": [None] * 33}], [{"results": [None]}]])
def test_metadata_bounds_and_frame_schema_are_enforced(images):
    with pytest.raises(ManagementError):
        project(images)


@pytest.mark.parametrize("bbox", [
    None, {**_BOX, "width": 0}, {**_BOX, "height": -1}, {**_BOX, "coordinateX": "12px"}, {**_BOX, "coordinateY": True},
    {**_BOX, "coordinateX": float("inf")}, {**_BOX, "coordinateX": -200}, {**_BOX, "coordinateY": 100},
])
def test_bad_or_off_image_geometry_never_reaches_the_frontend(bbox):
    with pytest.raises(ManagementError):
        project([{"results": [{**_RESULT, "bbox": bbox}]}])
