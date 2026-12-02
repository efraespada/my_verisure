# Management automation admission implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow supported management reads and individually enabled non-SMS writes from HA automations, preserving owner permission and stopping protected challenges without sending SMS.

**Architecture:** A pure application policy owns management origin, the explicit automation write catalog, fail-closed option parsing and the public intervention result. HA services derive origin from the server-created context; the coordinator applies the same entry policy before authentication and immediately before repository dispatch. Private reconfiguration remains interactive and owns SMS delivery and verification.

**Tech stack:** Python 3.14, pinned HA Core 2026.11.2 harness, probatio, HA selectors, pytest and contextual branch coverage. Household runtime remains the verified `64ec4f3` build until a separate reviewed deployment.

Execution is inline in the current authorized goal. This plan covers APP-10 and the shared admission needed by APP-9. The panel and device presentation will consume this policy in a subsequent independently testable slice. No household write is part of these tests.

## File ownership

| File | Responsibility |
|---|---|
| `custom_components/my_verisure/core/application/management_access.py` | Pure origin, automation options, admission and intervention result |
| `custom_components/my_verisure/core/tests/unit/test_management_access.py` | Complete policy line/branch matrix |
| `custom_components/my_verisure/coordinator.py` | Entry-local admission, revalidation after awaits, challenge classification |
| `custom_components/my_verisure/management_services.py` | HA context origin and safe public result/error mapping |
| `custom_components/my_verisure/config_flow.py` | Per-entry multiple-choice opt-in and validation |
| `custom_components/my_verisure/core/const.py` | `automation_actions` option key |
| `custom_components/my_verisure/tests/test_management_services.py` | Service permissions, isolation, revocation and challenge acceptance |
| `custom_components/my_verisure/tests/test_config_flow_options_reauth.py` | Defaults, valid opt-in, invalid input and migration |
| `strings.json`, `translations/en.json`, `translations/es.json` | Labels, descriptions and intervention message |
| `scripts/check_project_coverage.py` | Enforce complete coverage of the new policy and existing SMS boundary |

## Task 1: Pure admission contract

- [x] Add failing policy tests using `ManagementAction`, `ManagementOrigin`, `ManagementAccess`, `parse_automation_actions` and `ManagementInterventionRequired`.

```python
@pytest.mark.parametrize("enabled", [False, None, 1, "true"])
def test_disabled_management_rejects_before_any_dispatch(enabled):
    access = ManagementAccess.from_settings(enabled, ["rename_key"])
    with pytest.raises(ManagementError, match="Enable installation management"):
        access.require(ManagementAction.LIST_KEYS, ManagementOrigin.AUTOMATION)


@pytest.mark.parametrize("origin", list(ManagementOrigin))
def test_public_read_requires_no_write_grant(origin):
    ManagementAccess.from_settings(True, []).require(ManagementAction.LIST_KEYS, origin)


def test_unlisted_automation_write_is_denied():
    with pytest.raises(ManagementError, match="not enabled"):
        ManagementAccess.from_settings(True, []).require(
            ManagementAction.RENAME_KEY, ManagementOrigin.AUTOMATION,
        )


def test_only_the_enabled_action_is_admitted():
    access = ManagementAccess.from_settings(True, ["rename_key"])
    access.require(ManagementAction.RENAME_KEY, ManagementOrigin.AUTOMATION)
    with pytest.raises(ManagementError, match="not enabled"):
        access.require(ManagementAction.RENAME_DEVICE, ManagementOrigin.AUTOMATION)
```

- [x] Run the focused test file and confirm missing-policy failure.

```bash
TMPDIR=/private/tmp /private/tmp/my-verisure-protected-venv/bin/python -m pytest -c pytest.ini custom_components/my_verisure/core/tests/unit/test_management_access.py -q
```

- [x] Implement the pure policy. Use an explicit write catalog, rather than automatically allowing future operations. Include current public writes: device/key/reminder rename, sensor modes, chime, legacy/partition delays, Comfort thresholds, routine notices and confirmed appointment scheduling/cancellation. Private Wi-Fi and SMS phases cannot appear in the catalog.

```python
class ManagementOrigin(StrEnum):
    INTERACTIVE = "interactive"
    AUTOMATION = "automation"


def parse_automation_actions(value: object) -> frozenset[ManagementAction]:
    if not isinstance(value, list) or len(value) > len(AUTOMATION_WRITE_ACTIONS):
        raise ManagementError("Select supported automation actions")
    by_value = {action.value: action for action in AUTOMATION_WRITE_ACTIONS}
    actions = set()
    for item in value:
        if not isinstance(item, str) or item not in by_value:
            raise ManagementError("Select supported automation actions")
        actions.add(by_value[item])
    return frozenset(actions)


@dataclass(frozen=True)
class ManagementAccess:
    enabled: bool
    automation_actions: frozenset[ManagementAction]

    @classmethod
    def from_settings(cls, enabled: object, actions: object) -> ManagementAccess:
        try:
            selected = parse_automation_actions(actions)
        except ManagementError:
            selected = frozenset()
        return cls(enabled is True, selected)

    def require(self, action: ManagementAction, origin: ManagementOrigin) -> None:
        if not self.enabled:
            raise ManagementError("Enable installation management in the integration options")
        if not isinstance(action, ManagementAction) or not isinstance(origin, ManagementOrigin):
            raise ManagementError("Unsupported management action or caller")
        if origin is ManagementOrigin.INTERACTIVE:
            return
        if action in PRIVATE_ACTIONS:
            raise ManagementError("This management action requires an interactive administrator")
        if action in WRITE_ACTIONS and (
            action not in AUTOMATION_WRITE_ACTIONS or action not in self.automation_actions
        ):
            raise ManagementError("This action is not enabled for automation in this installation")


class ManagementInterventionRequired(ManagementError):
    def __init__(self, action: ManagementAction) -> None:
        super().__init__("Verisure requires SMS verification. Complete the change through Reconfigure.")
        self.action = action

    def response(self) -> dict[str, str]:
        return {"outcome": "intervention_required", "reason": "sms_verification_required", "action": self.action.value}
```

- [x] Complete the policy matrix: all catalog writes; every private phase; direct interactive behavior; malformed stored values, unknown/read action names and duplicate selection; unknown action/origin; and the safe intervention response. At least 24 distinct cases, no live transport.
- [x] Run policy tests and require zero missed executable lines and branches before committing.

## Task 2: Entry and service admission

- [x] Add service regressions before changing production adapters: no-user read; no-user and inherited-admin-parent write denied by default; exact opt-in success; different entry denied; unknown/non-admin user denied; disabled management; revocation during authentication; challenge with and without response; unload and busy installation behavior.
- [x] Preserve `async_register_admin_service`: the pinned HA wrapper validates any supplied user, while allowing system contexts. Replace only the unconditional no-user rejection with server-derived origin.

```python
origin = (
    ManagementOrigin.AUTOMATION
    if not call.context.user_id or call.context.parent_id is not None
    else ManagementOrigin.INTERACTIVE
)
response = await coordinator.async_manage_installation(action, references, values, origin=origin)
```

- [x] Extend the coordinator signature with keyword-only `origin=ManagementOrigin.INTERACTIVE`, preserving private configuration callers. Add `_require_management_access(action, origin)` using current entry options, and call it before authentication and after all local awaits immediately before repository dispatch.

```python
def _require_management_access(self, action: ManagementAction, origin: ManagementOrigin) -> None:
    options = self.config_entry.options
    ManagementAccess.from_settings(
        options.get(CONF_MANAGEMENT_ENABLED), options.get(CONF_AUTOMATION_ACTIONS, []),
    ).require(action, origin)
```

- [x] Convert an automated key challenge at the coordinator boundary without retaining the challenge in the public result.

```python
try:
    return await repository.execute(action, context, device, values)
except KeyRenameVerificationRequired:
    if origin is ManagementOrigin.AUTOMATION:
        raise ManagementInterventionRequired(action) from None
    raise
```

- [x] Return the safe result when explicitly requested; otherwise raise a translated HA error so an ordinary automation action stops. Catch this before generic `ManagementError`.

```python
except ManagementInterventionRequired as error:
    if call.return_response:
        return error.response()
    raise HomeAssistantError(
        str(error), translation_domain=DOMAIN,
        translation_key="management_intervention_required",
    ) from None
```

- [x] Confirm one repository attempt, zero SMS/confirmation calls, no challenge values in result/error, entry isolation and no dispatch after revocation. Existing private SMS tests must still pass.

## Task 3: Explicit configuration

- [x] Add `CONF_AUTOMATION_ACTIONS = "automation_actions"` to `core/const.py`.
- [x] Add an empty-by-default multiple selector to the existing options form. Keep management as the independent global gate and preserve all other options.

```python
probatio.Optional(
    CONF_AUTOMATION_ACTIONS,
    default=sorted(action.value for action in ManagementAccess.from_settings(
        True, options.get(CONF_AUTOMATION_ACTIONS, []),
    ).automation_actions),
): SelectSelector(SelectSelectorConfig(
    options=sorted(action.value for action in AUTOMATION_WRITE_ACTIONS),
    multiple=True, translation_key="automation_management_actions",
))
```

- [x] Validate the submitted list with `parse_automation_actions` before persisting, normalizing it to sorted action values. Use `invalid_automation_actions` for a rejected setting. Malformed stored values must grant nothing.
- [x] Add EN/ES labels for every exact selector value, explain challenge termination, and add the `management_intervention_required` exception message. Keep selector option sets equal across translations.
- [x] Update the options defaults test with an empty list; add configured/reloaded defaults, rejection and empty-list removal tests.

## Task 4: Verification and review

- [x] Add `management_access.py`, `key_rename.py` and `management_client.py` to the complete-module coverage gate. Run focused tests first, then the pinned full suite and contextual coverage.

```bash
TMPDIR=/private/tmp HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make test-ha-2026-11
HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make type-check lint-critical git-check distribution-check
TMPDIR=/private/tmp HA_PYTHON=/private/tmp/my-verisure-protected-venv/bin/python make coverage
```

- [x] Update the management guide, English foundation/protected-access SDDs and catalog. Mark synthetic admission verification separately from household deployment; record defaults, option migration, context classification, revocation, intervention output and rollback to no automation writes.
- [ ] Review the final diff and tests, commit, update the draft PR toward `develop`, and verify CI on the exact head. Do not treat this policy slice as completion of the panel/device surface or other capability SDDs.
- [ ] A later household deployment must preserve existing options, use no enabled automation writes by default and retain the current runtime rollback. No alarm or provider-setting write is needed to verify default admission.
