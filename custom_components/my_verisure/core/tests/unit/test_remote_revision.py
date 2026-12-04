"""Verify the bounded calendar-date projection and its installation scope."""

from base64 import b64encode
from dataclasses import replace
from datetime import date
from unittest.mock import Mock

import pytest

from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application import remote_revision as revision_policy
from custom_components.my_verisure.core.application.remote_revision import (
    RemoteRevisionReportRead, RemoteRevisionScope, remote_revision, report_contents, report_date_is_recent, validate_revision_result,
)

INVENTED_PDF = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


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


@pytest.mark.parametrize("today, observed, eligible", [
    ("2026-12-03", "2026-12-03", True), ("2026-12-03", "2026-12-04", False),
    ("2026-12-03", "2026-09-03", False), ("2026-12-03", "2026-09-04", True),
    ("2028-05-31", "2028-02-29", False), ("2028-05-31", "2028-03-01", True),
    ("2026-01-30", "2025-11-01", True), ("0001-02-20", "0001-02-20", False),
])
def test_report_date_window_is_calendar_based_and_excludes_future_dates(today, observed, eligible):
    assert report_date_is_recent(date.fromisoformat(observed), date.fromisoformat(today)) is eligible


def test_report_only_uses_the_bound_observation():
    context = ManagementContext("installation", "SDVFAST", "caps", {"97": {}, "66": {}}, "invented-ibs")
    scope = RemoteRevisionScope.open(context, "session")
    guard = Mock()
    report = RemoteRevisionReportRead(scope, date(2026, 12, 3), guard)
    assert report.upload_date(context, "session") == "2026-12-03"
    guard.assert_called_once()
    with pytest.raises(ManagementError):
        report.upload_date(replace(context, installation_id="other"), "session")
    with pytest.raises(ManagementError):
        report.upload_date(context, "other-session")
    guard.assert_called_once()


@pytest.mark.parametrize("prefix", ["", "data:application/pdf;base64,"])
def test_pdf_decoder_accepts_only_the_bounded_document(prefix):
    assert report_contents({"data": prefix + b64encode(INVENTED_PDF).decode()}) == INVENTED_PDF


@pytest.mark.parametrize("payload", [None, {}, {"data": []}, {"data": ""}, {"data": "bad#"}, {"data": "ñ"},
                                    {"data": "https://example.test/secret"}, {"data": "data:text/html;base64,ZW1wdHk="},
                                    {"data": b64encode(b"%PDF-1.7\nmissing footer").decode()},
                                    {"data": b64encode(b"not a PDF\n%%EOF").decode()}])
def test_report_decode_failures_use_a_public_reason(payload):
    with pytest.raises(ManagementError, match="^The remote inspection report is unavailable$"):
        report_contents(payload)


def test_report_bounds_encoded_and_decoded_lengths(monkeypatch):
    monkeypatch.setattr(revision_policy, "REPORT_MAX_BYTES", 4)
    for data in (b"any data" * 10, b"12345"):
        with pytest.raises(ManagementError):
            report_contents({"data": b64encode(data).decode()})
