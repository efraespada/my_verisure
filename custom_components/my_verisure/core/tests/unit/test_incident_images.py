"""Verify thumbnail-only transport and safe decoding with invented images."""

import base64
from io import BytesIO

from PIL import Image, PngImagePlugin
import pytest

from custom_components.my_verisure.core.api import incident_images
from custom_components.my_verisure.core.application.management import ManagementError
from custom_components.my_verisure.core.tests.image_fixtures import synthetic_jpeg_base64


def test_sanitized_gallery_keeps_pixels_and_discards_provider_metadata():
    text = PngImagePlugin.PngInfo()
    text.add_text("Comment", "synthetic photo metadata")
    with Image.new("RGB", (4, 4), "red") as image, BytesIO() as data:
        image.save(data, format="PNG", pnginfo=text)
        png = base64.b64encode(data.getvalue()).decode("ascii")
    outputs = incident_images.incident_images([
        {"image": synthetic_jpeg_base64(), "type": "IGNORED"}, {"image": png, "rawId": "discard"},
    ])
    assert [row["mime"] for row in outputs] == ["image/jpeg", "image/png"]
    clean = base64.b64decode(outputs[-1]["image"])
    assert b"synthetic photo metadata" not in clean
    with Image.open(BytesIO(clean)) as image:
        assert image.getpixel((0, 0)) == (255, 0, 0)
    assert incident_images.incident_images([]) == []


@pytest.mark.parametrize("payload", [
    None, [{}] * 9, [None], [{"image": 1}], [{"image": ""}], [{"image": "a" * 2_796_205}],
    [{"image": "https://synthetic.invalid/image.png"}], [{"image": "bm90IGFuIGltYWdl"}],
])
def test_invalid_or_non_embedded_images_are_rejected(payload):
    with pytest.raises(ManagementError):
        incident_images.incident_images(payload)


def test_cumulative_decoded_size_is_bounded_before_decoding_another_frame(monkeypatch):
    jpeg = synthetic_jpeg_base64()
    one = len(base64.b64decode(jpeg))
    monkeypatch.setattr(incident_images, "_MAX_GALLERY_BYTES", one)
    assert len(incident_images.incident_images([{"image": jpeg}])) == 1
    with pytest.raises(ManagementError):
        incident_images.incident_images([{"image": jpeg}] * 2)
