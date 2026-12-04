"""Exercise the display-only Comfort scope and projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.comfort_observation import ComfortScope, comfort_observation
from custom_components.my_verisure.core.application.comfort_thresholds import (
    ComfortThresholdReview, comfort_threshold_input, comfort_threshold_variables,
)
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


@pytest.fixture
def scope():
    return ComfortScope.open(ManagementContext("fixture", "SDVFAST", "permissions", {"68": {}}), "synthetic-session")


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


def test_comfort_display_keeps_reported_zeroes_and_excludes_unavailable_and_private_fields(scope):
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
    assert comfort_observation(source, scope) == {
        "devices": [{"alias": "Indoor", "temperature": 0, "humidity": 0, "threshold_ref": scope.reference("hidden")},
                    *[empty_device] * 4],
        "forecast": {"currentTemp": None, "currentHum": 100, "days": [
            {"date": "04-12", "minTemp": -2, "maxTemp": 0}, {"date": "06-12", "minTemp": None, "maxTemp": 8},
        ]},
    }


@pytest.mark.parametrize("payload", [
    {}, {"devices": False}, {"devices": [False]}, {"devices": [{}] * 513}, {"forecast": []},
    {"forecast": {"forecastedDays": 0}}, {"forecast": {"forecastedDays": [{}] * 15}},
])
def test_absent_or_malformed_comfort_sources_do_not_become_empty_observations(payload, scope):
    with pytest.raises(ManagementError, match="Comfort observation"):
        comfort_observation(payload, scope)


def test_an_explicit_empty_indoor_list_differs_from_an_unreported_list(scope):
    assert comfort_observation({"devices": []}, scope) == {"devices": [], "forecast": None}
    assert comfort_observation({"forecast": {"currentTemp": 6}}, scope) == {
        "devices": None, "forecast": {"currentTemp": 6, "currentHum": None, "days": []},
    }


def test_duplicate_zones_have_no_editor_and_references_cannot_be_reused_in_another_scope(scope):
    roster = [{"zone": "repeated"}, {"zone": "supported"}, {"zone": "repeated"},
              {"zone": " "}, {"zone": "a" * 129}, {"zone": "no\nline"}]
    observation = comfort_observation({"devices": roster}, scope)
    assert observation["devices"] is not None
    assert [row.get("threshold_ref") for row in observation["devices"]] == [
        None, scope.reference("supported"), None, None, None, None,
    ]
    assert scope.target(roster, scope.reference("supported")) == "supported"
    other_scope = ComfortScope.open(ManagementContext("fixture", "SDVFAST", "permissions", {"68": {}}), "other")
    for rejected in (scope.reference("repeated"), other_scope.reference("supported")):
        with pytest.raises(ManagementError, match="device is unavailable"):
            scope.target(roster, rejected)


def test_review_does_not_authorize_another_actor_device_session_or_expired_baseline(scope):
    settings = comfort_threshold_input({"temperature_min": 0, "temperature_max": 40, "humidity_min": 0, "humidity_max": 100})
    review = ComfortThresholdReview("token", scope, "target", "admin", settings, 1000)
    review.require(scope, "target", "admin", "token", 999)
    review.require_baseline(settings, 999)
    assert comfort_threshold_variables("synthetic", settings) == {
        "zone": "synthetic", "temperature": {"min": 0, "max": 40}, "humidity": {"min": 0, "max": 100},
    }
    for invalid in (
        (replace(scope, binding="different"), "target", "admin", "token", 999),
        (scope, "other", "admin", "token", 999),
        (scope, "target", "other", "token", 999),
        (scope, "target", "admin", "other", 999),
        (scope, "target", "admin", "token", 1000),
    ):
        with pytest.raises(ManagementError, match="again"):
            review.require(*invalid)
    for state, now in ((settings, 1000), (replace(settings, temperature_min=1), 999)):
        with pytest.raises(ManagementError, match="again"):
            review.require_baseline(state, now)
    for request in ({}, {**settings.response(), "unexpected": True}, {**settings.response(), "humidity_min": True}):
        with pytest.raises(ManagementError):
            comfort_threshold_input(request)
