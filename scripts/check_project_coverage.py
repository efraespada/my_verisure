"""Enforce measured production coverage without hiding the CLI or tooling.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# Floors preserve the audited baseline; they do not claim exhaustive coverage.
FLOORS = {
    "custom_components/my_verisure": (85.0, 75.9),
    "cli": (73.0, 60.0),
    "scripts": (77.0, 69.0),
}
COMPLETE_MODULES = (
    "management_entities.py",
    "management_panel.py",
    "text.py",
    "switch.py",
    "core/application/device_management_state.py",
    "core/application/contact_states.py",
    "contact_results.py",
    "contact_entities.py",
    "core/application/remote_revision.py",
    "core/application/invoices.py",
    "core/application/private_pdf.py",
    "invoices_entities.py",
    "invoices_view.py",
    "core/application/contract_document.py",
    "core/api/contract_document_client.py",
    "core/api/key_packet_timing.py",
    "core/application/comfort_observation.py",
    "core/application/comfort_thresholds.py",
    "comfort_entities.py",
    "comfort_view.py",
    "contract_document_view.py",
    "contract_document_entities.py",
    "core/application/panel_observation.py",
    "core/application/panel_exceptions.py",
    "panel_exceptions_entities.py",
    "panel_exceptions_view.py",
    "core/application/wifi_signal.py",
    "wifi_signal_view.py",
    "wifi_signal_entities.py",
    "remote_revision_entities.py",
    "remote_revision_results.py",
    "remote_revision_download.py",
    "private_installation_http.py",
    "private_installation_entities.py",
    "core/application/legacy_installation_users.py",
    "core/application/partitioned_installation_users.py",
    "partitioned_users_entities.py",
    "partitioned_users_view.py",
    "core/application/incident_history.py",
    "core/application/incident_event_context.py",
    "core/application/incident_reported_status.py",
    "core/application/incident_occupancy_report.py",
    "incident_history_read.py",
    "core/api/incident_images.py",
    "legacy_users_entities.py",
    "core/application/long_term_schedule.py",
    "long_term_schedule_entities.py",
    "long_term_schedule_read.py",
    "core/application/action_plan_overview.py",
    "action_plan_entities.py",
    "action_plan_overview_read.py",
    "core/application/contact_language.py",
    "contact_language_entities.py",
    "contact_language_view.py",
    "core/application/installation_alias.py",
    "installation_alias_entities.py",
    "installation_alias_view.py",
    "core/application/connected_camera_inventory.py",
    "connected_camera_inventory_entities.py",
    "connected_camera_inventory_view.py",
    "core/application/smart_lock_status.py",
    "smart_lock_status_entities.py",
    "smart_lock_status_view.py",
    "core/application/smart_lock_settings.py",
    "smart_lock_settings_entities.py",
    "smart_lock_settings_view.py",
    "core/application/sensor_suspensions.py",
    "sensor_suspensions_entities.py",
    "sensor_suspensions_view.py",
    "core/application/system_information.py",
    "system_information_entities.py",
    "system_information_view.py",
    "core/application/svk_sound.py",
    "svk_sound_entities.py",
    "svk_sound_view.py",
    "core/application/doorbell_routing.py",
    "doorbell_routing_entities.py",
    "doorbell_routing_view.py",
    "credential_recovery.py",
    "core/application/conectame_status.py",
    "conectame_status_entities.py",
    "conectame_status_view.py",
    "core/application/panel_power.py",
    "panel_power_entities.py",
    "legacy_users_read.py",
    "management_results.py",
    "core/application/management_view.py",
    "core/application/management_links.py",
    "management_websocket.py",
    "core/application/management_access.py",
    "core/application/key_rename.py",
    "core/application/key_assignment.py",
    "core/application/key_activity.py",
    "core/application/key_tracking.py",
    "core/api/access_keys.py",
    "core/application/protected_key_activation.py",
    "core/api/protected_key_activation_client.py",
    "keyring.py",
    "keyring_read.py",
    "key_activation_config_flow.py",
    "key_assignment_config_flow.py",
    "key_tracking_config_flow.py",
    "core/application/reminders.py",
    "core/application/smart_routine_activation.py",
    "core/application/legacy_program_activation.py",
    "core/application/legacy_program_membership.py",
    "core/application/maintenance.py",
    "core/application/protected_visits.py",
    "core/application/visit_dialogue.py",
    "core/api/protected_visits_client.py",
    "visits_config_flow.py",
    "core/application/protected_batteries.py",
    "core/application/battery_dialogue.py",
    "core/api/protected_batteries_client.py",
    "batteries_config_flow.py",
    "core/application/routine_settings_state.py",
    "routine_settings_results.py",
    "routine_management_entities.py",
    "activity_photo_view.py",
    "core/application/activity_detections.py",
    "core/application/incident_detections.py",
    "core/application/device_alias.py",
    "core/application/reader_quick_locking.py",
    "reader_quick_locking_view.py",
    "reader_quick_locking_entities.py",
    "core/application/activity_photos.py",
    "core/application/private_history.py",
    "core/application/inbox_read_state.py",
    "core/api/inbox_read_state_client.py",
    "inbox_read_config_flow.py",
    "core/application/private_history_state.py",
    "private_history_results.py",
    "history_management_entities.py",
    "core/application/protected_codewords.py",
    "core/api/protected_codewords_client.py",
    "core/application/codewords_dialogue.py",
    "codewords_config_flow.py",
    "user_pin_config_flow.py",
    "terminals_config_flow.py",
    "core/application/trusted_terminals.py",
    "core/application/terminal_dialogue.py",
    "core/api/trusted_terminals_client.py",
    "core/application/user_pin.py",
    "core/application/legacy_user_pin.py",
    "core/application/private_sms.py",
    "core/application/protected_user_pin.py",
    "core/application/user_pin_dialogue.py",
    "core/api/protected_user_pin_client.py",
    "core/api/private_operation_response.py",
    "core/application/panel_delay_change.py",
    "core/application/wifi_form.py",
    "wifi_config_flow.py",
    "core/application/panel_settings_state.py",
    "panel_settings_results.py",
    "panel_management_entities.py",
    "select.py",
    "core/api/management_client.py",
    "core/application/camera_placeholders.py",
    "core/application/polling.py",
    "core/camera_placeholder_store.py",
    "core/camera_image_sanitizer.py",
    "core/use_cases/implementations/create_dummy_camera_images_use_case_impl.py",
    "core/utils/jwt_utils.py",
)


def check_coverage(report: dict[str, Any], root: Path = ROOT) -> list[str]:
    """Require branch data, every production file and each scope's baseline."""
    errors: list[str] = []
    if report.get("meta", {}).get("branch_coverage") is not True:
        return ["branch measurement is required"]
    files = report.get("files", {})
    for module in COMPLETE_MODULES:
        name = f"custom_components/my_verisure/{module}"
        result = files.get(name)
        if result is None or result["missing_lines"] or result["missing_branches"]:
            errors.append(f"{name}: complete executable line/branch coverage required")
    for scope, (line_floor, branch_floor) in FLOORS.items():
        expected = {
            path.relative_to(root).as_posix()
            for path in (root / scope).rglob("*.py")
            if "tests" not in path.relative_to(root / scope).parts
            and path.name != "conftest.py"
        }
        missing = sorted(expected - files.keys())
        if missing:
            errors.append(
                f"{scope}: files missing from measurement: {', '.join(missing)}"
            )
            continue
        if not expected:
            errors.append(f"{scope}: production source is missing")
            continue
        covered_lines = statements = covered_branches = branches = 0
        for name in expected:
            summary = files[name]["summary"]
            covered_lines += summary["covered_lines"]
            statements += summary["num_statements"]
            covered_branches += summary["covered_branches"]
            branches += summary["num_branches"]
        line_percentage = 100 * covered_lines / statements if statements else 0
        branch_percentage = 100 * covered_branches / branches if branches else 0
        if line_percentage < line_floor or branch_percentage < branch_floor:
            errors.append(
                f"{scope}: {line_percentage:.2f}% lines / "
                f"{branch_percentage:.2f}% branches, required "
                f"{line_floor:g}% / {branch_floor:g}%"
            )
    return errors


def main() -> int:
    try:
        report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        errors = check_coverage(report)
    except (IndexError, OSError, ValueError, KeyError, TypeError, AttributeError):
        print("PROJECT_COVERAGE_FAILED: invalid or missing report", file=sys.stderr)
        return 1
    if errors:
        print("PROJECT_COVERAGE_FAILED: " + "; ".join(errors), file=sys.stderr)
        return 1
    print("PROJECT_COVERAGE_OK: integration, CLI and tooling baselines preserved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
