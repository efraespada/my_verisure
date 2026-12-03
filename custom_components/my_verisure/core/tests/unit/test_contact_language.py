"""Contact language projection and exact review admission."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.contact_language import ContactLanguages, ContactLanguageReview, ContactLanguageScope, contact_language_id
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError


def roster(current="es", options=None):
    return {"res": "OK", "data": {"lang": current, "email": "synthetic-private-excluded"}, "languages": (
        [{"id": "es", "desc": "Español"}, {"id": "ca", "desc": "Català"}] if options is None else options
    )}


def test_scope_and_review_bind_installation_actor_session_and_exact_deadline():
    context = ManagementContext("synthetic", "SDVFAST", "caps", {})
    scope = ContactLanguageScope.open(context, "session")
    scope.require_context(context, "session")
    other = ContactLanguageScope.open(replace(context, installation_id="different"), "session")
    with pytest.raises(ManagementError):
        scope.require_context(context, "another-session")
    for bad, session in [(replace(context, panel="unknown"), "session"), (replace(context, capabilities=""), "session"),
                         (context, None), (context, "")]:
        with pytest.raises(ManagementError):
            ContactLanguageScope.open(bad, session)
    review = ContactLanguageReview("a" * 32, scope, "admin", ContactLanguages.parse(roster()).baseline(), 300)
    review.require(scope, "admin", "a" * 32, 299.999)
    for args in [(other, "admin", "a" * 32, 1), (scope, "other-admin", "a" * 32, 1),
                 (scope, "admin", "a" * 32, 300), (scope, "admin", "b" * 32, 1)]:
        with pytest.raises(ManagementError):
            review.require(*args)


def test_language_roster_is_order_independent_and_preserves_known_unknown():
    previous = ContactLanguages.parse(roster())
    assert previous.current == "es" and previous.require_choice("ca") == "ca"
    assert previous.choices() == [{"id": "ca", "label": "Català"}, {"id": "es", "label": "Español"}]
    assert previous.baseline() == ContactLanguages.parse(roster(options=list(reversed(roster()["languages"])))).baseline()
    assert previous.baseline() != ContactLanguages.parse(roster(current="ca")).baseline()
    assert ContactLanguages.parse(roster(None)).current is None
    unknown = ContactLanguages.parse(roster(current="fr"))
    assert unknown.current is None
    for snapshot, choice in [(unknown, "ca"), (previous, None), (previous, "fr")]:
        with pytest.raises(ManagementError):
            snapshot.require_choice(choice)
    assert contact_language_id("es-ES") == "es-ES"
    for malformed in (1, "es:ES"):
        with pytest.raises(ManagementError):
            contact_language_id(malformed)


INVALID_OPTIONS: tuple[dict[str, object], ...] = (
    {"id": 1}, {"id": "x:"}, {"desc": 1}, {"desc": " "}, {"desc": "x" * 81}, {"desc": "a\nb"},
)


@pytest.mark.parametrize("value", [
    {}, {"data": {}, "languages": []}, {"data": {"lang": "es"}, "languages": None},
    roster(current=1), roster(current="e:s"), roster(options=[{}] * 41), roster(options=[None]),
    roster(options=[{"id": "ca", "desc": "Català"}] * 2),
    *(roster(options=[{"id": "id", "desc": "desc", **field}]) for field in INVALID_OPTIONS),
])
def test_partial_or_malformed_communication_data_is_unavailable(value):
    with pytest.raises(ManagementError):
        ContactLanguages.parse(value)
