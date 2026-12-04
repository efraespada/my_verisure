"""Verify the bounded official columns and spreadsheet-safe text."""

import csv
from dataclasses import replace
from io import StringIO

import pytest

from custom_components.my_verisure.core.application.activity_export import ActivityExportScope, activity_csv
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def test_export_scope_requires_active_timeline_and_current_session():
    context = ManagementContext("fixture", "SDVFAST", "caps", {"506": {}})
    scope = ActivityExportScope.open(context, "session")
    scope.require_context(context, "session")
    for changed, session in (
        (replace(context, services={"89": {}}), "session"), (replace(context, capabilities=""), "session"),
        (replace(context, installation_id="other"), "session"), (context, False), (context, ""), (context, "other"),
    ):
        with pytest.raises(ManagementError):
            scope.require_context(changed, session)


def test_export_keeps_bom_column_order_and_neutralizes_formula_cells():
    content = activity_csv({"reg": [
        {"time": "2026-03-29 01:45:00", "alias": 'A; "quoted"', "device": "Device",
         "myVerisureUser": " =demo", "source": "\ttext", "idSignal": "excluded"},
        {"alias": "＠demo", "device": "line\nbreak", "myVerisureUser": "\u0000", "source": "x" * 129},
        {"alias": " +demo", "device": None, "myVerisureUser": "emoji 🌡️", "source": ""},
    ]}, "es-ES")
    assert content.startswith(b"\xef\xbb\xbf") and b"excluded" not in content
    with StringIO(content.decode("utf-8-sig"), newline="") as stream:
        assert list(csv.reader(stream, delimiter=";")) == [
            ["Fecha", "Alias", "Dispositivo", "Usuario", "Origen"],
            ["2026-03-29 01:45:00", 'A; "quoted"', "Device", "' =demo", "'\ttext"],
            ["", "'＠demo", "line\nbreak", "", ""],
            ["", "' +demo", "", "emoji 🌡️", ""],
        ]
    assert activity_csv({"reg": []}, "en").decode("utf-8-sig") == '"Date";"Alias";"Device";"User";"Source"\r\n'


@pytest.mark.parametrize("records", [None, {}, [None], [{}] * 301])
def test_malformed_or_oversized_provider_export_stops(records):
    with pytest.raises(ManagementError):
        activity_csv({"reg": records}, "es")
