"""Verify reader grants and the installation-wide doorbell projection."""

from dataclasses import replace

import pytest

from custom_components.my_verisure.core.application.doorbell_routing import DoorbellScope, doorbell_readers, doorbell_routing
from custom_components.my_verisure.core.application.management import ManagementContext, ManagementError
from custom_components.my_verisure.core.application.svk_sound import SvkSoundTarget


def reader(identifier, *, family="VK", active=True, config=None, service="508"):
    return {"id": identifier, "type": family, "is_active": active, "config": config, "id_service": service}


def snapshot(rows):
    return {"detailed_installation": {"installation": {"numinst": "invented", "devices": rows}}}


def test_readers_need_positive_hardware_evidence_and_unambiguous_identity():
    enabled = {"flags": {"doorbell_button": True}}
    disabled = {"flags": {"doorbell_button": False}}
    rows = [reader("enabled", config=enabled), reader("disabled", config=disabled), reader("absent"),
            reader("flags", config={"flags": None}), reader("wrong flag", config={"flags": {"doorbell_button": 1}}),
            reader("other", family="MG", config=enabled), reader("inactive", active=False, config=enabled),
            reader("duplicate", config=enabled), reader("duplicate"), reader([], config=enabled),
            reader("bad service", service=[], config=enabled), None]
    expected = doorbell_readers("entry", "invented", snapshot(rows[:2]))
    assert len(expected) == 2 and all(value.startswith("physical_") for value in expected)
    assert doorbell_readers("entry", "invented", snapshot(rows)) == expected
    assert not doorbell_readers("entry", "another", snapshot(rows))


@pytest.fixture
def scope():
    context = ManagementContext("invented", "SDVECUD", "grant", {"508": {}})
    reader = "physical_" + "a" * 64
    keypad = SvkSoundTarget("physical_" + "b" * 64, "VV09", None)
    return context, reader, keypad, DoorbellScope.open(context, "session", (reader,), (keypad,))


def test_scope_is_bound_to_inventory_session_and_grant(scope):
    context, reader, keypad, original = scope
    original.require_context(context, "session")
    with pytest.raises(ManagementError):
        original.require_context(context, "different")
    assert original != DoorbellScope.open(context, "session", (reader,), (replace(keypad, zone="VV01"),))
    for changed, token, readers in [(replace(context, panel="UNKNOWN"), "session", (reader,)),
            (replace(context, services={}), "session", (reader,)), (replace(context, capabilities=""), "session", (reader,)),
            (context, "session", ()), (context, "session", (reader,) * 65), (context, None, (reader,)), (context, "", (reader,))]:
        with pytest.raises(ManagementError):
            DoorbellScope.open(changed, token, readers, (keypad,))


def test_known_empty_unreported_and_unresolved_are_distinct(scope):
    _, _, keypad, current = scope
    assert doorbell_routing({}, current) == {"keypads": None, "unresolved": 0}
    assert doorbell_routing({"config": {}}, current) == {"keypads": None, "unresolved": 0}
    assert doorbell_routing({"config": {"bindings": []}}, current) == {"keypads": [], "unresolved": 0}
    payload = {"id": "internal id", "isActive": False, "config": {"bindings": [
        {"action": ["VV09", "VV44", "VV44"]}, {"action": "VV09"}, {"action": "VV43"},
    ]}}
    assert doorbell_routing(payload, current) == {"keypads": [keypad.reference], "unresolved": 2}


@pytest.mark.parametrize("config", [[], {"bindings": "bad"}, {"bindings": [{}] * 65}, {"bindings": [None]},
    {"bindings": [{}]}, {"bindings": [{"action": ["VV09"] * 65}]}, {"bindings": [{"action": [1]}]},
    {"bindings": [{"action": ""}]}, {"bindings": [{"action": "x" * 65}]}, {"bindings": [{"action": "line\n"}]},
    {"bindings": [{"action": [str(i) for i in range(64)]}, {"action": "65"}]}])
def test_malformed_or_excessive_bindings_fail_closed(scope, config):
    with pytest.raises(ManagementError):
        doorbell_routing({"config": config}, scope[3])
