# Shared management panel catalog implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Provide the authenticated, installation-scoped capability catalog needed by the My Verisure panel and device controls, without provider requests or new mutation paths.

**Architecture:** Pure policy projects current inventory and the existing owner/service eligibility into bounded UI data. The HA adapter maps opaque references to available device-registry records and exposes a synchronous administrator-only WebSocket command. Changes continue through the existing typed HA services; private verification remains in its existing private workflow.

**Tech stack:** Python 3.14, pinned HA 2026.11.2 harness, probatio, WebSocket API, contextual branch coverage. The later visual consumer will use the published `@vypdev/ha-ui@0.1.0-next.5` cohort, verified on 2026-12-02 against upstream `d7495ca304e0aaece0ddd499e792094fa41e5f53` and registry integrity `sha512-MFwp3Jdk+8RjGNtZwpUnVlV67noDZOTSH/yDSdY2HdiMZbyqUR/r4lzbXuvBM4JGlgWgLDFZoYKyTyx7RhkqBg==`.

Execution stays inline under the owner's persistent authorization. This is the first panel implementation task, not completion of APP-9. Rendering, shared device controls, private flow presentation, browser acceptance and household deployment remain required before closing the panel delivery. The current household runtime stays `6ef06d0` during this backend work.

## Task 1: Stable reference and pure projection

Files: modify `core/application/device_inventory.py` and HA `device_inventory.py`; create `core/application/management_view.py` and `core/tests/unit/test_management_view.py` under `custom_components/my_verisure/`.

- [x] Preserve the existing reference algorithm in the pure inventory module and have the HA wrapper delegate to it.

```python
def physical_reference(entry_id: str, installation_id: str, device: InventoryDevice) -> str:
    material = json.dumps((entry_id, installation_id, *device.identity))
    return "physical_" + sha256(material.encode("utf-8")).hexdigest()
```

- [x] Add failing tests for the exact old reference digest, installation/entry separation, known and unknown panels, owner/guest, positive/absent/inactive/hidden service entitlements, missing capabilities, disabled management, stale reads, duplicate device codes, inactive devices, missing code, malformed/oversized labels, private-field exclusion and the 512-row bound.

```python
def test_disabled_management_has_inventory_without_executable_actions(snapshot):
    view = management_view(snapshot, entry_id="entry", installation_id="test",
                           panel="SDVFAST", capabilities="caps", enabled=False, fresh=True)
    assert view["reason"] == "management_disabled"
    assert view["devices"][0]["actions"] == []
    assert "provider-id" not in repr(view)
```

- [x] Implement this complete public projection contract:

```python
management_view(snapshot, *, entry_id, installation_id, panel, capabilities, enabled, fresh)
# {
#   "management_enabled": bool,
#   "reason": None | "management_disabled" | "stale" |
#             "capabilities_unavailable" | "inventory_unavailable",
#   "panel": known_panel_or_none,
#   "actions": sorted_public_installation_action_codes,
#   "devices": [{"reference": opaque_reference, "alias": bounded_alias_or_none,
#                "family": bounded_family_or_unknown, "active": bool,
#                "actions": sorted_public_device_action_codes}]
# }
```

Use `ManagementContext.from_snapshot` and `supports` as the eligibility authority. Require `enabled is True`, `fresh is True`, a recognized panel and a non-empty capability value before returning executable actions. Retain cached inventory when actions are denied. Exclude all `PRIVATE_ACTIONS`; do not include credentials, service configs, provider IDs, zone codes or capability tokens. Suppress every action for a non-unique device code, matching coordinator target resolution. Return no inventory for a collection exceeding 512 normalized rows. Invalid family values become `Unknown`; invalid aliases become `None`.

- [x] Run focused tests red, implement, then require zero missed executable lines and branches for `management_view.py`.

```bash
TMPDIR=/private/tmp HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make test-core
```

## Task 2: Administrator WebSocket adapter

Files: create `custom_components/my_verisure/management_websocket.py` and `tests/test_management_websocket.py`; modify `integration.py`.

- [x] Add WebSocket tests before the adapter. Use the real HA client fixture and register commands in the test instance. Prove administrator success, non-admin denial, malformed schema rejection, no implicit installation fallback, foreign-domain/unloaded/wrong-runtime entry denial, multi-entry isolation, disabled registry target filtering, stale metadata and zero provider calls.
- [x] Register `my_verisure/management/catalog` from component setup, with this schema and decorator order:

```python
@websocket_api.websocket_command(probatio.All(probatio.Schema({
    "type": "my_verisure/management/catalog",
}, extra=probatio.ALLOW_EXTRA)))
@websocket_api.require_admin
@callback
def websocket_management_catalog(hass, connection, msg):
    if set(msg) - {"id", "type", "config_entry_id"} or (
        "config_entry_id" in msg and (
            not isinstance(msg["config_entry_id"], str)
            or not 1 <= len(msg["config_entry_id"]) <= 128
        )
    ):
        connection.send_error(msg["id"], "invalid_format", "Unsupported management catalog request")
        return
    connection.send_result(msg["id"], management_catalog(hass, msg.get("config_entry_id")))
```

Validate endpoint fields in the handler because HA's generic schema error formatting echoes invalid values into error logs. HA itself can log incoming WebSocket bodies at DEBUG before dispatch; this adapter cannot redact that earlier boundary. Keep private forms on their private transport and never send their values to the catalog.

- [x] `management_catalog(hass, None)` returns only local `{entry_id, title, ready}` entries and `selected: None`. A selected ID must resolve to one loaded My Verisure entry with its own coordinator and installation ID. Missing, foreign, unloaded, closing or mismatched runtime entries return a fixed safe unavailable error. Never choose a different installation after a bad ID.
- [x] Build `selected` with the pure projection, then include only registry devices containing the exact entry and reference, with `disabled` false. Add each HA `device_id`, not the provider ID. Build from the coordinator snapshot and current entry options on every request; hold no entry or task in a global cache. Thus unload and permission changes take effect immediately.
- [x] Register the command from `integration.async_setup`. It owns no provider calls, timers or entry listeners; HA owns the global command lifetime. No additional public mutation or secret endpoint is introduced.

## Task 3: Verification and continuation

Files: modify `scripts/check_project_coverage.py`, `specs/app-management-foundation.md`, `specs/catalog.json`; create a technical implementation record under `docs/technical/`.

- [x] Add `core/application/management_view.py` to `COMPLETE_MODULES` and verify the full suite, type check, critical lint, architecture/docs/dependencies and package membership. Stage new runtime files before distribution validation.

```bash
TMPDIR=/private/tmp HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make test-ha-2026-11
HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make type-check lint-critical git-check distribution-check
TMPDIR=/private/tmp COVERAGE_FILE=/private/tmp/my-verisure-panel-catalog.coverage HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make coverage
```

- [ ] Document synthetic backend acceptance separately from the household runtime. Commit the reviewed contract on the existing feature branch and keep PR #12 in draft. Do not claim the panel or device controls are delivered based on an API test.
- [ ] Continue the visual consumer with scoped component registration, entry selection, honest cached/stale presentation, supported device forms, the existing service schemas and private verification. Then complete native device controls and deployment/browser acceptance before closing the panel delivery. Preserve the owner-only arming restriction and manual provider spacing.
