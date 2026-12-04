"""Exercise the display-only Comfort scope and projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.comfort_observation import ComfortScope, comfort_observation
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def test_comfort_binding_follows_the_installation_and_the_provider_session():
    context = ManagementContext("fixture", "SDVFAST", "permissions", {"68": {}})
    scope = ComfortScope.open(context, "synthetic-session")
    assert len(scope.binding) == 64 and "synthetic-session" not in repr(scope)
    scope.require_context(context, "synthetic-session")
    for changed, token in (
        (replace(context, installation_id="other"), "synthetic-session"),
        (replace(context, panel="another"), "synthetic-session"),
        (replace(context, capabilities="changed"), "synthetic-session"),
        (context, "another-session"),
        (context, None),
        (context, ""),
        (replace(context, services={}), "synthetic-session"),
        (replace(context, panel=""), "synthetic-session"),
        (replace(context, capabilities=""), "synthetic-session"),
    ):
        with pytest.raises(ManagementError, match="Comfort observation"):
            scope.require_context(changed, token)


def test_comfort_display_keeps_reported_zeroes_and_excludes_unavailable_and_private_fields():
    source = {
        "devices": [
            {"alias": " Indoor ", "zone": "hidden", "status": {"temperature": 0, "humidity": 0, "airQualityCode": 12}},
            {"alias": "Bad\nname", "status": {"temperature": -9999, "humidity": 101}},
            {"alias": " "},
            {"alias": 3, "status": []},
            {"alias": "a" * 129, "status": {"temperature": False, "humidity": "0"}},
        ],
        "forecast": {
            "currentTemp": float("inf"), "currentHum": 100, "city": "hidden forecast place",
            "forecastedDays": [
                {"date": "04-12", "minTemp": -2, "maxTemp": 0, "forecastCode": 1},
                {"date": "invalid", "minTemp": 3},
                {"date": 12, "minTemp": 3},
                {"date": "05-12", "minTemp": -9999, "maxTemp": float("nan")},
                {"date": "06-12", "minTemp": None, "maxTemp": 8},
            ],
        },
    }
    empty_device = {"alias": None, "temperature": None, "humidity": None}
    assert comfort_observation(source) == {
        "devices": [{"alias": "Indoor", "temperature": 0, "humidity": 0}, *[empty_device] * 4],
        "forecast": {"currentTemp": None, "currentHum": 100, "days": [
            {"date": "04-12", "minTemp": -2, "maxTemp": 0}, {"date": "06-12", "minTemp": None, "maxTemp": 8},
        ]},
    }


@pytest.mark.parametrize("payload", [
    {}, {"devices": False}, {"devices": [False]}, {"devices": [{}] * 513}, {"forecast": []},
    {"forecast": {"forecastedDays": 0}}, {"forecast": {"forecastedDays": [{}] * 15}},
])
def test_absent_or_malformed_comfort_sources_do_not_become_empty_observations(payload):
    with pytest.raises(ManagementError, match="Comfort observation"):
        comfort_observation(payload)


def test_an_explicit_empty_indoor_list_differs_from_an_unreported_list():
    assert comfort_observation({"devices": []}) == {"devices": [], "forecast": None}
    assert comfort_observation({"forecast": {"currentTemp": 6}}) == {
        "devices": None, "forecast": {"currentTemp": 6, "currentHum": None, "days": []},
    }
