"""Verify the bounded calendar-date projection and its installation scope."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.remote_revision import RemoteRevisionScope, remote_revision, validate_revision_result


@pytest.mark.parametrize("value, expected", [
    ("2028-02-29", "2028-02-29"), ("2026-03-01", "2026-03-01"), ("2026-02-29", None),
    ("2026-04-31", None), ("0000-01-01", None), ("2026-3-1", None),
    ("２０２６-03-01", None), ("2026-03-01T10:00:00", None), (20260301, None),
    ("2026-03-01\n", None), (None, None), ({}, None),
])
def test_only_gregorian_dates_are_projected(value, expected):
    projected = remote_revision({"res": "OK", "lastRemoteRevision": {"date": value, "extra": "private"}})
    assert projected == {"date": expected}
    assert validate_revision_result(projected) == expected


@pytest.mark.parametrize("payload", [None, [], {"res": "KO"}, {"res": "WAIT"}, {}])
def test_denial_and_malformed_envelopes_do_not_confirm_unknown(payload):
    with pytest.raises(ManagementError):
        remote_revision(payload)


@pytest.mark.parametrize("payload", [{"res": "OK"}, {"res": "OK", "lastRemoteRevision": None},
                                     {"res": "OK", "lastRemoteRevision": []}])
def test_success_without_a_revision_stays_unknown(payload):
    assert remote_revision(payload) == {"date": None}


@pytest.mark.parametrize("result", [None, {}, {"date": "invalid"}, {"date": None, "url": "private"}])
def test_publication_requires_a_minimal_date_projection(result):
    with pytest.raises(ManagementError):
        validate_revision_result(result)


def test_address_never_accepts_another_installation_session_or_entitlement():
    context = ManagementContext("installation", "SDVFAST", "caps", {"97": {}, "66": {}}, "invented-ibs")
    scope = RemoteRevisionScope.open(context, "session")
    assert scope.variables(context, "session") == {"instIBS": "invented-ibs"}
    assert "invented-ibs" not in repr(scope) + repr(context)
    for changed, token in (
        (replace(context, inst_ibs="different"), "session"),
        (replace(context, installation_id="other"), "session"),
        (replace(context, services={"97": {}, "67": {}}), "session"),
        (replace(context, services={"97": {}}), "session"),
        (replace(context, services={"66": {}}), "session"),
        (replace(context, capabilities=""), "session"),
        (replace(context, panel="unknown"), "session"),
        (replace(context, inst_ibs=None), "session"),
        (context, "other"),
        (context, ""),
        (context, True),
    ):
        with pytest.raises(ManagementError):
            scope.variables(changed, token)
