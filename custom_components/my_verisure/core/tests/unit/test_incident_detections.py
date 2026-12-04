"""Verify exact gallery attribution and per-frame detection projection."""

import pytest

from custom_components.my_verisure.core.application.incident_detections import incident_detections
from custom_components.my_verisure.core.application.management import ManagementError

_MEDIA = "synthetic-media"
_PAYLOAD = {"res": "OK", "status": "200", "eventId": _MEDIA}
_RESULT = {"level": "HIGH_SCORING", "type": "person",
           "bbox": {"coordinateX": 25, "coordinateY": 25, "width": 20, "height": 20}}


def test_geometry_is_normalized_to_each_frame_in_provider_order():
    images = [{"results": [_RESULT, {**_RESULT, "level": "LOW_SCORING"}]},
              {"results": [{**_RESULT, "type": "pet"}]}]
    assert incident_detections({**_PAYLOAD, "images": images}, _MEDIA, [(100, 100), (50, 50)]) == {
        "state": "reported", "frames": [
            [{"kind": "person", "left": 15, "top": 15, "width": 20, "height": 20}],
            [{"kind": "pet", "left": 30, "top": 30, "width": 40, "height": 40}],
        ],
    }


@pytest.mark.parametrize("images", [[], [{"results": []}], [{"results": [{"level": "LOW_SCORING"}]}]])
def test_empty_is_distinct_from_no_metadata(images):
    assert incident_detections({**_PAYLOAD, "images": images}, _MEDIA, [(100, 100)]) == {"state": "empty", "frames": []}
    assert incident_detections({"status": "204"}, _MEDIA, [(100, 100)]) == {"state": "unavailable", "frames": []}


@pytest.mark.parametrize("changes", [
    {"eventId": "foreign"}, {"eventId": None}, {"res": "KO"}, {"images": {}},
    {"images": [{"results": []}, {"results": []}]}, {"images": [{}]}, {"images": [None]},
])
def test_foreign_malformed_or_unequal_frame_sequences_cannot_overlay_photos(changes):
    with pytest.raises(ManagementError):
        incident_detections({**_PAYLOAD, "images": [{"results": []}], **changes}, _MEDIA, [(100, 100)])
