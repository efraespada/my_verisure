"""The installation alias policy preserves literal names and exact intent scope."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.installation_alias import (
    InstallationAliasReview, InstallationAliasScope, installation_alias, installation_alias_baseline, installation_alias_input,
)
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


@pytest.mark.parametrize("panel", ["SDVFAST", "SDVECUD"])
def test_scope_and_review_bind_installation_actor_session_and_exact_deadline(panel):
    context = ManagementContext("synthetic", panel, "caps", {"90": {}})
    scope = InstallationAliasScope.open(context, "session")
    scope.require_context(context, "session")
    other = InstallationAliasScope.open(replace(context, installation_id="different"), "session")
    with pytest.raises(ManagementError):
        scope.require_context(context, "another-session")
    for bad, session in [(replace(context, panel="unknown"), "session"), (replace(context, services={}), "session"),
                         (replace(context, capabilities=""), "session"), (context, None), (context, "")]:
        with pytest.raises(ManagementError):
            InstallationAliasScope.open(bad, session)
    review = InstallationAliasReview("a" * 32, scope, "admin", installation_alias_baseline("Casa"), 300)
    review.require(scope, "admin", "a" * 32, 299.999)
    assert review.variables("Casa", "Ático 🏡") == {"alias": "Ático 🏡"}
    with pytest.raises(ManagementError):
        review.variables("Changed externally", "Ático 🏡")
    for args in [(other, "admin", "a" * 32, 1), (scope, "other-admin", "a" * 32, 1),
                 (scope, "admin", "a" * 32, 300), (scope, "admin", "b" * 32, 1)]:
        with pytest.raises(ManagementError):
            review.require(*args)


def test_literal_text_and_utf16_length():
    for value in ["á" * 15, "🏡" * 7 + "A", " <b>Casa</b> "]:
        assert installation_alias_input(value) == value
    for value in [None, "", "  ", "🏡" * 8, "á" * 16, "Casa\nNueva", "a\u200bb", "a\u00a0b", "\ud800"]:
        with pytest.raises(ManagementError):
            installation_alias_input(value)


@pytest.mark.parametrize("stored", [None, "", "á" * 128])
def test_empty_and_legacy_aliases_are_read_without_normalizing(stored):
    packet = {"fullData": {"installationNumber": "synthetic", "alias": stored, "phone": "synthetic-excluded"}}
    assert installation_alias(packet, "synthetic") == (stored or None)


@pytest.mark.parametrize("row", [None, {"alias": "Casa"}, {"installationNumber": "synthetic"},
    {"installationNumber": "different", "alias": "Casa"}, {"installationNumber": "synthetic", "alias": 1},
    {"installationNumber": "synthetic", "alias": "Casa\nNueva"}, {"installationNumber": "synthetic", "alias": "x" * 129},
])
def test_invalid_or_wrong_installation_data_is_unavailable(row):
    with pytest.raises(ManagementError):
        installation_alias({"fullData": row}, "synthetic")
