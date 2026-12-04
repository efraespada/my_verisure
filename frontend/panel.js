import { LitElement, html, css } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { HaCard } from "@vypdev/ha-ui/card";
import { HaButton } from "@vypdev/ha-ui/button";
import { cardState } from "@vypdev/ha-ui/card-contracts";
import { buttonState } from "@vypdev/ha-ui/button-contracts";
import { PanelController } from "./controller.js";
import { KeyAliasFlow } from "./protected-flow.js";
import { delayBaseline, delayAllowed } from "./delays.js";
import { WifiFlow } from "./wifi-flow.js";
import { CodewordsFlow } from "./codewords-flow.js";
import { UserPinFlow } from "./user-pin-flow.js";
import { userPinView } from "./user-pin-view.js";
import { TerminalsFlow } from "./terminals-flow.js";
import { terminalsView } from "./terminals-view.js";
import { VisitsFlow } from "./visits-flow.js";
import { visitsView } from "./visits-view.js";
import { BatteriesFlow } from "./batteries-flow.js";
import { batteriesView } from "./batteries-view.js";
import { codewordsView } from "./codewords-view.js";
import { entryRoute, keyDeviceRoute } from "./entry-route.js";
import { Keyring } from "./keyring.js";
import { KeyActivationFlow } from "./key-activation-flow.js";
import { KeyAssignmentFlow } from "./key-assignment-flow.js";
import { KeyTrackingFlow } from "./key-tracking-flow.js";
import { KeyActivity, keyActivityAllowed } from "./key-activity.js";
import { routinesView } from "./routines-view.js";
import { historyView } from "./history-view.js";
import { ActivityExport, activityExportSelection } from "./activity-export.js";
import { ActivityPhotoRead, activityPhotoTargets } from "./activity-photo.js";
import { inboxSelections } from "./history.js";
import { InboxReadFlow } from "./inbox-read-flow.js";
import { contactModel, contactsAllowed } from "./contact-states.js";
import { remoteRevisionAllowed, remoteRevisionModel, remoteRevisionReport } from "./remote-revision.js";
import { LegacyUsers, legacyUsersScope } from "./legacy-users.js";
import { PartitionedUsersRead, partitionedUsersScope, partitionPermissionLabels } from "./partitioned-users.js";
import { ConnectedCameraInventory, cameraCapabilities, cameraInventoryScope } from "./connected-camera-inventory.js";
import { SmartLockStatusRead, smartLockStatusScope } from "./smart-lock-status.js";
import { SmartLockSettingsRead, doorAssistantTimes, smartLockAutolockTimes, smartLockSettingsDevices, smartLockSettingsScope } from "./smart-lock-settings.js";
import { SensorSuspensionsRead, sensorSuspensionDevices, sensorSuspensionsScope } from "./sensor-suspensions.js";
import { SystemInformationRead, systemInformationFields, systemInformationScope } from "./system-information.js";
import { MaintenanceHistoryRead, maintenanceHistoryScope } from "./maintenance-history.js";
import { comfortScope } from "./comfort.js";
import { ComfortThresholdRead, comfortThresholdFields } from "./comfort-thresholds.js";
import { SvkSoundRead, svkSoundDevices, svkSoundFields, svkSoundOptions, svkSoundPreset, svkSoundScope } from "./svk-sound.js";
import { DoorbellRoutingRead, doorbellScope } from "./doorbell-routing.js";
import { ReaderQuickLockingRead, readerQuickLockingScope } from "./reader-quick-locking.js";
import { ConectameStatusRead, conectameStatusScope } from "./conectame-status.js";
import { activityEventDescription } from "./activity-event-description.js";
import { panelPowerModel } from "./panel-power.js";
import { PanelExceptionsRead, panelExceptionsScope } from "./panel-exceptions.js";
import { InstallationAlias, installationAliasScope, validInstallationAlias } from "./installation-alias.js";
import { ContactLanguage, contactLanguageScope } from "./contact-language.js";
import { ActionPlans, actionPlanScope } from "./action-plans.js";
import { LongTermSchedule, longTermScheduleScope } from "./long-term-schedule.js";
import { IncidentHistory, incidentHistoryScope } from "./incident-history.js";
import { incidentEventText } from "./incident-events.js";
import { incidentSummaryText } from "./incident-summary.js";
import { historicalPhotoView } from "./historical-photo-view.js";
import { InvoicesRead, invoiceScope } from "./invoices.js";
import { ContractDocument, contractScope } from "./contract-document.js";
import { WifiSignalRead, wifiSignalScope } from "./wifi-signal.js";

// Classes are registered only under this integration's names, never ha-ui's globals.
if (!customElements.get("my-verisure-card-v1"))
  customElements.define("my-verisure-card-v1", class extends HaCard {});
if (!customElements.get("my-verisure-button-v1"))
  customElements.define("my-verisure-button-v1", class extends HaButton {});

const messages = {
  en: {
    contact_states: "Magnetic contacts",
    read_contact_states: "Read magnetic contacts",
    contacts_read_confirmed: "Contact status received",
    remote_revision: "Last remote inspection",
    read_remote_revision: "Read last remote inspection",
    remote_revision_received: "Remote inspection response received",
    remote_revision_date: "Date reported by Verisure",
    remote_revision_missing: "Verisure has no reported date for this read.",
    report_download: "Download inspection report",
    report_downloaded: "Inspection report sent to your browser.",
    report_unavailable: "The inspection report could not be downloaded.",
    report_intervention: "Open the official Verisure app to verify access to this report.",
    report_paused: "Verisure temporarily paused requests. Try again after the pause.",
    legacy_users: "Verisure secondary accounts",
    legacy_users_read: "Read secondary accounts",
    legacy_users_empty: "No secondary accounts were found for this installation.",
    legacy_users_partial: "Accounts with incomplete membership information were omitted",
    legacy_users_unavailable: "The secondary accounts could not be read.",
    legacy_users_intervention: "Open the official Verisure app to verify access to these accounts.",
    legacy_users_hide: "Hide secondary accounts",
    partitioned_users: "Verisure installation users",
    partitioned_users_read: "Read installation users",
    partitioned_users_hide: "Hide installation users",
    partitioned_users_empty: "Verisure reported no installation users.",
    partitioned_users_unavailable: "The installation users could not be read.",
    partitioned_users_verification: "Verify access in the official Verisure app.",
    partitioned_users_paused: "Verisure is temporarily limiting requests.",
    partitioned_users_unnamed: "User",
    partitioned_users_role: "Role",
    partitioned_users_owner: "Owner",
    partitioned_users_admin: "Administrator",
    partitioned_users_restricted: "Restricted",
    partitioned_users_minimum: "Minimum access",
    partitioned_users_app: "App access",
    partitioned_users_pin: "PIN configured",
    partitioned_users_permissions: "Permissions by mode",
    partitioned_users_permissions_empty: "Verisure reported no mode entries.",
    partitioned_users_permissions_unknown: "Verisure did not report usable mode permissions.",
    partitioned_users_mode: "Mode",
    partitioned_users_enter: "Arm",
    partitioned_users_leave: "Disarm",
    partitioned_users_yes: "Yes",
    partitioned_users_no: "No",
    partitioned_users_unknown: "Unknown",
    camera_inventory: "Verisure camera inventory",
    camera_inventory_read: "Read camera inventory",
    camera_inventory_hide: "Hide camera inventory",
    camera_inventory_unavailable: "The camera inventory could not be read.",
    camera_inventory_verification: "Verify camera access in the official Verisure app.",
    camera_inventory_paused: "Verisure is temporarily limiting requests.",
    camera_inventory_reported: "Capabilities reported by Verisure",
    camera_inventory_empty: "No cameras reported",
    camera_inventory_unknown: "Verisure did not report this family",
    camera_inventory_unnamed: "Camera without a reported name",
    camera_inventory_omitted: "Cameras without an unambiguous identity",
    smart_lock_status: "Verisure smart locks",
    smart_lock_status_read: "Read reported lock state",
    smart_lock_status_hide: "Hide lock status",
    smart_lock_status_unavailable: "The lock state could not be read.",
    smart_lock_status_verification: "Verify access in the official Verisure app.",
    smart_lock_status_paused: "Verisure is temporarily limiting requests.",
    smart_lock_status_unnamed: "Lock without a reported name",
    smart_lock_status_reported: "Last reported lock state",
    smart_lock_status_no_time: "Observation time unavailable",
    smart_lock_settings: "Verisure lock settings",
    smart_lock_settings_read: "Read lock settings",
    smart_lock_settings_hide: "Hide lock settings",
    smart_lock_settings_unavailable: "The lock settings could not be read.",
    smart_lock_settings_latch: "Door assistant delay",
    smart_lock_settings_autolock: "Automatic locking",
    smart_lock_settings_delay: "Automatic locking delay",
    smart_lock_settings_on: "Enabled",
    smart_lock_settings_off: "Disabled",
    smart_lock_assistant_choose: "Door assistant setting",
    smart_lock_assistant_save: "Confirm and save door assistant",
    smart_lock_assistant_discard: "Discard proposed change",
    smart_lock_assistant_saved: "Verisure confirmed the saved door assistant setting.",
    smart_lock_autolock_saved: "Verisure confirmed the saved automatic locking setting.",
    smart_lock_autolock_choose: "Set automatic locking",
    smart_lock_autolock_delay: "Set automatic locking delay",
    smart_lock_autolock_save: "Confirm and save automatic locking",
    smart_lock_assistant_same: "Verisure confirmed that the setting already matched.",
    smart_lock_assistant_unconfirmed: "The save could not be confirmed. Read the lock settings before trying again.",
    smart_lock_assistant_accepted_verification: "Verisure accepted the change. Verify access in the official app and read the lock settings again.",
    sensor_suspensions: "Verisure sensor suspensions",
    sensor_suspensions_all: "Entire installation",
    sensor_suspensions_target: "Detector to check",
    sensor_suspensions_read: "Read suspensions",
    sensor_suspensions_hide: "Hide suspensions",
    sensor_suspensions_unavailable: "The sensor suspensions could not be read.",
    sensor_suspensions_active: "Verisure reports the detector as active.",
    sensor_suspensions_suspended: "Verisure reports the detector as suspended.",
    sensor_suspensions_unknown: "The detector's status is unknown.",
    sensor_suspensions_empty: "Verisure returned an empty suspension list.",
    sensor_suspensions_incomplete: "Verisure's suspension list is incomplete.",
    sensor_suspensions_unmatched: "Detector not matched to Home Assistant",
    sensor_suspensions_reported_time: "Reported schedule date and time",
    smart_lock_state_unknown: "Unknown",
    smart_lock_state_unlocked: "Unlocked",
    smart_lock_state_locked: "Locked",
    smart_lock_state_blocked: "Lock blocked",
    smart_lock_state_busy: "Lock busy",
    smart_lock_state_connection_error: "Connection error",
    smart_lock_state_battery_error: "Battery error",
    smart_lock_state_timeout: "Timed out",
    system_information: "Verisure system information",
    system_information_read: "Read system information",
    system_information_hide: "Hide system information",
    system_information_panel_type: "Panel type",
    system_information_panel_version: "Panel version",
    system_information_installation_date: "Installation date",
    system_information_unknown: "Unreported",
    system_information_unavailable: "The system information could not be read.",
    system_information_verification: "Verify access in the official Verisure app.",
    system_information_paused: "Verisure is temporarily limiting requests.",
    maintenance_history: "Verisure maintenance history",
    maintenance_history_read: "Read maintenance history",
    maintenance_history_hide: "Hide maintenance history",
    maintenance_history_empty: "Verisure reported no past visits.",
    maintenance_history_omitted: "Visits without readable details",
    maintenance_history_unavailable: "The maintenance history could not be read.",
    maintenance_history_verification: "Verify access in the official Verisure app.",
    maintenance_history_paused: "Verisure is temporarily limiting requests.",
    maintenance_history_visit: "Visit",
    maintenance_history_date: "Date",
    maintenance_history_description: "Work reported",
    maintenance_history_technician: "Technician",
    svk_sound: "Verisure keypad sound levels",
    svk_sound_read: "Read sound levels",
    svk_sound_hide: "Hide sound levels",
    svk_sound_keypad: "Verisure keypad",
    svk_sound_entry_exit: "Entry and exit sounds",
    svk_sound_general: "General sounds",
    svk_sound_voice: "Voice messages and alerts",
    svk_sound_low: "Low",
    svk_sound_medium: "Medium",
    svk_sound_high: "High",
    svk_sound_very_high: "Very high",
    svk_sound_received: "Received by Home Assistant",
    svk_sound_save: "Save sound levels",
    svk_sound_saved: "Verisure confirmed the saved sound levels.",
    svk_sound_unavailable: "The sound levels are unavailable. Read the keypad again before editing.",
    svk_sound_verification: "Verify access in the official Verisure app.",
    svk_sound_verify_result: "Verify access in the official Verisure app and read the keypad before trying again.",
    svk_sound_unconfirmed: "Verisure could not confirm the change. Read the keypad before trying again.",
    svk_sound_paused: "Verisure is temporarily limiting requests. Read the keypad once requests resume.",
    doorbell_routing: "Verisure doorbell destinations",
    wifi_signal: "Verisure panel Wi-Fi signal",
    wifi_signal_read: "Measure Wi-Fi signal",
    wifi_signal_hide: "Hide Wi-Fi signal",
    wifi_signal_level: "Signal level",
    wifi_signal_disconnected: "The panel reported that it is disconnected from Wi-Fi.",
    wifi_signal_unknown: "Verisure did not report a signal level.",
    wifi_signal_unavailable: "The panel Wi-Fi signal could not be measured.",
    wifi_signal_paused: "Verisure is temporarily limiting requests.",
    wifi_signal_verification: "Verify access in the official Verisure app.",
    wifi_signal_verify_result: "Verisure accepted the measurement. Check the result in the official Verisure app.",
    doorbell_description: "Verisure reports these keypad destinations for this installation.",
    doorbell_read: "Read doorbell destinations",
    doorbell_hide: "Hide doorbell destinations",
    doorbell_empty: "No keypad destination was identified.",
    doorbell_unresolved: "Unidentified destinations",
    doorbell_unavailable: "The doorbell destinations could not be read.",
    doorbell_verification: "Verify access in the official Verisure app.",
    doorbell_paused: "Verisure is temporarily limiting requests.",
    quick_locking: "Closing the door without authentication",
    quick_locking_read: "Read reader settings",
    quick_locking_hide: "Hide reader settings",
    quick_locking_reader: "Reader",
    quick_locking_enabled: "Enabled on all reported readers",
    quick_locking_disabled: "Disabled on all reported readers",
    quick_locking_mixed: "Readers report different settings",
    quick_locking_unknown: "Installation setting unconfirmed",
    quick_locking_unreported: "Not reported",
    quick_locking_empty: "No readers reported",
    quick_locking_omitted: "Unattributed reader records",
    quick_locking_unavailable: "The reader settings could not be read.",
    quick_locking_verification: "Verify access in the official Verisure app.",
    quick_locking_paused: "Verisure is temporarily limiting requests.",
    quick_locking_allow: "Allow closing without authentication",
    quick_locking_require: "Require authentication to close",
    quick_locking_review: "Change for all readers",
    quick_locking_save: "Save for all readers",
    quick_locking_discard: "Discard proposed change",
    quick_locking_saved: "Verisure confirmed the setting for every reader.",
    quick_locking_unchanged: "All readers already report the requested setting.",
    quick_locking_unconfirmed: "Verisure could not confirm the change. Read the reader settings before trying again.",
    quick_locking_verify_result: "Verify the accepted request in the official app, then read the current reader settings.",
    conectame_status: "Conéctame service status",
    conectame_status_read: "Read Conéctame status",
    conectame_status_hide: "Hide Conéctame status",
    conectame_status_enabled: "Enabled for this installation",
    conectame_status_pending: "Pending for this installation",
    conectame_status_disabled: "Disabled for this installation",
    conectame_status_unknown: "Verisure has not reported the service status.",
    conectame_status_received: "Received by Home Assistant",
    conectame_status_manage: "Manage phone enrolment and location in the official Verisure app.",
    conectame_status_unavailable: "The Conéctame status could not be read.",
    conectame_status_verification: "Verify access in the official Verisure app.",
    conectame_status_paused: "Verisure is temporarily limiting requests.",
    panel_power: "Verisure panel power",
    panel_power_mains: "Mains power available",
    panel_power_restored: "Mains power restored",
    panel_power_battery: "Running on battery",
    panel_power_no_mains: "Mains power unavailable",
    panel_power_unknown: "Verisure has not reported panel power.",
    panel_power_stale: "The last power reading has expired.",
    panel_power_received: "Received by Home Assistant",
    panel_exceptions: "Verisure panel alerts",
    panel_exceptions_read: "Show alerts from the last poll",
    panel_exceptions_hide: "Hide alerts",
    panel_exceptions_unknown: "Verisure has not reported panel alerts.",
    panel_exceptions_stale: "The last panel alerts reading has expired.",
    panel_exceptions_unavailable: "Panel alerts are unavailable.",
    panel_exceptions_clear: "Verisure reported no panel alerts.",
    panel_exceptions_incomplete: "Verisure's alert list is incomplete.",
    panel_exceptions_open_zone: "Open zone",
    panel_exceptions_tamper: "Tamper",
    panel_exceptions_low_battery: "Low battery",
    panel_exceptions_ac_fault: "Mains power fault",
    panel_exceptions_supervision: "Supervision fault",
    panel_exceptions_battery_fault: "Battery fault",
    panel_exceptions_unknown_kind: "Unrecognized alert",
    camera_family_samsung: "Samsung",
    camera_family_photo_detector: "Photo detectors",
    camera_family_vc4: "VC4",
    camera_family_verisure: "Verisure",
    camera_family_arlo_linked: "Linked Arlo",
    camera_family_arlo_installation: "Installation Arlo",
    camera_cap_streaming: "Live video",
    camera_cap_gallery: "Gallery",
    camera_cap_settings: "Settings",
    camera_cap_snapshot: "Snapshot",
    camera_cap_streaming_blocked: "Streaming blacklist",
    camera_cap_yes: "Yes",
    camera_cap_no: "No",
    installation_alias: "Verisure installation alias",
    installation_alias_read: "Read installation alias",
    installation_alias_hide: "Hide installation alias",
    installation_alias_current: "Current alias in Verisure",
    installation_alias_absent: "No alias reported",
    installation_alias_input: "New alias in Verisure",
    installation_alias_save: "Confirm installation alias change",
    installation_alias_saved: "Verisure confirmed the new installation alias.",
    installation_alias_same: "The installation already had this alias.",
    installation_alias_unavailable: "The alias could not be confirmed. Read it again before changing it.",
    installation_alias_verification: "Verify access in the official Verisure app.",
    installation_alias_verify_result: "Verisure accepted the change. Verify the current alias in the official app before trying again.",
    installation_alias_unconfirmed: "Verisure did not confirm the change. Read the alias before trying again.",
    installation_alias_paused: "Verisure is temporarily limiting requests. Read the alias before attempting another change.",
    contact_details: "Installation contact details",
    contact_details_read: "Read verification status and language",
    contact_details_hide: "Hide installation contact details",
    contact_email_status: "Email verification",
    contact_phone_status: "Phone verification",
    contact_status_UNKNOWN: "Verification needed",
    contact_status_SOFT_VALIDATED: "Verification needed",
    contact_status_IN_PROGRESS: "Verification in progress",
    contact_status_FAILED: "Verification failed",
    contact_status_unreported: "No confirmed status",
    contact_status_official: "Complete verification in the official Verisure app.",
    contact_language: "Contact language",
    contact_language_for_verisure: "Language Verisure uses to communicate about this installation",
    contact_language_choose: "New contact language",
    contact_language_save: "Confirm contact language change",
    contact_language_saved: "Verisure confirmed the new contact language.",
    contact_language_same: "The contact language was already set to this value.",
    contact_language_unavailable: "The contact details could not be confirmed. Read them again before changing the language.",
    contact_language_verification: "Verify access in the official Verisure app.",
    contact_language_verify_result: "Verisure accepted the change. Verify the current language in the official app before trying again.",
    contact_language_unconfirmed: "Verisure did not confirm the change. Read the contact language before trying again.",
    contact_language_paused: "Verisure is temporarily limiting requests. Read the language before attempting another change.",
    action_plans: "Action plans",
    action_plans_read: "Read plan overview",
    action_plans_hide: "Hide overview",
    action_plans_general: "General plan",
    action_plans_vacation: "Vacation plan",
    action_plans_present: "Reported by Verisure",
    action_plans_absent: "Not reported by Verisure",
    action_plans_enabled: "Recorded vacation setting",
    action_plans_on: "Enabled",
    action_plans_off: "Disabled",
    action_plans_unavailable: "The action plan overview could not be read.",
    action_plans_intervention: "Open the official Verisure app to verify access to action plans.",
    action_plans_paused: "Verisure is temporarily limiting requests.",
    long_term_schedule: "Long-term connection schedule",
    long_term_schedule_read: "Read schedule",
    long_term_schedule_hide: "Hide schedule",
    long_term_schedule_empty: "Verisure has no long-term connection scheduled.",
    long_term_schedule_unavailable: "The long-term schedule could not be read.",
    long_term_schedule_intervention: "Open the official Verisure app to verify access to this schedule.",
    long_term_schedule_paused: "Verisure is temporarily limiting requests.",
    long_term_schedule_start: "Start",
    long_term_schedule_end: "End",
    long_term_schedule_interior: "Scheduled interior mode",
    long_term_schedule_exterior: "Scheduled perimeter mode",
    long_term_schedule_clock: "Times are shown as reported by Verisure. The time zone is unverified.",
    long_term_mode_UNKNOWN: "No mode specified",
    long_term_mode_DISARM: "Disarm",
    long_term_mode_ARM_DAY: "Arm partial day",
    long_term_mode_ARM_NIGHT: "Arm partial night",
    long_term_mode_ARM_TOTAL: "Arm total",
    long_term_mode_DISARM_PERIMETER: "Disarm perimeter",
    long_term_mode_ARM_PERIMETER: "Arm perimeter",
    incidents: "Verisure incident history",
    invoices: "Verisure invoices",
    contract_document: "Verisure installation contract",
    contract_read: "Download contract PDF",
    contract_cancel: "Close contract",
    contract_phone: "Phone for verification",
    contract_send: "Send SMS",
    contract_code: "SMS verification code",
    contract_verify: "Verify and download",
    contract_sms_sent: "Verisure sent the SMS. Enter the code to download the contract.",
    contract_input_invalid: "Select an available phone or enter the current verification code.",
    contract_intervention: "Verify access to the contract in the official Verisure app.",
    contract_paused: "Verisure is temporarily limiting requests.",
    contract_unavailable: "The Verisure installation contract could not be read.",
    contract_empty: "Verisure returned no downloadable contract.",
    contract_downloaded: "The contract PDF was sent to your browser downloads.",
    invoices_read: "Read invoices",
    invoices_hide: "Hide invoices",
    invoices_empty: "Verisure returned no invoices.",
    invoices_omitted: "Invoices without a complete document reference",
    invoice_download: "Download PDF",
    invoice_date_unknown: "Date unknown",
    invoices_verification: "Verify access to invoices in the official Verisure app.",
    invoices_paused: "Verisure is temporarily limiting requests.",
    invoices_unavailable: "Invoices could not be read.",
    invoice_download_unavailable: "The invoice could not be downloaded. Read the invoices again before retrying.",
    incidents_read: "Read incidents",
    incidents_hide: "Hide incidents",
    incidents_empty: "Verisure returned no incidents.",
    incidents_partial: "Incidents with missing or invalid references were omitted",
    incidents_open: "Open",
    incidents_closed: "Closed",
    incidents_unknown: "Status unknown",
    incidents_date_unknown: "Date unknown",
    incidents_intervention: "Verify access to incident history in the official Verisure app.",
    incidents_paused: "Verisure has paused requests. Wait before reading incidents again.",
    incidents_unavailable: "Incident history could not be read.",
    incident_detail_read: "Read details",
    incident_detail: "Incident details",
    incident_detail_hide: "Hide details",
    incident_detail_status: "Reported detail status",
    incident_detail_unavailable: "Incident details could not be read. Refresh the incident history before trying again.",
    incident_occupancy_report_download: "Download occupancy report",
    incident_occupancy_report_unavailable: "The occupancy report could not be downloaded.",
    incident_occupancy_report_downloaded: "The report was sent to your browser downloads.",
    incident_photos_show: "View historical photos",
    incident_photos_with_detections: "View photos with detections",
    incident_photos_hide: "Hide photos",
    incident_photos_empty: "Verisure returned no photos for this event.",
    incident_photos_unavailable: "The historical photos could not be read.",
    incident_detections_empty: "No detections reported for these photos.",
    incident_detections_unavailable: "Detections are unavailable for these photos.",
    incident_photo: "Photo from Verisure",
    contact_open: "Open", contact_closed: "Closed", contact_unknown: "Unknown", contact_reported_at: "Reported time",
    installation: "Installation",
    choose: "Choose an installation",
    refresh: "Refresh view",
    devices: "Devices",
    empty: "No physical devices are available.",
    alias: "Name in Verisure",
    save: "Save name",
    read: "Read participation",
    day: "Day mode",
    night: "Night mode",
    chime: "Contact chime",
    on: "Enable",
    off: "Disable",
    yes: "Enabled",
    no: "Disabled",
    unknown: "Not observed",
    pending: "Waiting for Verisure confirmation",
    confirmed: "Saved and verified",
    read_confirmed: "Settings read and verified",
    intervention_required:
      "Verification required. Continue through Reconfigure.",
    unconfirmed:
      "The result could not be confirmed. Check the current setting before retrying.",
    catalog_unavailable:
      "The installation view is unavailable. Refresh to try again.",
    control_unavailable: "This control is unavailable.",
    management_disabled:
      "Installation management is disabled. Enable it in the integration options.",
    stale: "The installation snapshot is stale. Wait for the next update.",
    capabilities_unavailable: "Current permissions are unavailable.",
    inventory_unavailable: "The inventory could not be resolved safely.",
    restricted: "No supported changes are permitted for this device.",
    settings: "Integration and protected settings",
    note: "Device names change in Verisure. Local Home Assistant names and areas are preserved.",
    history: "Last confirmed",
    source: "Source",
    observed: "Observed",
    state: "State",
    device_program: "Device program",
    panel_confirmation: "Panel command confirmation",
    inventory: "Inventory",
    unknown_state: "Unknown",
    stale_state: "Expired",
    unconfirmed_state: "Unconfirmed",
    pending_state: "Pending",
    confirmed_state: "Confirmed",
    title: "Installation management",
    credential_recovery: "Update password in Home Assistant",
    credential_recovery_ready: "Open the reauthentication repair to enter the password you set in Verisure.",
    credential_recovery_repairs: "Open Repairs",
    credential_recovery_unavailable: "Credential recovery could not be opened.",
    comfort: "Comfort and weather",
    read_comfort: "Read Comfort and weather",
    delays: "Entry and exit times",
    read_delays: "Read panel times",
    delay_empty: "No panel time resources have been observed. Read panel times to check.",
    delay_refresh_required: "Read the current panel times before editing. The previous observation or its allowed choices changed.",
    delay_save: "Save time",
    delay_note: "Times are in seconds. Each change uses the confirmed baseline and a new read to verify the result.",
    entry_time_total: "Total entry delay",
    exit_time_total: "Total exit delay",
    entry_time_partial: "Partial entry delay",
    exit_time_partial: "Partial exit delay",
    entry_time: "Entry delay",
    exit_time: "Exit delay",
    panel_configuration: "Panel configuration",
    alarm_partitions: "Partition configuration",
    comfort_confirmed: "Comfort query received",
    comfort_unavailable: "Comfort could not be read. Try again explicitly when requests are available.",
    comfort_verification: "Verify access in the official Verisure app.",
    comfort_paused: "Verisure is temporarily limiting requests.",
    comfort_thresholds: "Comfort alert thresholds",
    comfort_thresholds_read: "Read alert thresholds",
    comfort_thresholds_save: "Save alert thresholds",
    comfort_thresholds_hide: "Close alert thresholds",
    comfort_thresholds_unavailable: "The alert thresholds could not be read.",
    comfort_thresholds_reconcile: "Read the current alert thresholds before saving again.",
    comfort_thresholds_verify_result: "Verify access in the official app, then read the current thresholds.",
    comfort_thresholds_saved: "Verisure confirmed all four alert thresholds.",
    comfort_thresholds_minimum_rule: "Enter whole numbers with each minimum below its maximum.",
    comfort_temperature_min: "Minimum temperature (°C)",
    comfort_temperature_max: "Maximum temperature (°C)",
    comfort_humidity_min: "Minimum humidity (%)",
    comfort_humidity_max: "Maximum humidity (%)",
    indoor: "Comfort sensors",
    outdoor: "Outdoor weather from Verisure",
    indoor_empty: "Verisure returned no Comfort sensors in this query.",
    indoor_unknown: "Verisure did not report the Comfort inventory.",
    weather_unknown: "No outdoor forecast was reported.",
    temperature: "Temperature",
    humidity: "Humidity",
    reading_unknown: "No data",
    comfort_sensor: "Comfort sensor",
    query_received: "Query received",
    sample_time_unknown: "Sensor measurement time was not reported.",
    comfort_history: "Last successful query",
    forecast_days: "Daily forecast",
    forecast_day: "Day",
    minimum: "Minimum",
    maximum: "Maximum",
    menu: "Open sidebar",
    error: "Action unavailable",
    keys: "Rename a key or remote",
    keyring: "Keyring",
    keyring_read: "Read keys and remotes",
    keyring_empty: "Verisure returned no keys or remotes.",
    keyring_unavailable: "The private key inventory is unavailable.",
    keyring_name: "Name in Verisure",
    key_tracking: "Key tracking and alerts",
    key_tracking_controlled: "Tracking",
    key_tracking_email: "Email alerts",
    key_tracking_push: "Push alerts",
    key_tracking_confirm: "Confirm this change in Verisure",
    key_tracking_save: "Save key settings",
    key_tracking_verify_save: "Verify and save settings",
    key_tracking_saved: "Verisure confirmed the key settings.",
    key_tracking_unavailable: "Editing these settings is unavailable for this key. Read the Keyring again.",
    key_tracking_expired: "This key review has expired. Read the Keyring again.",
    key_tracking_paused: "Verisure has paused requests.",
    key_tracking_unconfirmed: "Read the current key settings before repeating the change.",
    key_tracking_partial: "Verisure accepted the initial change. Read the current key settings before taking further action.",
    key_tracking_input_invalid: "Check the settings, confirmation, phone or code.",
    key_tracking_sms_unconfirmed: "Verisure did not confirm the SMS send.",
    key_tracking_sms_sent: "Verisure acknowledged the SMS. Enter the code to finish this change.",
    key_tracking_followup: "Verisure accepted the initial change and requires verification for the additional save.",
    key_tracking_followup_sms_sent: "Verisure acknowledged the SMS for the additional save. Enter the new code.",
    key_activation: "Activation in Verisure",
    key_activation_enable: "Activate key",
    key_activation_disable: "Deactivate key",
    key_activation_confirm: "Confirm this change in Verisure",
    key_activation_enabled: "Verisure confirmed that the key is active.",
    key_activation_disabled: "Verisure confirmed that the key is inactive.",
    key_activation_unavailable: "Activation is unavailable for this key. Read the Keyring again.",
    key_activation_expired: "This key review has expired. Read the Keyring again.",
    key_activation_paused: "Verisure has paused requests.",
    key_activation_unconfirmed: "Read the current activation before repeating the change.",
    key_activation_input_invalid: "Check the confirmation, phone or code.",
    key_activation_sms_unconfirmed: "Verisure did not confirm the SMS send.",
    key_activation_sms_sent: "Verisure acknowledged the SMS. Enter the code to finish this activation change.",
    key_activation_verify_save: "Verify and save activation",
    key_activation_tracking_heading: "Verify key tracking",
    key_activation_tracking_pending: "Verisure reported the new activation. Verify the separate tracking step.",
    key_activation_tracking_sms_sent: "Verisure acknowledged the SMS for the tracking step.",
    key_activation_tracking_verify_save: "Verify tracking",
    key_activation_tracking_unconfirmed: "Verisure reported the new activation. The tracking step remains unconfirmed. Read the key before retrying.",
    key_assignment: "Assign key in Verisure",
    key_assignment_user: "Destination user",
    key_assignment_previous: "Current user",
    key_assignment_unassigned: "Unassigned",
    key_assignment_review: "Review assignment",
    key_assignment_confirm: "Confirm this assignment in Verisure",
    key_assignment_save: "Save assignment",
    key_assignment_verify_save: "Verify and save assignment",
    key_activity: "Key activity in Verisure",
    key_activity_unavailable: "Key activity is unavailable. Read the Keyring again.",
    key_activity_verification_required: "Open this key in Verisure to complete verification.",
    key_activity_empty: "This page has no events attributed to the key.",
    key_activity_unattributed: "Some records on this page could not be attributed to this key.",
    key_activity_next: "Next page",
    key_activity_first: "First page",
    key_assignment_saved: "Verisure confirmed the assignment.",
    key_assignment_unavailable: "Assignment is unavailable for this key. Read the Keyring again.",
    key_assignment_no_users: "No identifiable user has a free compatible slot.",
    key_assignment_expired: "This key review has expired. Read the Keyring again.",
    key_assignment_paused: "Verisure has paused requests.",
    key_assignment_unconfirmed: "Read the current assignment before repeating the change.",
    key_assignment_input_invalid: "Check the selected user, confirmation, phone or code.",
    key_assignment_sms_unconfirmed: "Verisure did not confirm the SMS send.",
    key_assignment_sms_sent: "Verisure acknowledged the SMS. Enter the code to finish this assignment.",
    keyring_active: "Active in Verisure",
    keyring_inactive: "Inactive in Verisure",
    keyring_unknown: "Activation unknown",
    keyring_card: "Open Home Assistant device",
    keyring_unnamed: "Unnamed key or remote",
    key: "Key or remote",
    key_alias: "New alias",
    key_confirm: "Save this alias in Verisure",
    key_continue: "Continue with this change",
    phone: "Verification phone",
    choose_private: "Choose an option",
    send_sms: "Send SMS",
    code: "Six-digit SMS code",
    verify: "Verify and save alias",
    cancel: "Close private form",
    protected_note: "Choose the key and confirm its new alias. This private form expires after five minutes. Closing it cannot undo a change already submitted.",
    protected_sms_sent: "Verisure confirmed sending the SMS. Enter the code to finish this alias change.",
    protected_confirmed: "Verisure confirmed the alias with a new read.",
    protected_input_invalid: "Check the selected option, required confirmation and field format.",
    protected_unconfirmed: "The operation could not be confirmed. Check the current alias before starting again. No automatic retry was made.",
    protected_unavailable: "Key management is unavailable for this installation.",
    protected_expired: "This private form expired. Start a new change after checking the current alias.",
    protected_paused: "Verisure paused requests. Wait before checking the alias or starting again.",
    wifi: "Alarm Wi-Fi",
    wifi_read: "Read Wi-Fi network",
    wifi_change: "Change Wi-Fi network",
    wifi_ssid: "Network name (SSID)",
    wifi_passphrase: "WPA2 passphrase",
    wifi_confirm: "Apply this network change to my alarm",
    wifi_save: "Save Wi-Fi network",
    wifi_close: "Close private Wi-Fi form",
    wifi_note: "Use a compatible WPA2 network. The alarm may lose connectivity while applying the change. This private form expires after five minutes. Closing it cannot undo a change already submitted.",
    wifi_read_note: "This private query expires after five minutes. The reported network name does not establish connection quality.",
    wifi_read_received: "Private Wi-Fi query received",
    wifi_confirmed: "Verisure confirmed the network with a new read.",
    wifi_input_invalid: "Check the network name, WPA2 passphrase and explicit confirmation.",
    wifi_unavailable: "Wi-Fi management is unavailable for this installation.",
    wifi_unconfirmed: "The Wi-Fi result could not be confirmed. Check the current network before starting again. No automatic retry was made.",
    wifi_expired: "This private Wi-Fi form is no longer current. Open a new form to review and confirm the change.",
    wifi_paused: "Verisure paused requests. Wait before checking the network or starting again.",
    routine_refresh_required: "Read the current routines before reviewing a change.",
    routine_invalid_schedule: "Choose a time and at least one weekday. If you enter an end date, choose a date after the start.",
    routine_invalid_creation: "Enter a name and a valid schedule. Select the weekday on which the reminder starts.",
    routine_invalid_program_creation: "Enter a program name, an available mode and a valid schedule. Select the weekday on which the program starts.",
    routine_unconfirmed: "The routine result could not be confirmed. Read it again before another change. No automatic retry was made.",
    routine_read_received: "Routines received from Verisure.",
    routine_saved: "Verisure verified the change with a new read.",
    routine_intervention_required: "Verisure requires personal verification. Complete this operation in the official app.",
    history_read_required: "Choose current history filters or read a fresh page before continuing.",
    history_unconfirmed: "The private read could not be confirmed. Start a new read to reconcile the current source.",
    history_read_received: "Private page received from Verisure.",
    history_intervention_required: "Continue verification for this read in the official Verisure app.",
  },
  es: {
    contact_states: "Contactos magnéticos",
    read_contact_states: "Consultar contactos magnéticos",
    contacts_read_confirmed: "Estado de los contactos recibido",
    remote_revision: "Última revisión remota",
    read_remote_revision: "Consultar última revisión remota",
    remote_revision_received: "Consulta de revisión remota recibida",
    remote_revision_date: "Fecha informada por Verisure",
    remote_revision_missing: "Verisure no ha comunicado una fecha en esta consulta.",
    report_download: "Descargar informe de revisión",
    report_downloaded: "El informe se ha enviado al navegador.",
    report_unavailable: "No se pudo descargar el informe de revisión.",
    report_intervention: "Verifica el acceso al informe en la app oficial de Verisure.",
    report_paused: "Verisure ha pausado las consultas. Vuelve a intentarlo después de la pausa.",
    legacy_users: "Cuentas secundarias de Verisure",
    legacy_users_read: "Consultar cuentas secundarias",
    legacy_users_empty: "No se encontraron cuentas secundarias para esta instalación.",
    legacy_users_partial: "Cuentas omitidas por falta de datos de vinculación",
    legacy_users_unavailable: "No se pudieron consultar las cuentas secundarias.",
    legacy_users_intervention: "Verifica el acceso a estas cuentas en la app oficial de Verisure.",
    legacy_users_hide: "Ocultar cuentas secundarias",
    partitioned_users: "Usuarios de la instalación Verisure",
    partitioned_users_read: "Consultar usuarios de la instalación",
    partitioned_users_hide: "Ocultar usuarios de la instalación",
    partitioned_users_empty: "Verisure no ha comunicado usuarios de la instalación.",
    partitioned_users_unavailable: "No se pudieron consultar los usuarios de la instalación.",
    partitioned_users_verification: "Verifica el acceso en la app oficial de Verisure.",
    partitioned_users_paused: "Verisure está limitando temporalmente las consultas.",
    partitioned_users_unnamed: "Usuario",
    partitioned_users_role: "Rol",
    partitioned_users_owner: "Propietario",
    partitioned_users_admin: "Administrador",
    partitioned_users_restricted: "Restringido",
    partitioned_users_minimum: "Acceso mínimo",
    partitioned_users_app: "Acceso a la app",
    partitioned_users_pin: "PIN configurado",
    partitioned_users_permissions: "Permisos por modo",
    partitioned_users_permissions_empty: "Verisure no ha comunicado entradas por modo.",
    partitioned_users_permissions_unknown: "Verisure no ha comunicado permisos por modo que se puedan mostrar.",
    partitioned_users_mode: "Modo",
    partitioned_users_enter: "Conectar",
    partitioned_users_leave: "Desconectar",
    partitioned_users_yes: "Sí",
    partitioned_users_no: "No",
    partitioned_users_unknown: "Desconocido",
    camera_inventory: "Inventario de cámaras Verisure",
    camera_inventory_read: "Consultar inventario de cámaras",
    camera_inventory_hide: "Ocultar inventario de cámaras",
    camera_inventory_unavailable: "No se pudo consultar el inventario de cámaras.",
    camera_inventory_verification: "Verifica el acceso a las cámaras en la app oficial de Verisure.",
    camera_inventory_paused: "Verisure está limitando temporalmente las consultas.",
    camera_inventory_reported: "Funciones comunicadas por Verisure",
    camera_inventory_empty: "Sin cámaras informadas",
    camera_inventory_unknown: "Verisure no ha informado de esta familia",
    camera_inventory_unnamed: "Cámara sin nombre informado",
    camera_inventory_omitted: "Cámaras sin identidad inequívoca",
    smart_lock_status: "Cerraduras Verisure",
    smart_lock_status_read: "Consultar estado de las cerraduras",
    smart_lock_status_hide: "Ocultar estado de las cerraduras",
    smart_lock_status_unavailable: "No se pudo consultar el estado de las cerraduras.",
    smart_lock_status_verification: "Verifica el acceso en la app oficial de Verisure.",
    smart_lock_status_paused: "Verisure está limitando temporalmente las consultas.",
    smart_lock_status_unnamed: "Cerradura sin nombre informado",
    smart_lock_status_reported: "Último estado comunicado de la cerradura",
    smart_lock_status_no_time: "Hora de observación no disponible",
    smart_lock_settings: "Ajustes de las cerraduras Verisure",
    smart_lock_settings_read: "Consultar ajustes de la cerradura",
    smart_lock_settings_hide: "Ocultar ajustes de la cerradura",
    smart_lock_settings_unavailable: "No se pudieron consultar los ajustes de la cerradura.",
    smart_lock_settings_latch: "Tiempo del asistente de puerta",
    smart_lock_settings_autolock: "Cierre automático",
    smart_lock_settings_delay: "Tiempo de cierre automático",
    smart_lock_settings_on: "Activado",
    smart_lock_settings_off: "Desactivado",
    smart_lock_assistant_choose: "Ajustar asistente de apertura",
    smart_lock_assistant_save: "Confirmar y guardar asistente de apertura",
    smart_lock_assistant_discard: "Descartar el cambio propuesto",
    smart_lock_assistant_saved: "Verisure confirmó el ajuste guardado del asistente de apertura.",
    smart_lock_autolock_saved: "Verisure confirmó el ajuste guardado del cierre automático.",
    smart_lock_autolock_choose: "Ajustar cierre automático",
    smart_lock_autolock_delay: "Ajustar demora del cierre automático",
    smart_lock_autolock_save: "Confirmar y guardar cierre automático",
    smart_lock_assistant_same: "Verisure confirmó que el ajuste ya tenía ese valor.",
    smart_lock_assistant_unconfirmed: "No se pudo confirmar el guardado. Consulta los ajustes antes de intentarlo de nuevo.",
    smart_lock_assistant_accepted_verification: "Verisure aceptó el cambio. Verifica el acceso en la app oficial y vuelve a consultar los ajustes.",
    sensor_suspensions: "Suspensiones de sensores Verisure",
    sensor_suspensions_all: "Toda la instalación",
    sensor_suspensions_target: "Detector que quieres consultar",
    sensor_suspensions_read: "Consultar suspensiones",
    sensor_suspensions_hide: "Ocultar suspensiones",
    sensor_suspensions_unavailable: "No se pudieron consultar las suspensiones de sensores.",
    sensor_suspensions_active: "Verisure informa de que el detector está activo.",
    sensor_suspensions_suspended: "Verisure informa de que el detector está suspendido.",
    sensor_suspensions_unknown: "El estado del detector es desconocido.",
    sensor_suspensions_empty: "Verisure devolvió una lista de suspensiones vacía.",
    sensor_suspensions_incomplete: "La lista de suspensiones de Verisure está incompleta.",
    sensor_suspensions_unmatched: "Detector sin correspondencia en Home Assistant",
    sensor_suspensions_reported_time: "Fecha y hora comunicadas",
    smart_lock_state_unknown: "Desconocido",
    smart_lock_state_unlocked: "Desbloqueada",
    smart_lock_state_locked: "Bloqueada con llave",
    smart_lock_state_blocked: "Cerradura atascada",
    smart_lock_state_busy: "Cerradura ocupada",
    smart_lock_state_connection_error: "Error de conexión",
    smart_lock_state_battery_error: "Error de batería",
    smart_lock_state_timeout: "Tiempo de espera agotado",
    system_information: "Información del sistema Verisure",
    system_information_read: "Consultar información del sistema",
    system_information_hide: "Ocultar información del sistema",
    system_information_panel_type: "Tipo de panel",
    system_information_panel_version: "Versión del panel",
    system_information_installation_date: "Fecha de instalación",
    system_information_unknown: "No informado",
    system_information_unavailable: "No se pudo consultar la información del sistema.",
    system_information_verification: "Verifica el acceso en la app oficial de Verisure.",
    system_information_paused: "Verisure está limitando temporalmente las consultas.",
    maintenance_history: "Historial de mantenimiento de Verisure",
    maintenance_history_read: "Consultar historial de mantenimiento",
    maintenance_history_hide: "Ocultar historial de mantenimiento",
    maintenance_history_empty: "Verisure no ha comunicado visitas anteriores.",
    maintenance_history_omitted: "Visitas sin datos legibles",
    maintenance_history_unavailable: "No se pudo consultar el historial de mantenimiento.",
    maintenance_history_verification: "Verifica el acceso en la app oficial de Verisure.",
    maintenance_history_paused: "Verisure está limitando temporalmente las consultas.",
    maintenance_history_visit: "Visita",
    maintenance_history_date: "Fecha",
    maintenance_history_description: "Trabajo realizado según Verisure",
    maintenance_history_technician: "Técnico",
    svk_sound: "Volumen de los teclados Verisure",
    svk_sound_read: "Consultar niveles de sonido",
    svk_sound_hide: "Ocultar niveles de sonido",
    svk_sound_keypad: "Teclado Verisure",
    svk_sound_entry_exit: "Sonidos de entrada y salida",
    svk_sound_general: "Sonidos generales",
    svk_sound_voice: "Mensajes y avisos de voz",
    svk_sound_low: "Bajo",
    svk_sound_medium: "Medio",
    svk_sound_high: "Alto",
    svk_sound_very_high: "Muy alto",
    svk_sound_received: "Recibido en Home Assistant",
    svk_sound_save: "Guardar niveles de sonido",
    svk_sound_saved: "Verisure ha confirmado los niveles guardados.",
    svk_sound_unavailable: "Los niveles no están disponibles. Vuelve a consultar el teclado antes de editar.",
    svk_sound_verification: "Verifica el acceso en la app oficial de Verisure.",
    svk_sound_verify_result: "Verifica el acceso en la app de Verisure y consulta el teclado antes de volver a intentarlo.",
    svk_sound_unconfirmed: "Verisure no ha podido confirmar el cambio. Consulta el teclado antes de volver a intentarlo.",
    svk_sound_paused: "Verisure está limitando temporalmente las consultas. Consulta el teclado cuando se reanuden.",
    doorbell_routing: "Destinos del timbre Verisure",
    wifi_signal: "Señal Wi-Fi del panel Verisure",
    wifi_signal_read: "Medir señal Wi-Fi",
    wifi_signal_hide: "Ocultar señal Wi-Fi",
    wifi_signal_level: "Nivel de señal",
    wifi_signal_disconnected: "El panel informó que está desconectado del Wi-Fi.",
    wifi_signal_unknown: "Verisure no informó del nivel de señal.",
    wifi_signal_unavailable: "No se pudo medir la señal Wi-Fi del panel.",
    wifi_signal_paused: "Verisure está limitando temporalmente las consultas.",
    wifi_signal_verification: "Verifica el acceso en la app oficial de Verisure.",
    wifi_signal_verify_result: "Verisure aceptó la medición. Consulta el resultado en la app oficial.",
    doorbell_description: "Verisure informa de los destinos del timbre para toda la instalación.",
    doorbell_read: "Consultar destinos del timbre",
    doorbell_hide: "Ocultar destinos del timbre",
    doorbell_empty: "No se identificó un teclado de destino.",
    doorbell_unresolved: "Destinos sin identificar",
    doorbell_unavailable: "No se pudieron consultar los destinos del timbre.",
    doorbell_verification: "Verifica el acceso en la app oficial de Verisure.",
    doorbell_paused: "Verisure está limitando temporalmente las consultas.",
    quick_locking: "Cerrar puerta sin autenticación",
    quick_locking_read: "Consultar ajustes de lectores",
    quick_locking_hide: "Ocultar ajustes de lectores",
    quick_locking_reader: "Lector",
    quick_locking_enabled: "Activado en todos los lectores informados",
    quick_locking_disabled: "Desactivado en todos los lectores informados",
    quick_locking_mixed: "Los lectores informan de ajustes distintos",
    quick_locking_unknown: "Ajuste de la instalación sin confirmar",
    quick_locking_unreported: "No informado",
    quick_locking_empty: "Verisure no informa de lectores",
    quick_locking_omitted: "Registros de lectores sin identificar",
    quick_locking_unavailable: "No se pudieron consultar los ajustes de los lectores.",
    quick_locking_verification: "Verifica el acceso en la app oficial de Verisure.",
    quick_locking_paused: "Verisure está limitando temporalmente las consultas.",
    quick_locking_allow: "Permitir el cierre sin autenticación",
    quick_locking_require: "Pedir autenticación para cerrar",
    quick_locking_review: "Cambio para todos los lectores",
    quick_locking_save: "Guardar para todos los lectores",
    quick_locking_discard: "Descartar el cambio propuesto",
    quick_locking_saved: "Verisure confirmó el ajuste en todos los lectores.",
    quick_locking_unchanged: "Todos los lectores ya informan del ajuste solicitado.",
    quick_locking_unconfirmed: "Verisure no pudo confirmar el cambio. Consulta los lectores antes de reintentar.",
    quick_locking_verify_result: "Verifica la solicitud aceptada en la app oficial y vuelve a consultar el ajuste de los lectores.",
    conectame_status: "Estado del servicio Conéctame",
    conectame_status_read: "Consultar estado de Conéctame",
    conectame_status_hide: "Ocultar estado de Conéctame",
    conectame_status_enabled: "Activo para esta instalación",
    conectame_status_pending: "Pendiente para esta instalación",
    conectame_status_disabled: "Desactivado para esta instalación",
    conectame_status_unknown: "Verisure no ha informado del estado del servicio.",
    conectame_status_received: "Recibido en Home Assistant",
    conectame_status_manage: "Gestiona los teléfonos y la ubicación en la app oficial de Verisure.",
    conectame_status_unavailable: "No se pudo consultar el estado de Conéctame.",
    conectame_status_verification: "Verifica el acceso en la app oficial de Verisure.",
    conectame_status_paused: "Verisure está limitando temporalmente las consultas.",
    panel_power: "Alimentación del panel Verisure",
    panel_power_mains: "Red eléctrica disponible",
    panel_power_restored: "Alimentación restablecida",
    panel_power_battery: "Funcionando con batería",
    panel_power_no_mains: "Sin alimentación de red",
    panel_power_unknown: "Verisure no ha informado de la alimentación del panel.",
    panel_power_stale: "La última lectura de alimentación ha caducado.",
    panel_power_received: "Recibido en Home Assistant",
    panel_exceptions: "Avisos del panel Verisure",
    panel_exceptions_read: "Ver avisos del último sondeo",
    panel_exceptions_hide: "Ocultar avisos",
    panel_exceptions_unknown: "Verisure no ha informado de avisos del panel.",
    panel_exceptions_stale: "La última lectura de avisos del panel ha caducado.",
    panel_exceptions_unavailable: "Los avisos del panel no están disponibles.",
    panel_exceptions_clear: "Verisure ha informado de que no hay avisos del panel.",
    panel_exceptions_incomplete: "La lista de avisos de Verisure está incompleta.",
    panel_exceptions_open_zone: "Zona abierta",
    panel_exceptions_tamper: "Manipulación",
    panel_exceptions_low_battery: "Batería baja",
    panel_exceptions_ac_fault: "Fallo de alimentación de red",
    panel_exceptions_supervision: "Fallo de supervisión",
    panel_exceptions_battery_fault: "Fallo de batería",
    panel_exceptions_unknown_kind: "Aviso sin clasificar",
    camera_family_samsung: "Samsung",
    camera_family_photo_detector: "Fotodetectores",
    camera_family_vc4: "VC4",
    camera_family_verisure: "Verisure",
    camera_family_arlo_linked: "Arlo vinculadas",
    camera_family_arlo_installation: "Arlo de la instalación",
    camera_cap_streaming: "Vídeo en directo",
    camera_cap_gallery: "Galería",
    camera_cap_settings: "Ajustes",
    camera_cap_snapshot: "Foto",
    camera_cap_streaming_blocked: "Lista de bloqueo de vídeo",
    camera_cap_yes: "Sí",
    camera_cap_no: "No",
    installation_alias: "Alias de la instalación en Verisure",
    installation_alias_read: "Consultar alias de la instalación",
    installation_alias_hide: "Ocultar alias de la instalación",
    installation_alias_current: "Alias actual en Verisure",
    installation_alias_absent: "Verisure no ha informado de un alias",
    installation_alias_input: "Nuevo alias en Verisure",
    installation_alias_save: "Confirmar cambio de alias de la instalación",
    installation_alias_saved: "Verisure ha confirmado el nuevo alias de la instalación.",
    installation_alias_same: "La instalación ya tenía este alias.",
    installation_alias_unavailable: "No se pudo confirmar el alias. Consúltalo de nuevo antes de cambiarlo.",
    installation_alias_verification: "Verifica el acceso en la app oficial de Verisure.",
    installation_alias_verify_result: "Verisure ha aceptado el cambio. Verifica el alias actual en la app oficial antes de volver a intentarlo.",
    installation_alias_unconfirmed: "Verisure no ha confirmado el cambio. Consulta el alias antes de volver a intentarlo.",
    installation_alias_paused: "Verisure está limitando temporalmente las consultas. Consulta el alias antes de volver a intentar un cambio.",
    contact_details: "Datos de contacto de la instalación",
    contact_details_read: "Consultar verificación e idioma",
    contact_details_hide: "Ocultar datos de contacto",
    contact_email_status: "Verificación del correo electrónico",
    contact_phone_status: "Verificación del teléfono",
    contact_status_UNKNOWN: "Requiere verificación",
    contact_status_SOFT_VALIDATED: "Requiere verificación",
    contact_status_IN_PROGRESS: "Verificación en curso",
    contact_status_FAILED: "Verificación fallida",
    contact_status_unreported: "Sin estado confirmado",
    contact_status_official: "Completa la verificación en la app oficial de Verisure.",
    contact_language: "Idioma de contacto",
    contact_language_for_verisure: "Idioma que usa Verisure para comunicarse sobre esta instalación",
    contact_language_choose: "Nuevo idioma de contacto",
    contact_language_save: "Confirmar cambio de idioma de contacto",
    contact_language_saved: "Verisure ha confirmado el nuevo idioma de contacto.",
    contact_language_same: "El idioma de contacto ya estaba configurado con este valor.",
    contact_language_unavailable: "No se pudieron confirmar los datos de contacto. Consúltalos de nuevo antes de cambiar el idioma.",
    contact_language_verification: "Verifica el acceso en la app oficial de Verisure.",
    contact_language_verify_result: "Verisure ha aceptado el cambio. Verifica el idioma actual en la app oficial antes de volver a intentarlo.",
    contact_language_unconfirmed: "Verisure no ha confirmado el cambio. Consulta el idioma de contacto antes de volver a intentarlo.",
    contact_language_paused: "Verisure está limitando temporalmente las consultas. Consulta el idioma antes de volver a intentar un cambio.",
    action_plans: "Planes de actuación",
    action_plans_read: "Consultar resumen de planes",
    action_plans_hide: "Ocultar resumen",
    action_plans_general: "Plan general",
    action_plans_vacation: "Plan de vacaciones",
    action_plans_present: "Informado por Verisure",
    action_plans_absent: "Sin constancia en Verisure",
    action_plans_enabled: "Ajuste de vacaciones registrado",
    action_plans_on: "Habilitado",
    action_plans_off: "Deshabilitado",
    action_plans_unavailable: "No se pudo consultar el resumen de los planes de actuación.",
    action_plans_intervention: "Verifica el acceso a los planes de actuación en la app oficial de Verisure.",
    action_plans_paused: "Verisure está limitando temporalmente las consultas.",
    long_term_schedule: "Programación de larga duración",
    long_term_schedule_read: "Consultar programación",
    long_term_schedule_hide: "Ocultar programación",
    long_term_schedule_empty: "Verisure no tiene programada una conexión de larga duración.",
    long_term_schedule_unavailable: "No se pudo consultar la programación de larga duración.",
    long_term_schedule_intervention: "Verifica el acceso a esta programación en la app oficial de Verisure.",
    long_term_schedule_paused: "Verisure está limitando temporalmente las consultas.",
    long_term_schedule_start: "Inicio",
    long_term_schedule_end: "Fin",
    long_term_schedule_interior: "Modo interior programado",
    long_term_schedule_exterior: "Modo perimetral programado",
    long_term_schedule_clock: "Las horas se muestran tal como las comunica Verisure. La zona horaria está por verificar.",
    long_term_mode_UNKNOWN: "Sin modo indicado",
    long_term_mode_DISARM: "Desconectar",
    long_term_mode_ARM_DAY: "Conectar parcial de día",
    long_term_mode_ARM_NIGHT: "Conectar parcial de noche",
    long_term_mode_ARM_TOTAL: "Conectar total",
    long_term_mode_DISARM_PERIMETER: "Desconectar perímetro",
    long_term_mode_ARM_PERIMETER: "Conectar perímetro",
    incidents: "Historial de incidencias de Verisure",
    invoices: "Facturas de Verisure",
    contract_document: "Contrato de instalación de Verisure",
    contract_read: "Descargar contrato en PDF",
    contract_cancel: "Cerrar contrato",
    contract_phone: "Teléfono para la verificación",
    contract_send: "Enviar SMS",
    contract_code: "Código de verificación del SMS",
    contract_verify: "Verificar y descargar",
    contract_sms_sent: "Verisure ha enviado el SMS. Introduce el código para descargar el contrato.",
    contract_input_invalid: "Selecciona un teléfono disponible o introduce el código de verificación actual.",
    contract_intervention: "Verifica el acceso al contrato en la app oficial de Verisure.",
    contract_paused: "Verisure está limitando temporalmente las consultas.",
    contract_unavailable: "No se pudo consultar el contrato de instalación de Verisure.",
    contract_empty: "Verisure no devolvió un contrato descargable.",
    contract_downloaded: "El contrato PDF se ha enviado a las descargas del navegador.",
    invoices_read: "Consultar facturas",
    invoices_hide: "Ocultar facturas",
    invoices_empty: "Verisure no devolvió facturas.",
    invoices_omitted: "Facturas sin una referencia de documento completa",
    invoice_download: "Descargar PDF",
    invoice_date_unknown: "Fecha desconocida",
    invoices_verification: "Verifica el acceso a las facturas en la app oficial de Verisure.",
    invoices_paused: "Verisure está limitando temporalmente las consultas.",
    invoices_unavailable: "No se pudieron consultar las facturas.",
    invoice_download_unavailable: "No se pudo descargar la factura. Vuelve a consultar las facturas antes de reintentar.",
    incidents_read: "Consultar incidencias",
    incidents_hide: "Ocultar incidencias",
    incidents_empty: "Verisure no devolvió incidencias.",
    incidents_partial: "Se omitieron incidencias con referencias incompletas",
    incidents_open: "Abierta",
    incidents_closed: "Cerrada",
    incidents_unknown: "Estado desconocido",
    incidents_date_unknown: "Fecha desconocida",
    incidents_intervention: "Verifica el acceso al historial en la app oficial de Verisure.",
    incidents_paused: "Verisure ha pausado las peticiones. Espera antes de consultar otra vez.",
    incidents_unavailable: "No se pudo consultar el historial de incidencias.",
    incident_detail_read: "Consultar detalle",
    incident_detail: "Detalle de la incidencia",
    incident_detail_hide: "Ocultar detalle",
    incident_detail_status: "Estado según el detalle",
    incident_detail_unavailable: "No se pudo consultar el detalle. Actualiza el historial antes de volver a intentarlo.",
    incident_occupancy_report_download: "Descargar informe de ocupación",
    incident_occupancy_report_unavailable: "No se pudo descargar el informe de ocupación.",
    incident_occupancy_report_downloaded: "El informe se ha enviado a las descargas del navegador.",
    incident_photos_show: "Ver fotos históricas",
    incident_photos_with_detections: "Ver fotos con detecciones",
    incident_photos_hide: "Ocultar fotos",
    incident_photos_empty: "Verisure no devolvió fotos para este suceso.",
    incident_photos_unavailable: "No se pudieron consultar las fotos históricas.",
    incident_detections_empty: "Verisure no informa de detecciones en estas fotos.",
    incident_detections_unavailable: "Las detecciones de estas fotos no están disponibles.",
    incident_photo: "Foto de Verisure",
    contact_open: "Abierto", contact_closed: "Cerrado", contact_unknown: "Desconocido", contact_reported_at: "Fecha informada",
    installation: "Instalación",
    choose: "Elige una instalación",
    refresh: "Actualizar vista",
    devices: "Dispositivos",
    empty: "No hay dispositivos físicos disponibles.",
    alias: "Nombre en Verisure",
    save: "Guardar nombre",
    read: "Leer participación",
    day: "Modo día",
    night: "Modo noche",
    chime: "Timbre del contacto",
    on: "Activar",
    off: "Desactivar",
    yes: "Activado",
    no: "Desactivado",
    unknown: "Sin consultar",
    pending: "Esperando la confirmación de Verisure",
    confirmed: "Guardado y verificado",
    read_confirmed: "Ajustes leídos y verificados",
    intervention_required:
      "Se requiere verificación. Continúa desde Reconfigurar.",
    unconfirmed:
      "No se pudo confirmar el resultado. Consulta el ajuste actual antes de reintentar.",
    catalog_unavailable:
      "La vista de la instalación no está disponible. Actualiza para reintentar.",
    control_unavailable: "Este control no está disponible.",
    management_disabled:
      "Gestión de la instalación está desactivada. Actívala en las opciones de la integración.",
    stale:
      "La información de la instalación está caducada. Espera la próxima actualización.",
    capabilities_unavailable: "Los permisos actuales no están disponibles.",
    inventory_unavailable:
      "No se pudo identificar el inventario de forma segura.",
    restricted: "Este dispositivo no permite cambios compatibles.",
    settings: "Integración y ajustes protegidos",
    note: "El nombre cambia en Verisure. Se conservan los nombres y las áreas locales de Home Assistant.",
    history: "Última confirmación",
    source: "Origen",
    observed: "Observación",
    state: "Estado",
    device_program: "Programa del dispositivo",
    panel_confirmation: "Confirmación del panel",
    inventory: "Inventario",
    unknown_state: "Desconocido",
    stale_state: "Caducado",
    unconfirmed_state: "Sin confirmar",
    pending_state: "Pendiente",
    confirmed_state: "Confirmado",
    title: "Gestión de la instalación",
    credential_recovery: "Actualizar contraseña en Home Assistant",
    credential_recovery_ready: "Abre la reparación de reautenticación para introducir la contraseña que configuraste en Verisure.",
    credential_recovery_repairs: "Abrir Reparaciones",
    credential_recovery_unavailable: "No se pudo abrir la recuperación de acceso.",
    comfort: "Confort y clima",
    read_comfort: "Consultar Confort y clima",
    delays: "Tiempos de entrada y salida",
    read_delays: "Consultar tiempos del panel",
    delay_empty: "No hay recursos de tiempos observados. Consulta los tiempos del panel para comprobarlos.",
    delay_refresh_required: "Consulta los tiempos actuales antes de editar. La observación anterior o las opciones permitidas han cambiado.",
    delay_save: "Guardar tiempo",
    delay_note: "Los tiempos están en segundos. Cada cambio usa los valores confirmados y una lectura nueva para verificar el resultado.",
    entry_time_total: "Tiempo de entrada total",
    exit_time_total: "Tiempo de salida total",
    entry_time_partial: "Tiempo de entrada parcial",
    exit_time_partial: "Tiempo de salida parcial",
    entry_time: "Tiempo de entrada",
    exit_time: "Tiempo de salida",
    panel_configuration: "Configuración del panel",
    alarm_partitions: "Configuración de particiones",
    comfort_confirmed: "Consulta de Confort recibida",
    comfort_unavailable: "No se pudo consultar Confort. Reintenta expresamente cuando las peticiones estén disponibles.",
    comfort_verification: "Verifica el acceso en la app oficial de Verisure.",
    comfort_paused: "Verisure está limitando temporalmente las consultas.",
    comfort_thresholds: "Umbrales de alerta de Confort",
    comfort_thresholds_read: "Consultar umbrales de alerta",
    comfort_thresholds_save: "Guardar umbrales de alerta",
    comfort_thresholds_hide: "Cerrar umbrales de alerta",
    comfort_thresholds_unavailable: "No se pudieron consultar los umbrales de alerta.",
    comfort_thresholds_reconcile: "Consulta los umbrales actuales antes de volver a guardar.",
    comfort_thresholds_verify_result: "Verifica el acceso en la app oficial y después consulta los umbrales actuales.",
    comfort_thresholds_saved: "Verisure confirmó los cuatro umbrales de alerta.",
    comfort_thresholds_minimum_rule: "Introduce números enteros y un mínimo inferior al máximo en cada par.",
    comfort_temperature_min: "Temperatura mínima (°C)",
    comfort_temperature_max: "Temperatura máxima (°C)",
    comfort_humidity_min: "Humedad mínima (%)",
    comfort_humidity_max: "Humedad máxima (%)",
    indoor: "Sensores Confort",
    outdoor: "Clima exterior de Verisure",
    indoor_empty: "Verisure no ha devuelto sensores Confort en esta consulta.",
    indoor_unknown: "Verisure no ha informado del inventario de Confort.",
    weather_unknown: "No se ha recibido una previsión exterior.",
    temperature: "Temperatura",
    humidity: "Humedad",
    reading_unknown: "Sin datos",
    comfort_sensor: "Sensor Confort",
    query_received: "Consulta recibida",
    sample_time_unknown: "Hora de medición del sensor no informada.",
    comfort_history: "Última consulta correcta",
    forecast_days: "Previsión por día",
    forecast_day: "Día",
    minimum: "Mínima",
    maximum: "Máxima",
    menu: "Abrir barra lateral",
    error: "Acción no disponible",
    keys: "Renombrar una llave o mando",
    keyring: "Llavero",
    keyring_read: "Consultar llaves y mandos",
    keyring_empty: "Verisure no ha devuelto llaves ni mandos.",
    keyring_unavailable: "El inventario privado de llaves no está disponible.",
    keyring_name: "Nombre en Verisure",
    key_tracking: "Seguimiento y avisos de la llave",
    key_tracking_controlled: "Seguimiento",
    key_tracking_email: "Avisos por correo",
    key_tracking_push: "Avisos push",
    key_tracking_confirm: "Confirmar este cambio en Verisure",
    key_tracking_save: "Guardar ajustes de la llave",
    key_tracking_verify_save: "Verificar y guardar ajustes",
    key_tracking_saved: "Verisure ha confirmado los ajustes de la llave.",
    key_tracking_unavailable: "La edición de estos ajustes no está disponible para esta llave. Vuelve a consultar el Llavero.",
    key_tracking_expired: "La revisión ha caducado. Vuelve a consultar el Llavero.",
    key_tracking_paused: "Verisure ha pausado las peticiones.",
    key_tracking_unconfirmed: "Consulta los ajustes actuales de la llave antes de repetir el cambio.",
    key_tracking_partial: "Verisure aceptó el cambio inicial. Consulta los ajustes actuales de la llave antes de continuar.",
    key_tracking_input_invalid: "Comprueba los ajustes, la confirmación, el teléfono o el código.",
    key_tracking_sms_unconfirmed: "Verisure no ha confirmado el envío del SMS.",
    key_tracking_sms_sent: "Verisure ha confirmado el envío del SMS. Introduce el código para terminar el cambio.",
    key_tracking_followup: "Verisure aceptó el cambio inicial y requiere verificar el guardado adicional.",
    key_tracking_followup_sms_sent: "Verisure ha confirmado el envío del SMS para el guardado adicional. Introduce el nuevo código.",
    key_activation: "Activación en Verisure",
    key_activation_enable: "Activar llave",
    key_activation_disable: "Desactivar llave",
    key_activation_confirm: "Confirmar este cambio en Verisure",
    key_activation_enabled: "Verisure ha confirmado que la llave está activa.",
    key_activation_disabled: "Verisure ha confirmado que la llave está inactiva.",
    key_activation_unavailable: "La activación de esta llave no está disponible. Vuelve a consultar el Llavero.",
    key_activation_expired: "La revisión ha caducado. Vuelve a consultar el Llavero.",
    key_activation_paused: "Verisure ha pausado las peticiones.",
    key_activation_unconfirmed: "Consulta la activación actual antes de repetir el cambio.",
    key_activation_input_invalid: "Comprueba la confirmación, el teléfono o el código.",
    key_activation_sms_unconfirmed: "Verisure no ha confirmado el envío del SMS.",
    key_activation_sms_sent: "Verisure ha confirmado el envío del SMS. Introduce el código para terminar el cambio de activación.",
    key_activation_verify_save: "Verificar y guardar activación",
    key_activation_tracking_heading: "Verificar el seguimiento de la llave",
    key_activation_tracking_pending: "Verisure ha informado del cambio de activación. Verifica el paso de seguimiento.",
    key_activation_tracking_sms_sent: "Verisure ha confirmado el envío del SMS para el seguimiento.",
    key_activation_tracking_verify_save: "Verificar seguimiento",
    key_activation_tracking_unconfirmed: "Verisure ha informado del cambio de activación. El seguimiento sigue sin confirmar. Consulta la llave antes de repetir el cambio.",
    key_assignment: "Asignar llave en Verisure",
    key_assignment_user: "Usuario de destino",
    key_assignment_previous: "Usuario actual",
    key_assignment_unassigned: "Sin asignar",
    key_assignment_review: "Revisar asignación",
    key_assignment_confirm: "Confirmar esta asignación en Verisure",
    key_assignment_save: "Guardar asignación",
    key_assignment_verify_save: "Verificar y guardar asignación",
    key_activity: "Actividad de la llave en Verisure",
    key_activity_unavailable: "La actividad de esta llave no está disponible. Vuelve a consultar el Llavero.",
    key_activity_verification_required: "Abre esta llave en Verisure para completar la verificación.",
    key_activity_empty: "Esta página no contiene eventos atribuidos a la llave.",
    key_activity_unattributed: "Algunos eventos de esta página no se han podido atribuir a esta llave.",
    key_activity_next: "Página siguiente",
    key_activity_first: "Primera página",
    key_assignment_saved: "Verisure ha confirmado la asignación.",
    key_assignment_unavailable: "La asignación no está disponible para esta llave. Vuelve a consultar el Llavero.",
    key_assignment_no_users: "No hay usuarios identificables con un hueco compatible libre.",
    key_assignment_expired: "La revisión ha caducado. Vuelve a consultar el Llavero.",
    key_assignment_paused: "Verisure ha pausado las peticiones.",
    key_assignment_unconfirmed: "Consulta la asignación actual antes de repetir el cambio.",
    key_assignment_input_invalid: "Comprueba el usuario, la confirmación, el teléfono o el código.",
    key_assignment_sms_unconfirmed: "Verisure no ha confirmado el envío del SMS.",
    key_assignment_sms_sent: "Verisure ha confirmado el envío del SMS. Introduce el código para terminar la asignación.",
    keyring_active: "Activa en Verisure",
    keyring_inactive: "Inactiva en Verisure",
    keyring_unknown: "Activación desconocida",
    keyring_card: "Abrir ficha de Home Assistant",
    keyring_unnamed: "Llave o mando sin nombre",
    key: "Llave o mando",
    key_alias: "Nuevo alias",
    key_confirm: "Guardar este alias en Verisure",
    key_continue: "Continuar con este cambio",
    phone: "Teléfono de verificación",
    choose_private: "Elige una opción",
    send_sms: "Enviar SMS",
    code: "Código SMS de seis dígitos",
    verify: "Verificar y guardar alias",
    cancel: "Cerrar formulario privado",
    protected_note: "Elige la llave y confirma su nuevo alias. Este formulario privado caduca a los cinco minutos. Cerrarlo no deshace un cambio ya enviado.",
    protected_sms_sent: "Verisure ha confirmado el envío del SMS. Introduce el código para terminar este cambio de alias.",
    protected_confirmed: "Verisure ha confirmado el alias con una lectura nueva.",
    protected_input_invalid: "Revisa la opción elegida, la confirmación y el formato de los campos.",
    protected_unconfirmed: "No se pudo confirmar la operación. Consulta el alias actual antes de empezar otra vez. No se ha reintentado automáticamente.",
    protected_unavailable: "La gestión de llaves no está disponible en esta instalación.",
    protected_expired: "Este formulario privado ha caducado. Consulta el alias actual antes de iniciar otro cambio.",
    protected_paused: "Verisure ha pausado las peticiones. Espera antes de consultar el alias o empezar otra vez.",
    wifi: "Wi-Fi de la alarma",
    wifi_read: "Consultar red Wi-Fi",
    wifi_change: "Cambiar red Wi-Fi",
    wifi_ssid: "Nombre de red (SSID)",
    wifi_passphrase: "Contraseña WPA2",
    wifi_confirm: "Aplicar este cambio de red a mi alarma",
    wifi_save: "Guardar red Wi-Fi",
    wifi_close: "Cerrar formulario privado de Wi-Fi",
    wifi_note: "Usa una red WPA2 compatible. La alarma puede perder conexión mientras aplica el cambio. Este formulario privado caduca a los cinco minutos. Cerrarlo no deshace un cambio ya enviado.",
    wifi_read_note: "Esta consulta privada caduca a los cinco minutos. El nombre de red informado no acredita la calidad de la conexión.",
    wifi_read_received: "Consulta privada de Wi-Fi recibida",
    wifi_confirmed: "Verisure ha confirmado la red con una lectura nueva.",
    wifi_input_invalid: "Revisa el nombre de red, la contraseña WPA2 y la confirmación expresa.",
    wifi_unavailable: "La gestión de Wi-Fi no está disponible en esta instalación.",
    wifi_unconfirmed: "No se pudo confirmar el resultado de Wi-Fi. Consulta la red actual antes de empezar otra vez. No se ha reintentado automáticamente.",
    wifi_expired: "Este formulario privado de Wi-Fi ya no está vigente. Abre otro para revisar y confirmar el cambio.",
    wifi_paused: "Verisure ha pausado las peticiones. Espera antes de consultar la red o empezar otra vez.",
    routine_refresh_required: "Consulta las rutinas actuales antes de revisar un cambio.",
    routine_invalid_schedule: "Elige una hora y al menos un día. Si indicas una fecha final, elige una posterior a la de inicio.",
    routine_invalid_creation: "Indica un nombre y un horario válidos. Marca también el día de la semana en que empieza el aviso.",
    routine_invalid_program_creation: "Indica un nombre, un modo disponible y un horario válido. Marca el día de la semana en que empieza el programa.",
    routine_unconfirmed: "No se pudo confirmar el resultado de rutinas. Consulta de nuevo antes de otro cambio. No se ha reintentado automáticamente.",
    routine_read_received: "Rutinas recibidas de Verisure.",
    routine_saved: "Verisure ha verificado el cambio con una lectura nueva.",
    routine_intervention_required: "Verisure requiere verificación personal. Completa esta operación en la app oficial.",
    history_read_required: "Elige filtros válidos o consulta una página actual antes de continuar.",
    history_unconfirmed: "La lectura privada no se ha podido confirmar. Inicia otra consulta para reconciliar la fuente actual.",
    history_read_received: "Página privada recibida de Verisure.",
    history_intervention_required: "Continúa la verificación de esta lectura en la app oficial de Verisure.",
  },
};

class MyVerisurePanel extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    panel: { attribute: false },
    route: { attribute: false },
    _revision: { state: true },
  };
  static styles = css`
    :host {
      display: block;
      color: var(--primary-text-color, #202124);
      background: var(--primary-background-color, #f5f5f5);
      min-height: 100%;
      font-family: var(
        --paper-font-body1_-_font-family,
        Roboto,
        Arial,
        sans-serif
      );
    }
    * {
      box-sizing: border-box;
    }
    header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 20px;
      background: var(
        --app-header-background-color,
        var(--primary-color, #03a9f4)
      );
      color: var(--app-header-text-color, #fff);
    }
    h1 {
      font-size: 20px;
      margin: 0;
    }
    header button {
      background: transparent;
      color: inherit;
      border: 0;
      font-size: 24px;
      min-width: 44px;
      min-height: 44px;
    }
    main {
      max-width: 1280px;
      margin: auto;
      padding: 24px;
    }
    h2 {
      font-size: 24px;
    }
    p {
      line-height: 1.55;
    }
    .toolbar {
      display: flex;
      align-items: end;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 24px;
    }
    .toolbar label {
      flex: 1;
      min-width: 180px;
      max-width: 480px;
    }
    label {
      display: block;
      font-weight: 500;
    }
    input,
    select {
      display: block;
      width: 100%;
      min-height: 44px;
      margin-top: 8px;
      padding: 10px;
      border: 1px solid var(--divider-color, #aaa);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: inherit;
      font: inherit;
    }
    input[type="checkbox"] {
      display: inline-block;
      width: 22px;
      min-height: 22px;
      margin: 0 8px 0 0;
      vertical-align: middle;
    }
    .private {
      margin: 24px 0;
    }
    .private label {
      width: 100%;
      max-width: 480px;
    }
    .routine-edit { display: block; width: 100%; max-width: 480px; }
    .routine-edit label { width: 100%; margin: 12px 0; }
    .routine-weekdays { display: flex; flex-wrap: wrap; gap: 8px 16px; }
    .routine-weekdays label { width: auto; margin: 0; }
    .routine-name, .routine-details dd { overflow-wrap: anywhere; }
    .private-words { display: grid; grid-template-columns: minmax(90px, 1fr) minmax(0, 2fr); gap: 8px 16px; }
    .private-words dd { margin: 0; overflow-wrap: anywhere; }
    .private-codewords select, .private-codewords input { max-width: 100%; }
    .routine-details, .private-visits dl, .private-batteries dl { display: grid; grid-template-columns: minmax(100px, 1fr) minmax(0, 2fr); gap: 8px 16px; }
    .routine-details dd, .private-visits dd, .private-batteries dd { margin: 0; overflow-wrap: anywhere; }
    .history-filters { display: block; width: 100%; }
    .history-filters fieldset { margin: 0; padding: 12px; min-width: 0; border: 1px solid var(--divider-color, #aaa); border-radius: 8px; }
    .history-dates { display: flex; flex-wrap: wrap; gap: 12px; }
    .history-dates label { display: block; flex: 1 1 150px; min-width: 0; }
    .history-groups { display: grid; gap: 8px; margin-bottom: 16px; }
    .history-groups label { display: flex; align-items: center; min-height: 36px; }
    .history-groups input { flex: 0 0 22px; }
    .history-record, .history dl, .history li { overflow-wrap: anywhere; }
    .history-body { white-space: pre-wrap; overflow-wrap: anywhere; }
    .history dt { font-weight: 600; }
    .history dd { margin: 0 0 8px; }
    .readings {
      display: flex;
      flex-wrap: wrap;
      gap: 16px 32px;
    }
    dt {
      color: var(--secondary-text-color, #666);
    }
    dd {
      margin: 4px 0 0;
      font-size: 20px;
    }
    table {
      border-collapse: collapse;
      width: 100%;
      margin-top: 20px;
    }
    caption {
      text-align: start;
      font-weight: 500;
      margin-bottom: 8px;
    }
    td, th {
      padding: 8px 4px;
      text-align: start;
      border-bottom: 1px solid var(--divider-color, #ddd);
    }
    input:focus-visible,
    select:focus-visible,
    button:focus-visible,
    a:focus-visible {
      outline: 3px solid var(--primary-color, #03a9f4);
      outline-offset: 3px;
    }
    .incident-gallery {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 12rem), 1fr));
      gap: 12px;
    }
    .incident-gallery img {
      display: block;
      width: 100%;
      max-height: 320px;
      object-fit: contain;
    }
    .activity-still {
      display: inline-block;
      position: relative;
      vertical-align: top;
      max-width: 100%;
    }
    .activity-still img {
      display: block;
      width: auto;
      height: auto;
      max-width: 100%;
      max-height: 320px;
    }
    .activity-detection-box {
      position: absolute;
      box-sizing: border-box;
      border: 2px solid #ffbc45;
      box-shadow: 0 0 0 1px #171717;
      pointer-events: none;
    }
    .activity-detection-box span {
      display: block;
      width: max-content;
      padding: 1px 3px;
      color: #fff;
      background: #171717;
      font-size: 0.75rem;
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr));
      gap: 20px;
    }
    my-verisure-card-v1 {
      min-width: 0;
    }
    form {
      display: flex;
      flex-direction: column;
      align-items: start;
      gap: 12px;
      margin-bottom: 16px;
    }
    .setting {
      padding: 16px 0;
      border-top: 1px solid var(--divider-color, #ddd);
    }
    .setting h3 {
      margin: 0 0 8px;
      font-size: 16px;
    }
    .actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 8px;
    }
    .user-permissions {
      table-layout: fixed;
      width: 100%;
      overflow-wrap: anywhere;
    }
    .status {
      border-inline-start: 4px solid var(--primary-color, #03a9f4);
      padding: 12px;
      margin: 16px 0;
    }
    .error {
      border-color: var(--error-color, #db4437);
    }
    small {
      display: block;
      line-height: 1.6;
      color: var(--secondary-text-color, #666);
      overflow-wrap: anywhere;
    }
    a {
      color: var(--primary-color, #0288d1);
      line-height: 1.8;
    }
    .meta {
      margin: 0 0 12px;
      color: var(--secondary-text-color, #666);
    }
    @media (max-width: 600px) {
      main {
        padding: 16px;
      }
      .toolbar {
        align-items: stretch;
      }
      .toolbar label {
        max-width: none;
      }
      .toolbar my-verisure-button-v1 {
        align-self: start;
      }
    }
  `;
  constructor() {
    super();
    this._revision = 0;
    this._controller = null;
    this._comfortThresholds = null;
    this._protected = null;
    this._wifi = null;
    this._words = null;
    this._pins = null;
    this._terminals = null;
    this._visits = null;
    this._batteries = null;
    this._inboxRead = null;
    this._inboxRouteObserved = null;
    this._privateOpen = false;
    this._routineEpoch = 0;
    this._observationTimer = null;
    this._expiryTimer = null;
    this._timer = null;
    this._visibility = () => {
      if (!document.hidden) { this._protected?.tick(); this._wifi?.tick(); this._words?.tick(); this._pins?.tick(); this._terminals?.tick(); this._visits?.tick(); this._batteries?.tick(); this._inboxRead?.tick(); this._refresh(); }
    };
    this._routeChanged = () => {
      this._keyActivity?.clear();
      this._clearInstallationReads();
      this._inboxRouteObserved = null;
      this._deviceRouteObserved = null;
      this._revision++;
      this._controller?.setRoute(window.location.search, this._privateActive());
    };
  }
  connectedCallback() {
    super.connectedCallback();
    document.addEventListener("visibilitychange", this._visibility);
    window.addEventListener("location-changed", this._routeChanged);
    window.addEventListener("popstate", this._routeChanged);
    this._connect();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    this._credentialRecovery = null;
    this._clearPrivateInputs();
    this.renderRoot?.querySelectorAll(".routine-edit, .history-filters").forEach(form => form.reset());
    this._routineEpoch++;
    clearTimeout(this._observationTimer); this._observationTimer = null;
    document.removeEventListener("visibilitychange", this._visibility);
    window.removeEventListener("location-changed", this._routeChanged);
    window.removeEventListener("popstate", this._routeChanged);
    clearInterval(this._timer);
    this._timer = null;
    clearInterval(this._expiryTimer);
    this._expiryTimer = null;
    this._protected?.dispose();
    this._activation?.dispose();
    this._assignment?.dispose();
    this._tracking?.dispose();
    this._wifi?.dispose();
    this._words?.dispose();
    this._pins?.dispose();
    this._terminals?.dispose();
    this._visits?.dispose();
    this._batteries?.dispose();
    this._inboxRead?.dispose();
    this._keyring?.clear();
    this._keyActivity?.clear();
    this._clearInstallationReads();
    this._protected = null;
    this._activation = null;
    this._assignment = null;
    this._tracking = null;
    this._wifi = null;
    this._words = null;
    this._pins = null;
    this._terminals = null;
    this._visits = null;
    this._batteries = null;
    this._inboxRead = null;
    this._keyring = null;
    this._keyActivity = null;
    this._legacyUsers = null;
    this._partitionedUsers = null;
    this._longTermSchedule = null;
    this._actionPlans = null;
    this._contactLanguage = null;
    this._installationAlias = null;
    this._cameraInventory = null;
    this._smartLockStatus = null;
    this._smartLockSettings = null;
    this._sensorSuspensions = null;
    this._activityPhoto = null;
    this._activityExport = null;
    this._suspensionSelection = null;
    this._systemInformation = null;
    this._maintenanceHistory = null;
    this._svkSound = null;
    this._doorbell = null;
    this._readerQuickLocking = null;
    this._conectameStatus = null;
    this._incidents = null;
    this._invoices = null;
    this._contract = null;
    this._wifiSignal = null;
    this._panelExceptions = null;
    this._privateOpen = false;
    this._controller?.dispose();
    this._controller = null;
    this._comfortThresholds = null;
    this.requestUpdate();
  }
  updated(changes) {
    if (changes.has("hass")) {
      const previous = changes.get("hass")?.user;
      const user = this.hass?.user;
      if (previous?.id !== user?.id || previous?.is_admin !== user?.is_admin) {
        this._clearInstallationReads();
        this._credentialRecovery = null;
      }
      this._connect();
    }
    if (changes.has("route")) this._routeChanged();
    this._scheduleObservationExpiry();
    const search = window.location.search, route = entryRoute(search);
    if (new URLSearchParams(search).get("inbox") === "1" && !route.invalid
      && this._controller?.state.selected?.entry_id === route.entryId && this._inboxRouteObserved !== route.entryId) {
      const inbox = this.renderRoot.querySelector("#inbox-history");
      if (inbox) { this._inboxRouteObserved = route.entryId; inbox.scrollIntoView({ block: "start" }); }
    }
    const anchor = window.location.hash;
    const deviceRoute = route.entryId + anchor;
    const deviceSettingsRoute = /^#(?:svk-sound|smart-lock-settings)(?:-[a-f0-9]{64})?$/.test(anchor) || anchor === "#reader-quick-locking";
    const suspensionRoute = /^#sensor-suspensions(?:-[a-f0-9]{64})?$/.test(anchor);
    if ((deviceSettingsRoute || suspensionRoute || ["#remote-inspection", "#secondary-accounts", "#installation-users", "#long-term-schedule", "#action-plans", "#contact-language", "#installation-alias", "#connected-camera-inventory", "#smart-lock-status", "#system-information", "#comfort", "#maintenance-history", "#doorbell-routing", "#wifi-signal", "#panel-power", "#panel-exceptions", "#inbox-history", "#incident-history", "#installation-invoices", "#installation-contract", "#conectame-reminders", "#conectame-status", "#routine-smart"].includes(anchor)) && route.entryId
      && this._controller?.state.selected?.entry_id === route.entryId && this._deviceRouteObserved !== deviceRoute) {
      const section = this.renderRoot.querySelector(suspensionRoute ? "#sensor-suspensions" : anchor);
      if (section) { this._deviceRouteObserved = deviceRoute; section.scrollIntoView({ block: "start" }); }
    }
  }
  _connect() {
    if (!this.isConnected || !this.hass || this._controller) return;
    this._routineEpoch++;
    this._controller = new PanelController(
      (msg) => this.hass.callWS(msg),
      () => {
        this._revision++;
        this._pins?.reconcile(this._controller?.state.selected);
        this._terminals?.reconcile(this._controller?.state.selected);
        this._visits?.reconcile(this._controller?.state.selected);
        this._batteries?.reconcile(this._controller?.state.selected);
        const selected = this._controller?.state.selected;
        this._inboxRead?.reconcile(selected);
        for (const [action, flow] of [["key_activation", this._activation], ["key_assignment", this._assignment], ["key_tracking", this._tracking]]) {
          if (flow?.state.entryId && (selected?.entry_id !== flow.state.entryId || !this._keyEditAllowed(selected, action)))
            flow.cancel(action + "_unavailable");
        }
        this._keyring?.reconcile(this._controller?.state.selected);
        this._keyActivity?.reconcile(selected);
        this._reconcileInstallationReads(selected);
        this._controller?.flushRoute(this._privateActive());
      },
      undefined, undefined, (...args) => this.hass.fetchWithAuth(...args),
    );
    const privateChanged = () => {
        const wasOpen = this._privateOpen;
        this._privateOpen = this._privateActive();
      if (this._privateOpen) this._clearInstallationReads();
        this._revision++;
        if (wasOpen && !this._privateOpen) {
          this._clearPrivateInputs();
          if (this._protected?.state.notice === "protected_confirmed") this._keyring?.clear();
          if (this.isConnected) { this._controller?.flushRoute(); this._refresh(); }
        }
    };
    this._protected = new KeyAliasFlow(
      (...args) => this.hass.callApi(...args), privateChanged, undefined,
      (entry, device) => this.hass.callWS({ type: "my_verisure/keyring/rename", config_entry_id: entry, device_id: device }),
    );
    this._activation = new KeyActivationFlow((...args) => this.hass.callApi(...args), () => {
      if (!this._activation.state.entryId && (this._activation.state.notice || this._activation.state.error)) this._keyring?.clear();
      privateChanged();
    }, (entry, device) => this.hass.callWS({ type: "my_verisure/keyring/activation", config_entry_id: entry, device_id: device }));
    this._assignment = new KeyAssignmentFlow((...args) => this.hass.callApi(...args), () => {
      if (!this._assignment.state.entryId && (this._assignment.state.notice || this._assignment.state.error)) this._keyring?.clear();
      privateChanged();
    }, (entry, device) => this.hass.callWS({ type: "my_verisure/keyring/assignment", config_entry_id: entry, device_id: device }));
    this._tracking = new KeyTrackingFlow((...args) => this.hass.callApi(...args), () => {
      if (!this._tracking.state.entryId && (this._tracking.state.notice || this._tracking.state.error)) this._keyring?.clear();
      privateChanged();
    }, (entry, device) => this.hass.callWS({ type: "my_verisure/keyring/tracking", config_entry_id: entry, device_id: device }));
    this._keyring = new Keyring((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._keyActivity = new KeyActivity((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._wifi = new WifiFlow((...args) => this.hass.callApi(...args), privateChanged);
    this._words = new CodewordsFlow((...args) => this.hass.callApi(...args), privateChanged);
    this._pins = new UserPinFlow((...args) => this.hass.callApi(...args), privateChanged);
    this._terminals = new TerminalsFlow((...args) => this.hass.callApi(...args), privateChanged);
    this._visits = new VisitsFlow((...args) => this.hass.callApi(...args), privateChanged);
    this._batteries = new BatteriesFlow((...args) => this.hass.callApi(...args), privateChanged);
    this._inboxRead = new InboxReadFlow((...args) => this.hass.callApi(...args), privateChanged,
      (entry, selection) => this.hass.callWS({ type: "my_verisure/inbox/read_state", config_entry_id: entry, selection }));
    this._legacyUsers = new LegacyUsers((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._partitionedUsers = new PartitionedUsersRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._longTermSchedule = new LongTermSchedule((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._actionPlans = new ActionPlans((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._contactLanguage = new ContactLanguage((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._installationAlias = new InstallationAlias((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._cameraInventory = new ConnectedCameraInventory((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._smartLockStatus = new SmartLockStatusRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._smartLockSettings = new SmartLockSettingsRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._sensorSuspensions = new SensorSuspensionsRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._activityPhoto = new ActivityPhotoRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++,
      undefined, () => this._controller.wall());
    this._systemInformation = new SystemInformationRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._activityExport = new ActivityExport((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._maintenanceHistory = new MaintenanceHistoryRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._comfortThresholds = new ComfortThresholdRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._svkSound = new SvkSoundRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._doorbell = new DoorbellRoutingRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._readerQuickLocking = new ReaderQuickLockingRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._conectameStatus = new ConectameStatusRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._incidents = new IncidentHistory((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._invoices = new InvoicesRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._contract = new ContractDocument((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._wifiSignal = new WifiSignalRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++);
    this._panelExceptions = new PanelExceptionsRead((...args) => this.hass.fetchWithAuth(...args), () => this._revision++,
      undefined, () => this._controller.wall());
    if (entryRoute(window.location.search).requested) this._routeChanged();
    else this._controller.refresh();
    this._expiryTimer = setInterval(() => { this._protected.tick(); this._activation.tick(); this._assignment.tick(); this._tracking.tick(); this._wifi.tick(); this._words.tick(); this._pins.tick(); this._terminals.tick(); this._visits.tick(); this._batteries.tick(); this._inboxRead.tick(); this._keyring.reconcile(this._controller.state.selected); this._keyActivity.reconcile(this._controller.state.selected); this._reconcileInstallationReads(this._controller.state.selected); }, 1000);
    this._timer = setInterval(() => {
      if (!document.hidden) this._refresh();
    }, 15000);
  }
  _refresh() {
    if (
      this.isConnected &&
      this._controller &&
      !this._privateActive() &&
      !this._controller.state.busy &&
      !this._controller.state.loading
    )
      this._controller.refresh();
  }
  _t(key) {
    return (
      messages[this.hass?.language?.startsWith("es") ? "es" : "en"][key] ?? key
    );
  }
  _privateActive() { return !!this._protected?.state.entryId || !!this._activation?.state.entryId || !!this._assignment?.state.entryId || !!this._tracking?.state.entryId || !!this._wifi?.state.entryId || !!this._words?.state.entryId || !!this._pins?.state.entryId || !!this._terminals?.state.entryId || !!this._visits?.state.entryId || !!this._batteries?.state.entryId || !!this._inboxRead?.state.entryId; }
  _clearInstallationReads() {
    this._controller?.clearComfort();
    this._comfortThresholds?.clear();
    this._legacyUsers?.clear();
    this._partitionedUsers?.clear();
    this._longTermSchedule?.clear();
    this._actionPlans?.clear();
    this._contactLanguage?.clear();
    this._installationAlias?.clear();
    this._cameraInventory?.clear();
    this._smartLockStatus?.clear();
    this._smartLockSettings?.clear();
    this._sensorSuspensions?.clear();
    this._activityPhoto?.clear();
    this._activityExport?.clear();
    this._suspensionSelection = null;
    this._systemInformation?.clear();
    this._maintenanceHistory?.clear();
    this._svkSound?.clear();
    this._doorbell?.clear();
    this._readerQuickLocking?.clear();
    this._conectameStatus?.clear();
    this._incidents?.clear();
    this._invoices?.clear();
    this._contract?.clear();
    this._wifiSignal?.clear();
    this._panelExceptions?.clear();
  }
  _reconcileInstallationReads(selected) {
    if (this._controller.comfortObservation().current) this._comfortThresholds?.reconcile(selected);
    else this._comfortThresholds?.clear();
    this._legacyUsers?.reconcile(selected);
    this._partitionedUsers?.reconcile(selected);
    this._longTermSchedule?.reconcile(selected);
    this._actionPlans?.reconcile(selected);
    this._contactLanguage?.reconcile(selected);
    this._installationAlias?.reconcile(selected);
    this._cameraInventory?.reconcile(selected);
    this._smartLockStatus?.reconcile(selected);
    this._smartLockSettings?.reconcile(selected);
    this._sensorSuspensions?.reconcile(selected);
    this._activityPhoto?.reconcile(selected);
    this._activityExport?.reconcile(activityExportSelection(selected, this._controller.history()));
    this._systemInformation?.reconcile(selected);
    this._maintenanceHistory?.reconcile(selected);
    this._svkSound?.reconcile(selected);
    this._doorbell?.reconcile(selected);
    this._readerQuickLocking?.reconcile(selected);
    this._conectameStatus?.reconcile(selected);
    this._incidents?.reconcile(selected);
    this._invoices?.reconcile(selected);
    this._contract?.reconcile(selected);
    this._wifiSignal?.reconcile(selected);
    this._panelExceptions?.reconcile(selected);
  }
  _scheduleObservationExpiry() {
    clearTimeout(this._observationTimer); this._observationTimer = null;
    if (!this.isConnected || !this._controller) return;
    const model = this._controller.routines(), now = this._controller.wall();
    const current = [...model.sources.map(row => row.observation.current), model.preference.current, model.change.current,
      ...this._controller.history().sources.map(row => row.observation.current)].filter(Boolean);
    const contacts = contactModel(this._controller.state.selected, now);
    if (contacts.observedAt !== null) current.push({ observed_at: contacts.observedAt });
    const revision = remoteRevisionModel(this._controller.state.selected, now);
    if (revision.observedAt !== null) current.push({ observed_at: revision.observedAt });
    const expiries = current.map(row => row.observed_at + 300);
    const delays = this._controller.panelDelays();
    if (delays.kind === "partitioned" && delays.read.state === "confirmed") expiries.push(delays.read.observed_at + 300);
    const power = panelPowerModel(this._controller.state.selected, now);
    if (power?.state === "reported") expiries.push(power.expiresAt);
    const exceptions = this._panelExceptions?.reading();
    if (exceptions?.state === "reported") expiries.push(exceptions.expires_at);
    const photo = this._activityPhoto?.visible(this._controller.state.selected, this._controller.history());
    if (photo) expiries.push(photo.selection.expiresAt);
    const reads = [this._doorbell, this._readerQuickLocking, this._incidents, this._invoices, this._contract, this._wifiSignal, this._panelExceptions,
      this._smartLockSettings, this._sensorSuspensions, this._activityPhoto, this._comfortThresholds, this._partitionedUsers]
      .filter(read => read?.state);
    const comfort = this._controller.comfortObservation().current;
    const comfortWait = comfort ? comfort.expires - this._controller.now() : Infinity;
    const wait = Math.min(comfortWait, ...reads.map(read => read.state.expiry - read.now()), (Math.min(...expiries) - now) * 1000);
    if (Number.isFinite(wait)) this._observationTimer = setTimeout(() => {
      this._observationTimer = null;
      for (const read of reads) read.reconcile(this._controller?.state.selected);
      if (!this._controller?.comfortObservation().current) this._comfortThresholds?.clear();
      this._revision++;
    }, Math.max(1, wait + 1));
  }
  _routineView(busy) {
    if (!this._controller) return html``;
    const epoch = this._routineEpoch, selected = this._controller.state.selected, model = this._controller.routines();
    const scope = { entry: selected?.entry_id, instance: model.instance };
    return routinesView({ selected, model, language: this.hass?.language,
      formatTime: value => this._time(value), button: (...args) => this._button(...args), busy, scopeKey: epoch,
      onAction: (operation, input) => { if (this.isConnected && this._routineEpoch === epoch && !this._privateActive()) this._controller?.manageRoutine(operation, input, scope); } });
  }
  _historyView(busy) {
    if (!this._controller) return html``;
    const epoch = this._routineEpoch, selected = this._controller.state.selected, model = this._controller.history();
    const scope = { entry: selected?.entry_id, instance: model.instance };
    const photoAllowed = this.hass?.user?.is_admin === true && typeof this.hass.fetchWithAuth === "function";
    return historyView({ selected, model, language: this.hass?.language,
      formatTime: value => this._time(value), button: (...args) => this._button(...args), busy, scopeKey: epoch,
      activityExport: photoAllowed ? activityExportSelection(selected, model) : null,
      exportStatus: this._activityExport?.state, onExport: selection => this._downloadActivity(selection),
      photoTargets: photoAllowed ? activityPhotoTargets(selected, model, this._controller.wall()) : null,
      photo: photoAllowed ? this._activityPhoto?.visible(selected, model) : null,
      onPhoto: (target, includeDetections) => {
        if (this.isConnected && this._routineEpoch === epoch && !this._privateActive()
          && this.hass.user?.is_admin === true && this._controller.state.selected === selected
          && !this._controller.state.busy && !this._controller.state.loading) this._activityPhoto.readSelection(selected, target, includeDetections);
      },
      onPhotoHide: () => this._activityPhoto.clear(),
      inbox: this._inboxRead, onInboxEdit: (source, selection) => {
        const current = this._controller?.state.selected;
        if (!this.isConnected || this._privateActive() || this._routineEpoch !== epoch || !current
          || current.entry_id !== scope.entry || this._controller.state.busy || this._controller.state.loading) return;
        const target = inboxSelections(current, this._controller.history(), source).get(selection.reference);
        if (target?.instance === selection.instance && target.receipt === selection.receipt) this._inboxRead.start(current.entry_id, target);
      },
      onRead: (source, input) => { if (this.isConnected && this._routineEpoch === epoch && !this._privateActive()) this._controller?.readHistory(source, input, scope); } });
  }
  _downloadActivity(selection) {
    const location = window.location.href, user = this.hass.user?.id, epoch = this._routineEpoch;
    const current = () => {
      if (!this.isConnected || this._privateActive() || this._routineEpoch !== epoch || window.location.href !== location
        || this.hass.user?.id !== user || this.hass.user?.is_admin !== true) return false;
      const state = this._controller.state;
      const active = activityExportSelection(state.selected, this._controller.history());
      return !state.busy && !state.loading && active?.entry === selection.entry && active.scope === selection.scope
        && active.instance === selection.instance && active.receipt === selection.receipt;
    };
    return this._activityExport.download(selection, current, this._savePrivateFile);
  }
  _clearPrivateInputs() { this.renderRoot?.querySelectorAll(".private form").forEach(form => form.reset()); }
  _executeDevice(reference, action, values) {
    if (!this._privateActive()) this._controller.execute(reference, action, values);
  }
  _button(label, action, disabled = false) {
    return html`<my-verisure-button-v1
      .disabled=${disabled}
      .state=${buttonState({ label, variant: "outlined" })}
      @ha-press-request=${action}
    ></my-verisure-button-v1>`;
  }
  _observation(row, field) {
    const item = row.settings?.[field];
    const value = item?.value;
    const current =
      typeof value === "boolean"
        ? this._t(value ? "yes" : "no")
        : typeof value === "string"
          ? value
          : typeof value === "number" ? value + " s"
          : this._t("unknown");
    return html`<span>${current}</span>${item
        ? html`<small
              >${this._t("state")}:
              ${this._t(item.state + "_state")}${item.source
                ? html` · ${this._t("source")}: ${this._t(item.source)}`
                : ""}${this._time(item.observed_at)}</small
            >${item.last_confirmed && item.state !== "confirmed"
              ? html`<small
                  >${this._t("history")}:
                  ${typeof item.last_confirmed.value === "boolean"
                    ? this._t(item.last_confirmed.value ? "yes" : "no")
                    : (item.last_confirmed.value ??
                      this._t("unknown"))}${this._time(
                    item.last_confirmed.observed_at,
                  )}</small
                >`
              : ""}`
        : ""}`;
  }
  _time(epoch) {
    return typeof epoch === "number"
      ? html` · ${new Date(epoch * 1000).toLocaleString(this.hass?.language)}`
      : "";
  }
  _setting(row, field, label, action, key, busy) {
    return html`<section class="setting" aria-label=${label}>
      <h3>${label}</h3>
      ${this._observation(row, field)}
      ${row.actions.includes(action)
        ? html`<div class="actions">
            ${[true, false].map((value) =>
              this._button(
                this._t(value ? "on" : "off") + " · " + label,
                () => this._executeDevice(row.reference, action, { [key]: value }),
                busy,
              ),
            )}
          </div>`
        : ""}
    </section>`;
  }
  _device(row, busy) {
    return html`<my-verisure-card-v1
      .state=${cardState({ title: row.alias || row.family, headingLevel: 3 })}
    >
      <p class="meta">${row.family}</p>
      ${row.actions.includes("rename_device")
        ? html`<form
              @submit=${(event) => {
                event.preventDefault();
                const input = event.currentTarget.elements.namedItem("alias");
                this._executeDevice(row.reference, "rename_device", {
                  alias: input.value,
                });
              }}
            >
              <label
                >${this._t("alias")}<input
                  name="alias"
                  aria-label=${this._t("alias") +
                  " · " +
                  (row.alias || row.family)}
                  .defaultValue=${row.alias ?? ""}
                  maxlength="11"
                  pattern="[a-zA-Z0-9 ]{1,11}"
                  required
                  ?disabled=${busy}
              /></label>
              <my-verisure-button-v1
                type="submit"
                .disabled=${busy}
                .state=${buttonState({
                  label: this._t("save"),
                  variant: "primary",
                })}
              ></my-verisure-button-v1>
            </form>
            ${row.settings?.alias ? this._observation(row, "alias") : ""}`
        : ""}
      ${row.actions.includes("get_sensor_modes")
        ? html`<div class="actions">
            ${this._button(
              this._t("read"),
              () =>
                this._executeDevice(row.reference, "get_sensor_modes", {}),
              busy,
            )}
          </div>`
        : ""}
      ${row.actions.includes("get_sensor_modes") ||
      row.actions.includes("set_sensor_modes")
        ? html`${this._setting(
            row,
            "partial_day",
            this._t("day"),
            "set_sensor_modes",
            "partial_day",
            busy,
          )}${this._setting(
            row,
            "partial_night",
            this._t("night"),
            "set_sensor_modes",
            "partial_night",
            busy,
          )}`
        : ""}
      ${row.actions.includes("set_device_chime")
        ? this._setting(
            row,
            "chime",
            this._t("chime"),
            "set_device_chime",
            "enabled",
            busy,
          )
        : ""}
      ${!row.actions.length ? html`<p>${this._t("restricted")}</p>` : ""}
    </my-verisure-card-v1>`;
  }
  _startKeyRename(deviceId = null, expectedEntry = null) {
    const state = this._controller.state;
    if (!this._privateActive() && !state.busy && !state.loading && !this._keyring?.state?.busy
      && !state.selected?.reason && state.selected?.actions.includes("rename_key")
      && (expectedEntry === null || expectedEntry === state.selected.entry_id))
      this._protected.start(state.selected.entry_id, deviceId);
  }
  _keyEditAllowed(selected, action) {
    return selected?.reason === null && Array.isArray(selected.private_actions) && selected.private_actions.includes(action);
  }
  _startKeyEdit(action, deviceId, expectedEntry) {
    const state = this._controller.state;
    const flow = { key_activation: this._activation, key_assignment: this._assignment, key_tracking: this._tracking }[action];
    if (!this._privateActive() && !state.busy && !state.loading && !this._keyring?.state?.busy
      && this._keyEditAllowed(state.selected, action) && expectedEntry === state.selected.entry_id)
      flow.start(expectedEntry, deviceId);
  }
  _readKeyActivity(deviceId, expectedEntry, next = false) {
    const state = this._controller.state;
    if (!this._privateActive() && !state.busy && !state.loading && !this._keyring?.state?.busy
      && typeof this.hass?.fetchWithAuth === "function" && keyActivityAllowed(state.selected) && expectedEntry === state.selected.entry_id)
      this._keyActivity.read(state.selected, deviceId, next);
  }
  _keyringView(selected, busy) {
    if (!selected?.actions.includes("list_keys") || selected.reason !== null || !this._keyring
      || typeof this.hass?.fetchWithAuth !== "function") return "";
    const allowRename = selected.actions.includes("rename_key");
    const allowActivity = keyActivityAllowed(selected);
    const edits = [["key_activation", "can_change_activation"], ["key_assignment", "can_assign"], ["key_tracking", "can_change_tracking"]]
      .filter(([action]) => this._keyEditAllowed(selected, action));
    const state = this._keyring.state;
    const search = window.location.search;
    const route = entryRoute(search);
    const targeted = route.entryId === selected.entry_id ? keyDeviceRoute(new URLSearchParams(search)) : null;
    return html`<section aria-label=${this._t("keyring")}>
      <h2>${this._t("keyring")}</h2>
      <div class="actions">
        ${allowRename && targeted ? this._button(this._t("keyring_name"), () => this._startKeyRename(targeted, selected.entry_id), busy || state?.busy) : ""}
        ${targeted ? edits.filter(([, field]) => !state?.items || state.items.some(row => row.device_id === targeted && row[field]))
          .map(([action]) => this._button(this._t(action), () => this._startKeyEdit(action, targeted, selected.entry_id), busy || state?.busy)) : ""}
        ${allowActivity && targeted && (!state?.items || state.items.some(row => row.device_id === targeted && row.can_read_activity))
          ? this._button(this._t("key_activity"), () => this._readKeyActivity(targeted, selected.entry_id), busy || state?.busy || this._keyActivity?.state?.busy) : ""}
        ${this._button(this._t("keyring_read"), () => this._keyring.read(selected), busy || state?.busy)}
        ${state ? this._button(this._t("cancel"), () => this._keyring.clear()) : ""}
      </div>
      ${state?.busy ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t("keyring_unavailable")}</p>` : ""}
      ${state?.keyringId ? html`<a href=${`/config/devices/device/${state.keyringId}`}>${this._t("keyring")}</a>` : ""}
      ${state?.items?.length === 0 ? html`<p role="status">${this._t("keyring_empty")}</p>` : ""}
      ${state?.items?.map(row => html`<my-verisure-card-v1 .state=${cardState({ title: row.alias || this._t("keyring_unnamed"), headingLevel: 3 })}>
        <p>${this._t(row.active === true ? "keyring_active" : row.active === false ? "keyring_inactive" : "keyring_unknown")}</p>
        <dl>${["controlled", "email", "push"].map(field => html`<dt>${this._t("key_tracking_" + field)}</dt>
          <dd>${this._t(row.tracking[field] === null ? "unknown" : row.tracking[field] ? "yes" : "no")}</dd>`)}</dl>
        <div class="actions">
          ${row.device_id ? html`<a href=${`/config/devices/device/${row.device_id}`}>${this._t("keyring_card")}</a>` : ""}
          ${allowRename && row.can_rename ? this._button(this._t("keyring_name"), () => this._startKeyRename(row.device_id, selected.entry_id), busy) : ""}
          ${row.device_id === targeted ? "" : edits.filter(([, field]) => row[field])
            .map(([action]) => this._button(this._t(action), () => this._startKeyEdit(action, row.device_id, selected.entry_id), busy))}
          ${allowActivity && row.can_read_activity && row.device_id !== targeted
            ? this._button(this._t("key_activity"), () => this._readKeyActivity(row.device_id, selected.entry_id), busy || this._keyActivity?.state?.busy) : ""}
        </div>
      </my-verisure-card-v1>`)}
    </section>`;
  }
  _keyActivityView(busy) {
    const state = this._keyActivity?.state;
    if (!state) return "";
    const observation = state.result;
    const disabled = busy || state.busy;
    return html`<section class="private" aria-label=${this._t("key_activity")}>
      <h2>${this._t("key_activity")}</h2>
      ${state.busy ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state.error ? html`<p class="status error" role="alert">${this._t(state.error)}</p>` : ""}
      ${observation ? html`<my-verisure-card-v1 .state=${cardState({ title: observation.alias, headingLevel: 3 })}>
        ${observation.items.length ? html`<ul>${observation.items.map(row => {
          const description = activityEventDescription(row.kind, this.hass.language);
          const title = row.title || description || this._t("unknown");
          return html`<li><strong>${title}</strong>
            ${description && title !== description ? html` · ${description}` : ""}
            <small>(${row.kind})</small> · ${row.occurred_at ?? this._t("unknown")}
          </li>`;
        })}</ul>` : html`<p role="status">${this._t("key_activity_empty")}</p>`}
        ${observation.unattributed ? html`<p role="status">${this._t("key_activity_unattributed")}</p>` : ""}
        <div class="actions">
          ${observation.offset ? this._button(this._t("key_activity_first"), () => this._readKeyActivity(state.deviceId, state.entryId), disabled) : ""}
          ${observation.next ? this._button(this._t("key_activity_next"), () => this._readKeyActivity(state.deviceId, state.entryId, true), disabled) : ""}
        </div>
      </my-verisure-card-v1>` : ""}
      ${this._button(this._t("cancel"), () => this._keyActivity.clear())}
    </section>`;
  }
  _privateSelect(name, label, options, busy) {
    return html`<label>${label}<select name=${name} required ?disabled=${busy}>
      <option value="">${this._t("choose_private")}</option>
      ${options.map(([id, label]) => html`<option value=${id}>${label}</option>`)}
    </select></label>`;
  }
  _keyActivationForm() {
    const flow = this._activation;
    if (!flow) return "";
    const state = flow.state;
    const review = ["key_activation_enable", "key_activation_disable"].includes(state.step);
    const tracking = ["key_activation_tracking_phone", "key_activation_tracking_verify"].includes(state.step);
    const phone = ["key_activation_phone", "key_activation_tracking_phone"].includes(state.step);
    const expected = { entry: state.entryId, generation: flow.generation, step: state.step };
    return html`
      ${state.error ? html`<p class="status error" role="alert">${this._t(state.error)}</p>` : ""}
      ${state.notice ? html`<p class="status" role="status">${this._t(state.notice)}</p>` : ""}
      ${state.entryId ? html`<section class="private" aria-label=${this._t("key_activation")}>
        <h2>${this._t(tracking ? "key_activation_tracking_heading" : state.active === null ? "key_activation" : state.active ? "key_activation_enable" : "key_activation_disable")}</h2>
        ${state.active !== null ? html`<p>${state.alias || this._t("keyring_unnamed")}</p>` : ""}
        ${tracking ? html`<p>${this._t("key_activation_tracking_pending")}</p>` : ""}
        ${state.step ? html`<form autocomplete="off" @submit=${event => {
          event.preventDefault();
          const form = event.currentTarget;
          const values = Object.fromEntries(new FormData(form));
          if (review) values.key_activation_confirm = values.key_activation_confirm === "on";
          form.reset();
          flow.submit(values, expected);
        }}>
          ${review ? html`<label><input name="key_activation_confirm" type="checkbox" required ?disabled=${state.busy} />${this._t("key_activation_confirm")}</label>`
            : phone ? this._privateSelect("phone_id", this._t("phone"), state.options, state.busy)
              : html`<label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${state.busy} /></label>`}
          <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({ label: this._t(review ? state.step : phone ? "send_sms" : tracking ? "key_activation_tracking_verify_save" : "key_activation_verify_save"), variant: "primary" })}></my-verisure-button-v1>
        </form>` : html`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"), () => this._activation.cancel(), state.busy)}
      </section>` : ""}`;
  }
  _keyAssignmentForm() {
    const flow = this._assignment;
    if (!flow) return "";
    const state = flow.state;
    const select = state.step === "key_assignment_user", review = state.step === "key_assignment_review";
    const phone = state.step === "key_assignment_phone";
    const expected = { entry: state.entryId, generation: flow.generation, step: state.step };
    return html`
      ${state.error ? html`<p class="status error" role="alert">${this._t(state.error)}</p>` : ""}
      ${state.notice ? html`<p class="status" role="status">${this._t(state.notice)}</p>` : ""}
      ${state.entryId ? html`<section class="private" aria-label=${this._t("key_assignment")}>
        <h2>${this._t("key_assignment")}</h2>
        ${state.alias ? html`<p>${state.alias}</p>` : ""}
        ${select || review ? html`<dl>
          <dt>${this._t("key_assignment_previous")}</dt><dd>${state.previous ?? this._t("key_assignment_unassigned")}</dd>
          ${review ? html`<dt>${this._t("key_assignment_user")}</dt><dd>${state.destination}</dd>` : ""}
        </dl>` : ""}
        ${state.step ? html`<form autocomplete="off" @submit=${event => {
          event.preventDefault();
          const form = event.currentTarget;
          const values = Object.fromEntries(new FormData(form));
          if (review) values.assignment_confirm = values.assignment_confirm === "on";
          form.reset();
          flow.submit(values, expected);
        }}>
          ${select ? this._privateSelect("assignment_user", this._t("key_assignment_user"), state.options, state.busy)
            : review ? html`<label><input name="assignment_confirm" type="checkbox" required ?disabled=${state.busy} />${this._t("key_assignment_confirm")}</label>`
              : phone ? this._privateSelect("phone_id", this._t("phone"), state.options, state.busy)
                : html`<label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${state.busy} /></label>`}
          <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({ label: this._t(select ? "key_assignment_review" : review ? "key_assignment_save" : phone ? "send_sms" : "key_assignment_verify_save"), variant: "primary" })}></my-verisure-button-v1>
        </form>` : html`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"), () => flow.cancel(), state.busy)}
      </section>` : ""}`;
  }
  _keyTrackingForm() {
    const flow = this._tracking;
    if (!flow) return "";
    const state = flow.state;
    const review = state.step === "key_tracking_review";
    const phone = state.step === "key_tracking_phone" || state.step === "key_tracking_followup_phone";
    const expected = { entry: state.entryId, generation: flow.generation, step: state.step };
    return html`
      ${state.error ? html`<p class="status error" role="alert">${this._t(state.error)}</p>` : ""}
      ${state.notice ? html`<p class="status" role="status">${this._t(state.notice)}</p>` : ""}
      ${state.entryId ? html`<section class="private" aria-label=${this._t("key_tracking")}>
        <h2>${this._t("key_tracking")}</h2>
        ${state.alias ? html`<p>${state.alias}</p>` : ""}
        ${state.primaryAccepted && phone ? html`<p>${this._t("key_tracking_followup")}</p>` : ""}
        ${state.step ? html`<form autocomplete="off" @submit=${event => {
          event.preventDefault();
          const form = event.currentTarget;
          const values = Object.fromEntries(new FormData(form));
          if (review) for (const field of [...state.editable, "tracking_confirm"]) values[field] = values[field] === "on";
          form.reset();
          flow.submit(values, expected);
        }}>
          ${review ? html`
            ${state.editable.map(field => html`<label><input name=${field} type="checkbox" .checked=${state.settings[field]} ?disabled=${state.busy} />${this._t("key_tracking_" + field)}</label>`)}
            <label><input name="tracking_confirm" type="checkbox" required ?disabled=${state.busy} />${this._t("key_tracking_confirm")}</label>`
            : phone ? this._privateSelect("phone_id", this._t("phone"), state.options, state.busy)
              : html`<label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${state.busy} /></label>`}
          <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({ label: this._t(review ? "key_tracking_save" : phone ? "send_sms" : "key_tracking_verify_save"), variant: "primary" })}></my-verisure-button-v1>
        </form>` : html`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"), () => flow.cancel(), state.busy)}
      </section>` : ""}`;
  }
  _privateForm() {
    const state = this._protected?.state;
    if (!state) return "";
    return html`
      ${state.error ? html`<p class="status error" role="alert">${this._t(state.error)}</p>` : ""}
      ${state.notice ? html`<p class="status" role="status">${this._t(state.notice)}</p>` : ""}
      ${state.entryId ? html`<section class="private" aria-label=${this._t("keys")}>
        <h2>${this._t("keys")}</h2><p>${this._t("protected_note")}</p>
        ${state.step ? html`<form autocomplete="off" @submit=${(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const values = Object.fromEntries(new FormData(form));
          if (state.step === "key_rename") values.key_confirm = values.key_confirm === "on";
          form.reset();
          this._protected.submit(values);
        }}>
          ${state.step === "key_rename" ? html`
            ${state.deviceId ? html`<p>${state.options[0][1]}</p><input type="hidden" name="key_ref" .value=${state.options[0][0]} />` : this._privateSelect("key_ref", this._t("key"), state.options, state.busy)}
            <label>${this._t("key_alias")}<input name="key_alias" maxlength="25" required ?disabled=${state.busy} /></label>
            <label><input name="key_confirm" type="checkbox" required ?disabled=${state.busy} />${this._t("key_confirm")}</label>
          ` : state.step === "key_rename_phone" ? this._privateSelect("phone_id", this._t("phone"), state.options, state.busy) : html`
            <label>${this._t("code")}<input name="otp_code" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" minlength="6" maxlength="6" required ?disabled=${state.busy} /></label>
          `}
          <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({ label: this._t(state.step === "key_rename" ? "key_continue" : state.step === "key_rename_phone" ? "send_sms" : "verify"), variant: "primary" })}></my-verisure-button-v1>
        </form>` : html`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("cancel"), () => this._protected.cancel(), state.busy)}
      </section>` : ""}
    `;
  }
  _reading(label, value, unit) {
    return html`<div><dt>${label}</dt><dd>${typeof value === "number" ? value + unit : this._t("reading_unknown")}</dd></div>`;
  }
  _wifiControls(busy) {
    const selected = this._controller?.state.selected;
    const canRead = delayAllowed(selected, "get_wifi_configuration");
    const canChange = selected?.reason === null && Array.isArray(selected.private_actions) && selected.private_actions.includes("set_wifi_configuration");
    if (!canRead && !canChange) return "";
    return html`<section aria-label=${this._t("wifi")}><h2>${this._t("wifi")}</h2><div class="actions">
      ${canRead ? this._button(this._t("wifi_read"), () => this._startWifi("read"), busy) : ""}
      ${canChange ? this._button(this._t("wifi_change"), () => this._startWifi("change"), busy) : ""}
    </div></section>`;
  }
  _startWifi(mode) {
    const state = this._controller.state, selected = state.selected;
    if (this._privateActive() || state.busy || state.loading || selected?.reason !== null || selected.entry_id !== this._controller.selection) return;
    const actions = mode === "read" ? selected.actions : selected.private_actions;
    if (Array.isArray(actions) && actions.includes(mode === "read" ? "get_wifi_configuration" : "set_wifi_configuration")) this._wifi.start(selected.entry_id, mode);
  }
  _wifiForm() {
    const state = this._wifi?.state;
    if (!state) return "";
    return html`${state.error ? html`<p class="status error" role="alert">${this._t(state.error)}</p>` : ""}
      ${state.notice ? html`<p class="status" role="status">${this._t(state.notice)}</p>` : ""}
      ${state.entryId ? html`<section class="private" aria-label=${this._t("wifi")}>
        <h2>${this._t(state.mode === "read" ? "wifi_read" : "wifi_change")}</h2>
        <p>${this._t(state.mode === "read" ? "wifi_read_note" : "wifi_note")}</p>
        ${state.step === "wifi_status" ? html`<dl><dt>${this._t("wifi_ssid")}</dt><dd>${state.ssid}</dd></dl>`
          : state.step ? html`<form autocomplete="off" @submit=${event => {
            event.preventDefault();
            const form = event.currentTarget, values = Object.fromEntries(new FormData(form));
            values.wifi_confirm = values.wifi_confirm === "on";
            form.reset(); this._wifi.submit(values);
          }}>
            <label>${this._t("wifi_ssid")}<input name="wifi_ssid" maxlength="32" autocomplete="off" required ?disabled=${state.busy} /></label>
            <label>${this._t("wifi_passphrase")}<input name="wifi_passphrase" type="password" minlength="8" maxlength="64" autocomplete="new-password" required ?disabled=${state.busy} /></label>
            <label><input name="wifi_confirm" type="checkbox" required ?disabled=${state.busy} />${this._t("wifi_confirm")}</label>
            <my-verisure-button-v1 type="submit" .disabled=${state.busy} .state=${buttonState({label:this._t("wifi_save"), variant:"primary"})}></my-verisure-button-v1>
          </form>` : html`<p role="status">${this._t("pending")}</p>`}
        ${this._button(this._t("wifi_close"), () => this._wifi.cancel())}
      </section>` : ""}`;
  }
  _startCodewords(mode, expectedEntry) {
    const state = this._controller?.state, selected = state?.selected;
    if (!this.isConnected || this._privateActive() || state?.busy || state?.loading || selected?.reason !== null
      || selected.entry_id !== expectedEntry || this._controller.selection !== expectedEntry) return;
    if (Array.isArray(selected.private_actions) && selected.private_actions.includes("codewords")) this._words.start(expectedEntry, mode);
  }
  _codewordsView(busy) {
    if (!this._words) return "";
    const flow = this._words, generation = flow.generation, entry = flow.state.entryId;
    return codewordsView({ selected: this._controller?.state.selected, state: this._words.state,
      generation, busy, language: this.hass?.language, button: (...args) => this._button(...args),
      onStart: (mode, expectedEntry) => { if (this._words === flow && flow.generation === generation) this._startCodewords(mode, expectedEntry); },
      onSubmit: (values, expected) => { if (this.isConnected && this._words === flow) flow.submit(values, expected); },
      onCancel: () => { if (this._words === flow && flow.generation === generation && flow.state.entryId === entry) flow.cancel(); } });
  }
  _startUserPin(mode, expectedEntry) {
    const state = this._controller?.state, selected = state?.selected;
    if (!this.isConnected || this._privateActive() || state?.busy || state?.loading || selected?.reason !== null
      || selected.entry_id !== expectedEntry || this._controller.selection !== expectedEntry) return;
    if (Array.isArray(selected.private_actions) && selected.private_actions.includes("user_pin_" + mode)) this._pins.start(expectedEntry, mode);
  }
  _userPinView(busy) {
    if (!this._pins) return "";
    const flow = this._pins, generation = flow.generation, entry = flow.state.entryId;
    return userPinView({ selected: this._controller?.state.selected, state: flow.state,
      generation, busy, language: this.hass?.language, button: (...args) => this._button(...args),
      onStart: (mode, expectedEntry) => { if (this._pins === flow && flow.generation === generation) this._startUserPin(mode, expectedEntry); },
      onSubmit: (values, expected) => { if (this.isConnected && this._pins === flow) flow.submit(values, expected); },
      onCancel: () => { if (this._pins === flow && flow.generation === generation && flow.state.entryId === entry) flow.cancel(); } });
  }
  _startTerminals(mode, expectedEntry) {
    const state = this._controller?.state, selected = state?.selected;
    if (!this.isConnected || this._privateActive() || state?.busy || state?.loading || selected?.reason !== null
      || selected.entry_id !== expectedEntry || this._controller.selection !== expectedEntry) return;
    if (Array.isArray(selected.private_actions) && selected.private_actions.includes("terminals")) this._terminals.start(expectedEntry, mode);
  }
  _terminalsView(busy) {
    if (!this._terminals) return "";
    const flow = this._terminals, generation = flow.generation, entry = flow.state.entryId;
    return terminalsView({ selected: this._controller?.state.selected, state: flow.state,
      generation, busy, language: this.hass?.language, button: (...args) => this._button(...args),
      onStart: (mode, expectedEntry) => { if (this._terminals === flow && flow.generation === generation) this._startTerminals(mode, expectedEntry); },
      onSubmit: (values, expected) => { if (this.isConnected && this._terminals === flow) flow.submit(values, expected); },
      onCancel: () => { if (this._terminals === flow && flow.generation === generation && flow.state.entryId === entry) flow.cancel(); } });
  }
  _startVisits(mode, expectedEntry) {
    const state = this._controller?.state, selected = state?.selected;
    if (!this.isConnected || this._privateActive() || state?.busy || state?.loading || selected?.reason !== null
      || selected.entry_id !== expectedEntry || this._controller.selection !== expectedEntry) return;
    if (Array.isArray(selected.private_actions) && selected.private_actions.includes("visits")) this._visits.start(expectedEntry, mode);
  }
  _visitsView(busy) {
    if (!this._visits) return "";
    const flow = this._visits, generation = flow.generation, entry = flow.state.entryId;
    return visitsView({ selected: this._controller?.state.selected, state: flow.state,
      generation, busy, language: this.hass?.language, button: (...args) => this._button(...args),
      onStart: (mode, expectedEntry) => { if (this._visits === flow && flow.generation === generation) this._startVisits(mode, expectedEntry); },
      onSubmit: (values, expected) => { if (this.isConnected && this._visits === flow) flow.submit(values, expected); },
      onCancel: () => { if (this._visits === flow && flow.generation === generation && flow.state.entryId === entry) flow.cancel(); } });
  }
  _startBatteries(mode, expectedEntry) {
    const state = this._controller?.state, selected = state?.selected;
    if (!this.isConnected || this._privateActive() || state?.busy || state?.loading || selected?.reason !== null
      || selected.entry_id !== expectedEntry || this._controller.selection !== expectedEntry) return;
    if (Array.isArray(selected.private_actions) && selected.private_actions.includes("batteries")) this._batteries.start(expectedEntry, mode);
  }
  _batteriesView(busy) {
    if (!this._batteries) return "";
    const flow = this._batteries, generation = flow.generation, entry = flow.state.entryId;
    return batteriesView({ selected: this._controller?.state.selected, state: flow.state,
      generation, busy, language: this.hass?.language, button: (...args) => this._button(...args),
      onStart: (mode, expectedEntry) => { if (this._batteries === flow && flow.generation === generation) this._startBatteries(mode, expectedEntry); },
      onSubmit: (values, expected) => { if (this.isConnected && this._batteries === flow) flow.submit(values, expected); },
      onCancel: () => { if (this._batteries === flow && flow.generation === generation && flow.state.entryId === entry) flow.cancel(); } });
  }
  _comfortView(busy) {
    const controller = this._controller, scope = comfortScope(controller?.state.selected);
    if (scope === null) return "";
    const observation = controller.comfortObservation();
    const record = observation.current ?? observation.last_confirmed;
    const data = record?.data;
    return html`<section id="comfort" aria-label=${this._t("comfort")}>
      <h2>${this._t("comfort")}</h2>
      ${this._button(this._t("read_comfort"), () => {
        if (!this._privateActive() && this._controller === controller && comfortScope(controller.state.selected) === scope) {
          this._comfortThresholds?.clear();
          controller.readComfort();
        }
      }, busy)}
      ${data ? html`<div data-comfort-state=${observation.state}>
        ${observation.state !== "confirmed" ? html`<h3>${this._t("comfort_history")} · ${this._t(observation.state + "_state")}</h3>` : ""}
        <p><small>${this._t("query_received")}${this._time(record.observed_at)}</small></p>
        <div class="grid">
          <my-verisure-card-v1 .state=${cardState({ title: this._t("indoor"), headingLevel: 3 })}>
            ${data.devices === null ? html`<p>${this._t("indoor_unknown")}</p>` : !data.devices.length ? html`<p>${this._t("indoor_empty")}</p>` : html`
              <p><small>${this._t("sample_time_unknown")}</small></p>
              ${data.devices.map((device, index) => {
                const label = this._comfortDeviceLabel(device, index);
                return html`<section class="setting" aria-label=${label}>
                  <h4>${label}</h4>
                  <dl class="readings">${this._reading(this._t("temperature"), device.temperature, " °C")}${this._reading(this._t("humidity"), device.humidity, " %")}</dl>
                  ${observation.current && device.threshold ? this._button(this._t("comfort_thresholds_read") + " · " + label, () => {
                    if (this._comfortThresholdAvailable(controller, device.threshold))
                      this._comfortThresholds.readDevice(controller.state.selected, device.threshold);
                  }, busy || !!this._comfortThresholds.state?.pending) : ""}
                </section>`;
              })}
            `}
          </my-verisure-card-v1>
          <my-verisure-card-v1 .state=${cardState({ title: this._t("outdoor"), headingLevel: 3 })}>
            ${data.forecast === null ? html`<p>${this._t("weather_unknown")}</p>` : html`
              <dl class="readings">${this._reading(this._t("temperature"), data.forecast.temperature, " °C")}${this._reading(this._t("humidity"), data.forecast.humidity, " %")}</dl>
              ${data.forecast.days.length ? html`<table>
                <caption>${this._t("forecast_days")}</caption>
                <thead><tr><th scope="col">${this._t("forecast_day")}</th><th scope="col">${this._t("minimum")}</th><th scope="col">${this._t("maximum")}</th></tr></thead>
                <tbody>${data.forecast.days.map(day => html`<tr><th scope="row">${day.date}</th><td>${day.minimum === null ? this._t("reading_unknown") : day.minimum + " °C"}</td><td>${day.maximum === null ? this._t("reading_unknown") : day.maximum + " °C"}</td></tr>`)}</tbody>
              </table>` : ""}
            `}
          </my-verisure-card-v1>
        </div>
        ${observation.current ? this._comfortThresholdView(controller, busy) : ""}
      </div>` : ""}
    </section>`;
  }
  _comfortThresholdAvailable(controller, target) {
    return this.isConnected && this._controller === controller && !this._privateActive()
      && !!controller.comfortObservation().current?.data.devices?.some(device => device.threshold === target);
  }
  _comfortDeviceLabel(device, index) {
    return device.alias || this._t("comfort_sensor") + " " + (index + 1);
  }
  _comfortThresholdView(controller, busy) {
    const flow = this._comfortThresholds, state = flow.state;
    if (!state) return "";
    const rows = state.rows, draft = state.draft;
    const devices = controller.comfortObservation().current?.data.devices ?? [];
    const targetIndex = devices.findIndex(device => device.threshold === rows?.target);
    if (rows && targetIndex < 0) return "";
    return html`<my-verisure-card-v1 .state=${cardState({ title: this._t("comfort_thresholds"), headingLevel: 3 })}>
      ${rows ? html`<h4>${this._comfortDeviceLabel(devices[targetIndex], targetIndex)}</h4>` : ""}
      ${state.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows?.changed ? html`<p role="status">${this._t("comfort_thresholds_saved")}</p>` : ""}
      ${rows ? html`<div class="grid">${comfortThresholdFields.map(field => html`<label class="setting">
        ${this._t("comfort_" + field)}
        <input type="number" step="1" min="0" max=${field.startsWith("temperature") ? 40 : 100}
          .value=${String((draft ?? rows.settings)[field] ?? "")} ?disabled=${busy || !rows.review}
          @input=${event => {
            if (this._comfortThresholdAvailable(controller, rows.target))
              flow.edit(controller.state.selected, rows.review, field, event.target.valueAsNumber);
          }}>
      </label>`)}</div>` : ""}
      ${rows?.review ? html`
        <p><small>${this._t("comfort_thresholds_minimum_rule")}</small></p>
        ${this._button(this._t("comfort_thresholds_save"), () => {
          if (this._comfortThresholdAvailable(controller, rows.target)) flow.save(controller.state.selected, rows.review);
        }, busy || !flow.canSave())}` : ""}
      ${this._button(this._t("comfort_thresholds_hide"), () => flow.clear(), false)}
    </my-verisure-card-v1>`;
  }
  _contactView(busy) {
    const selected = this._controller?.state.selected;
    if (!contactsAllowed(selected)) return "";
    const model = contactModel(selected, this._controller.wall()), entry = selected.entry_id;
    return html`<section aria-label=${this._t("contact_states")}>
      <h2>${this._t("contact_states")}</h2>
      ${this._button(this._t("read_contact_states"), () => {
        if (!this._privateActive() && this._controller.state.selected?.entry_id === entry) this._controller.readContacts();
      }, busy)}
      ${model.observedAt === null
        ? html`<p role="status">${model.state === "unknown" ? this._t("unknown") : this._t(model.state + "_state")}</p>`
        : html`<p><small>${this._t("query_received")}${this._time(model.observedAt)}</small></p>`}
      <div class="grid">${model.rows.map(row => html`<my-verisure-card-v1 .state=${cardState({
        title: row.alias || this._t("contact_states"), headingLevel: 3,
      })}>
        <p>${this._t(row.open === true ? "contact_open" : row.open === false ? "contact_closed" : model.state === "unknown" ? "unknown" : "contact_unknown")}</p>
        ${row.reportedAt === null ? "" : html`<p><small>${this._t("contact_reported_at")} · ${row.reportedAt}</small></p>`}
      </my-verisure-card-v1>`)}</div>
    </section>`;
  }
  _remoteRevisionView(busy) {
    const selected = this._controller?.state.selected;
    if (!remoteRevisionAllowed(selected)) return "";
    const model = remoteRevisionModel(selected, this._controller.wall()), entry = selected.entry_id;
    const canDownload = remoteRevisionReport(selected, this._controller.wall()) !== null && typeof this.hass?.fetchWithAuth === "function";
    return html`<section id="remote-inspection" aria-label=${this._t("remote_revision")}>
      <h2>${this._t("remote_revision")}</h2>
      ${this._button(this._t("read_remote_revision"), () => {
        if (!this._privateActive() && this._controller.state.selected?.entry_id === entry) this._controller.readRemoteRevision();
      }, busy)}
      ${canDownload ? this._button(this._t("report_download"), () => this._downloadRevisionReport(entry), busy) : ""}
      ${model.observedAt === null
        ? html`<p role="status">${model.state === "unknown" ? this._t("unknown") : this._t(model.state + "_state")}</p>`
        : html`<my-verisure-card-v1 .state=${cardState({ title: this._t("remote_revision_date"), headingLevel: 3 })}>
          <p>${model.date === null ? this._t("remote_revision_missing") : html`<time datetime=${model.date}>${model.date}</time>`}</p>
          <p><small>${this._t("query_received")}${this._time(model.observedAt)}</small></p>
        </my-verisure-card-v1>`}
    </section>`;
  }
  _legacyUsersView(selected, busy) {
    const scope = legacyUsersScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function") return "";
    const current = this._legacyUsers?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const rows = state?.rows;
    return html`<section id="secondary-accounts" aria-label=${this._t("legacy_users")}>
      <h2>${this._t("legacy_users")}</h2>
      ${this._button(this._t("legacy_users_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._legacyUsers.read(selected);
      }, busy)}
      ${state ? this._button(this._t("legacy_users_hide"), () => this._legacyUsers.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows?.accounts.length ? html`<ul>${rows.accounts.map(account => html`<li>${account}</li>`)}</ul>` : ""}
      ${rows && rows.accounts.length === 0 && rows.omitted === 0 ? html`<p>${this._t("legacy_users_empty")}</p>` : ""}
      ${rows?.omitted ? html`<p role="status">${this._t("legacy_users_partial")} (${rows.omitted})</p>` : ""}
    </section>`;
  }
  _partitionedUsersView(selected, busy) {
    const scope = partitionedUsersScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const flow = this._partitionedUsers, current = flow?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const labels = partitionPermissionLabels(selected, this._controller.wall());
    const unknown = this._t("partitioned_users_unknown"), none = this._t("partitioned_users_permissions_empty");
    const unavailable = this._t("partitioned_users_permissions_unknown");
    const flag = value => value === null ? unknown : this._t(value ? "partitioned_users_yes" : "partitioned_users_no");
    const roles = { OWNER: "partitioned_users_owner", ADMIN: "partitioned_users_admin",
      RESTRICTED: "partitioned_users_restricted", MINIMUM: "partitioned_users_minimum" };
    return html`<section id="installation-users" aria-label=${this._t("partitioned_users")}>
      <h2>${this._t("partitioned_users")}</h2>
      ${this._button(this._t("partitioned_users_read"), () => {
        if (this._partitionedUsers === flow && !this._privateActive() && this._controller.state.selected === selected) flow.read(selected);
      }, busy)}
      ${state ? this._button(this._t("partitioned_users_hide"), () => flow.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${state?.rows?.length === 0 ? html`<p>${this._t("partitioned_users_empty")}</p>` : ""}
      ${state?.rows?.map((row, index) => html`<details class="setting">
        <summary><bdi>${row.alias ?? this._t("partitioned_users_unnamed") + " " + (index + 1)}</bdi></summary>
        <dl class="routine-details">
          <dt>${this._t("partitioned_users_role")}</dt><dd>${Object.hasOwn(roles, row.role) ? this._t(roles[row.role]) : row.role ?? unknown}</dd>
          <dt>${this._t("partitioned_users_app")}</dt><dd>${flag(row.app_access)}</dd>
          <dt>${this._t("partitioned_users_pin")}</dt><dd>${flag(row.has_pin)}</dd>
        </dl>
        <h3>${this._t("partitioned_users_permissions")}</h3>
        ${row.partitions === null ? html`<p>${unavailable}</p>` : row.partitions.length === 0 ? html`<p>${none}</p>`
          : row.partitions.map(partition => html`<h4><bdi>${labels.partition(partition.id)}</bdi></h4>
            ${partition.modes === null ? html`<p>${unavailable}</p>` : partition.modes.length === 0 ? html`<p>${none}</p>`
              : html`<table class="user-permissions" aria-label=${labels.partition(partition.id)}>
                <thead><tr><th scope="col">${this._t("partitioned_users_mode")}</th>
                  <th scope="col">${this._t("partitioned_users_enter")}</th><th scope="col">${this._t("partitioned_users_leave")}</th></tr></thead>
                <tbody>${partition.modes.map(mode => html`<tr>
                  <th scope="row"><bdi>${labels.mode(partition.id, mode.id)}</bdi></th>
                  <td>${flag(mode.enter)}</td><td>${flag(mode.leave)}</td>
                </tr>`)}</tbody>
              </table>`}`)}
      </details>`) ?? ""}
    </section>`;
  }
  _cameraInventoryView(selected, busy) {
    const scope = cameraInventoryScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._cameraInventory?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const rows = state?.rows?.families;
    const flag = value => this._t(value === null ? "unknown_state" : value ? "camera_cap_yes" : "camera_cap_no");
    return html`<section id="connected-camera-inventory" aria-label=${this._t("camera_inventory")}>
      <h2>${this._t("camera_inventory")}</h2>
      ${this._button(this._t("camera_inventory_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._cameraInventory.read(selected);
      }, busy)}
      ${state ? this._button(this._t("camera_inventory_hide"), () => this._cameraInventory.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows ? html`<div aria-live="polite">${rows.map(({ family, cameras, omitted }) => html`
        <section>
          <h3>${this._t("camera_family_" + family)}</h3>
          ${cameras === null ? html`<p>${this._t("camera_inventory_unknown")}</p>` : ""}
          ${cameras?.length === 0 && !omitted ? html`<p>${this._t("camera_inventory_empty")}</p>` : ""}
          ${omitted ? html`<p>${this._t("camera_inventory_omitted")} (${omitted})</p>` : ""}
          ${cameras?.map(camera => html`<details class="setting">
            <summary><bdi>${camera.alias ?? camera.model ?? this._t("camera_inventory_unnamed")}</bdi></summary>
            ${camera.brand || camera.model ? html`<p><bdi>${[camera.brand, camera.model].filter(value => value).join(" · ")}</bdi></p>` : ""}
            <dl class="routine-details" aria-label=${this._t("camera_inventory_reported")}>
              ${cameraCapabilities.map(capability => html`<dt>${this._t("camera_cap_" + capability)}</dt><dd>${flag(camera.capabilities[capability])}</dd>`)}
            </dl>
          </details>`) ?? ""}
        </section>`)}</div>` : ""}
    </section>`;
  }
  _smartLockStatusView(selected, busy) {
    const scope = smartLockStatusScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._smartLockStatus?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    return html`<section id="smart-lock-status" aria-label=${this._t("smart_lock_status")}>
      <h2>${this._t("smart_lock_status")}</h2>
      ${this._button(this._t("smart_lock_status_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._smartLockStatus.read(selected);
      }, busy)}
      ${state ? this._button(this._t("smart_lock_status_hide"), () => this._smartLockStatus.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${state?.rows ? html`<div aria-live="polite">${state.rows.locks.map(row => html`<div class="setting">
        <h3><bdi>${row.alias ?? this._t("smart_lock_status_unnamed")}</bdi></h3>
        <dl class="routine-details"><dt>${this._t("smart_lock_status_reported")}</dt>
          <dd>${this._t("smart_lock_state_" + row.state)}</dd>
          <dd>${row.reported_at
            ? html`<time datetime=${row.reported_at}>${new Date(row.reported_at).toLocaleString(this.hass.language)}</time>`
            : this._t("smart_lock_status_no_time")}</dd>
        </dl></div>`)}</div>` : ""}
    </section>`;
  }
  _smartLockSettingsView(selected, busy) {
    const devices = smartLockSettingsDevices(selected);
    if (!devices.length || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const current = this._smartLockSettings?.state;
    const scope = smartLockSettingsScope(selected);
    const state = current?.entry === selected.entry_id && current.scope === scope ? current : null;
    const unknown = this._t("system_information_unknown");
    const duration = value => value === null ? unknown : value < 60 ? `${value} s` : `${value / 60} min`;
    return html`<section id="smart-lock-settings" aria-label=${this._t("smart_lock_settings")}>
      <h2>${this._t("smart_lock_settings")}</h2>
      ${state ? this._button(this._t("smart_lock_settings_hide"), () => this._smartLockSettings.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      <div class="grid">${devices.map(device => {
        const row = state?.rows?.reference === device.reference ? state.rows : null;
        return html`<my-verisure-card-v1 id=${"smart-lock-settings-" + device.reference.slice(9)}
          .state=${cardState({ title: device.alias ?? this._t("smart_lock_status_unnamed"), headingLevel: 3 })}>
          ${this._button(this._t("smart_lock_settings_read"), () => {
            if (!this._privateActive() && this._controller.state.selected === selected) this._smartLockSettings.readLock(selected, device.reference);
          }, busy)}
          ${row ? html`<div aria-live="polite">
            <dl class="routine-details">
              <dt>${this._t("smart_lock_settings_latch")}</dt><dd>${row.latch === 0 ? this._t("smart_lock_settings_off") : duration(row.latch)}</dd>
              <dt>${this._t("smart_lock_settings_autolock")}</dt><dd>${row.active === null ? unknown : this._t(row.active ? "smart_lock_settings_on" : "smart_lock_settings_off")}</dd>
              <dt>${this._t("smart_lock_settings_delay")}</dt><dd>${duration(row.timeout)}</dd>
            </dl>
            <p>${this._t("svk_sound_received")}${this._time(row.receivedAt)}</p>
            ${typeof row.changed === "boolean" ? html`<p role="status">${this._t(row.changed
              ? (row.autolockChanged ? "smart_lock_autolock_saved" : "smart_lock_assistant_saved") : "smart_lock_assistant_same")}</p>` : ""}
            ${row.review && selected.smart_lock_assistant_edit === true ? html`
              <label>${this._t("smart_lock_assistant_choose")}
                <select ?disabled=${busy} @change=${event => this._smartLockSettings.chooseAssistant(Number(event.currentTarget.value))}>
                  ${doorAssistantTimes.map(seconds => html`<option value=${seconds} .selected=${seconds === (state.draft?.seconds ?? row.latch)}>
                    ${seconds === 0 ? this._t("smart_lock_settings_off") : duration(seconds)}
                  </option>`)}
                </select>
              </label>
              ${row.autolockEditable ? html`
                <label>${this._t("smart_lock_autolock_choose")}
                  <select ?disabled=${busy} @change=${event => this._smartLockSettings.chooseAutolock("active", event.currentTarget.value === "on")}>
                    <option value="off" .selected=${!(state.draft?.active ?? row.active)}>${this._t("smart_lock_settings_off")}</option>
                    <option value="on" .selected=${state.draft?.active ?? row.active}>${this._t("smart_lock_settings_on")}</option>
                  </select>
                </label>
                <label>${this._t("smart_lock_autolock_delay")}
                  <select ?disabled=${busy} @change=${event => this._smartLockSettings.chooseAutolock("timeout_seconds", Number(event.currentTarget.value))}>
                    ${smartLockAutolockTimes.map(seconds => html`<option value=${seconds} .selected=${seconds === (state.draft?.timeout_seconds ?? row.timeout)}>${duration(seconds)}</option>`)}
                  </select>
                </label>` : ""}
              ${state.draft === undefined ? "" : html`<div class="actions">
                ${this._button(this._t(state.draft.seconds === undefined ? "smart_lock_autolock_save" : "smart_lock_assistant_save"), () => {
                  if (!this._privateActive() && this._controller.state.selected === selected) this._smartLockSettings.saveSettings(selected, device.reference);
                }, busy)}
                ${this._button(this._t("smart_lock_assistant_discard"), () => this._smartLockSettings.cancelChange(), busy)}
              </div>`}` : ""}
          </div>` : ""}
        </my-verisure-card-v1>`;
      })}</div>
    </section>`;
  }
  _sensorSuspensionsView(selected, busy) {
    const scope = sensorSuspensionsScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const devices = sensorSuspensionDevices(selected);
    const aliases = new Map(devices.map(device => [device.reference, device.alias]));
    const local = this._suspensionSelection;
    const route = entryRoute(window.location.search);
    const hash = /^#sensor-suspensions-([a-f0-9]{64})$/.exec(window.location.hash);
    const routeTarget = hash && route.entryId === selected.entry_id ? "physical_" + hash[1] : null;
    const chosen = local?.scope === scope ? local.reference : routeTarget;
    const target = aliases.has(chosen) ? chosen : null;
    const observed = this._sensorSuspensions?.state;
    const state = observed?.scope === scope && observed.entry === selected.entry_id ? observed : null;
    const reading = state?.rows?.reference === target ? state.rows : null;
    const isCurrent = () => !this._privateActive() && this._controller.state.selected === selected;
    const unknown = this._t("system_information_unknown");
    const unnamed = this._t("sensor_suspensions_unmatched");
    return html`<section id="sensor-suspensions" aria-label=${this._t("sensor_suspensions")}>
      <h2>${this._t("sensor_suspensions")}</h2>
      ${devices.length ? html`<label class="stack">${this._t("sensor_suspensions_target")}
        <select ?disabled=${busy} @change=${event => {
          if (!isCurrent()) return;
          const value = event.currentTarget.value;
          if (value && !aliases.has(value)) return;
          this._suspensionSelection = { scope, reference: value || null };
          this._sensorSuspensions.clear();
          this._revision++;
        }}>
          <option value="" .selected=${target === null}>${this._t("sensor_suspensions_all")}</option>
          ${devices.map(device => html`<option value=${device.reference} .selected=${target === device.reference}>
            ${device.alias ?? device.family}
          </option>`)}
        </select>
      </label>` : ""}
      ${this._button(this._t("sensor_suspensions_read"), () => {
        if (isCurrent()) this._sensorSuspensions.readSelection(selected, target);
      }, busy)}
      ${state ? this._button(this._t("sensor_suspensions_hide"), () => this._sensorSuspensions.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${reading ? html`<div aria-live="polite">
        ${reading.state ? html`<p>${this._t("sensor_suspensions_" + reading.state)}</p>` : ""}
        ${reading.schedules.length ? html`<ul>${reading.schedules.map(row => html`<li>
          <bdi>${aliases.get(row.reference) ?? unnamed}</bdi>
          · ${this._t("sensor_suspensions_reported_time")} ${row.date ?? unknown} ${row.time ?? unknown}
        </li>`)}</ul>` : ""}
        ${reading.omitted ? html`<p>${this._t("sensor_suspensions_incomplete")}</p>`
          : reading.schedules.length ? "" : html`<p>${this._t("sensor_suspensions_empty")}</p>`}
        <p>${this._t("panel_power_received")}${this._time(reading.receivedAt)}</p>
      </div>` : ""}
    </section>`;
  }
  _panelPowerView(selected) {
    const power = panelPowerModel(selected, this._controller?.wall());
    if (power === null || this.hass.user?.is_admin === false) return "";
    return html`<section id="panel-power" aria-label=${this._t("panel_power")}>
      <h2>${this._t("panel_power")}</h2>
      ${power.state === "reported"
        ? html`<p>${this._t("panel_power_" + power.power)}</p><p>${this._t("panel_power_received")}${this._time(power.receivedAt)}</p>`
        : html`<p>${this._t("panel_power_" + power.state)}</p>`}
    </section>`;
  }
  _panelExceptionsView(selected, busy) {
    const scope = panelExceptionsScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const observed = this._panelExceptions?.state;
    const state = observed?.scope === scope && observed.entry === selected.entry_id ? observed : null;
    const reading = state ? this._panelExceptions.reading() : null;
    return html`<section id="panel-exceptions" aria-label=${this._t("panel_exceptions")}>
      <h2>${this._t("panel_exceptions")}</h2>
      ${this._button(this._t("panel_exceptions_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._panelExceptions.read(selected);
      }, busy)}
      ${state ? this._button(this._t("panel_exceptions_hide"), () => this._panelExceptions.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${reading ? html`<div aria-live="polite">
        ${reading.state === "reported" ? html`
          ${reading.alerts.length ? html`<ul>${reading.alerts.map(row => html`<li>
            ${this._t("panel_exceptions_" + (row.kind === "unknown" ? "unknown_kind" : row.kind))}
            ${row.alias ? html`<bdi>${row.alias}</bdi>` : ""}
            ${row.device_type ? html`<bdi>${row.device_type}</bdi>` : ""}
          </li>`)}</ul>` : ""}
          ${reading.incomplete ? html`<p>${this._t("panel_exceptions_incomplete")}</p>`
            : reading.alerts.length ? "" : html`<p>${this._t("panel_exceptions_clear")}</p>`}
          <p>${this._t("panel_power_received")}${this._time(reading.observed_at)}</p>`
          : html`<p>${this._t("panel_exceptions_" + reading.state)}</p>`}
      </div>` : ""}
    </section>`;
  }
  _systemInformationView(selected, busy) {
    const scope = systemInformationScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._systemInformation?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    return html`<section id="system-information" aria-label=${this._t("system_information")}>
      <h2>${this._t("system_information")}</h2>
      ${this._button(this._t("system_information_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._systemInformation.read(selected);
      }, busy)}
      ${state ? this._button(this._t("system_information_hide"), () => this._systemInformation.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${state?.rows ? html`<dl class="routine-details" aria-live="polite">${systemInformationFields.map(field => html`
        <dt>${this._t("system_information_" + field)}</dt>
        <dd><bdi>${state.rows[field] ?? this._t("system_information_unknown")}</bdi></dd>`)}</dl>` : ""}
    </section>`;
  }
  _maintenanceHistoryView(selected, busy) {
    const scope = maintenanceHistoryScope(selected);
    if (!scope || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const current = this._maintenanceHistory?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const history = state?.rows;
    const visit = this._t("maintenance_history_visit");
    const fields = ["date", "description", "technician"];
    return html`<section id="maintenance-history" aria-label=${this._t("maintenance_history")}>
      <h2>${this._t("maintenance_history")}</h2>
      ${this._button(this._t("maintenance_history_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._maintenanceHistory.read(selected);
      }, busy)}
      ${state ? this._button(this._t("maintenance_history_hide"), () => this._maintenanceHistory.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${history && history.visits.length === 0 && history.omitted === 0
        ? html`<p>${this._t("maintenance_history_empty")}</p>` : ""}
      ${history?.omitted ? html`<p role="status">${this._t("maintenance_history_omitted")} (${history.omitted})</p>` : ""}
      ${history?.visits.map(row => html`<my-verisure-card-v1
        .state=${cardState({ title: row.number === null ? visit : `${visit} ${row.number}`, headingLevel: 3 })}>
        <dl class="routine-details">${fields.map(field => html`
          <dt>${this._t("maintenance_history_" + field)}</dt>
          <dd><bdi>${row[field] ?? this._t("system_information_unknown")}</bdi></dd>`)}</dl>
      </my-verisure-card-v1>`)}
    </section>`;
  }
  _wifiSignalView(selected, busy) {
    const scope = wifiSignalScope(selected);
    if (!scope || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const observed = this._wifiSignal?.state;
    const state = observed?.scope === scope && observed.entry === selected.entry_id ? observed : null;
    const reading = state?.rows;
    return html`<section id="wifi-signal" aria-label=${this._t("wifi_signal")}>
      <h2>${this._t("wifi_signal")}</h2>
      ${this._button(this._t("wifi_signal_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._wifiSignal.read(selected);
      }, busy)}
      ${state ? this._button(this._t("wifi_signal_hide"), () => this._wifiSignal.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${reading ? html`<div aria-live="polite">
        ${reading.state === "measured"
          ? html`<dl class="routine-details"><dt>${this._t("wifi_signal_level")}</dt><dd>${reading.level} / 4</dd></dl>`
          : html`<p>${this._t("wifi_signal_" + reading.state)}</p>`}
        <p>${this._t("svk_sound_received")}${this._time(reading.receivedAt)}</p>
      </div>` : ""}
    </section>`;
  }
  _doorbellView(selected, busy) {
    const scope = doorbellScope(selected);
    if (!scope || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._doorbell?.state;
    const state = current?.entry === selected.entry_id && current.scope === scope ? current : null;
    const rows = state?.rows;
    return html`<section id="doorbell-routing" aria-label=${this._t("doorbell_routing")}>
      <h2>${this._t("doorbell_routing")}</h2>
      <p>${this._t("doorbell_description")}</p>
      ${this._button(this._t("doorbell_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._doorbell.read(selected);
      }, busy)}
      ${state ? this._button(this._t("doorbell_hide"), () => this._doorbell.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows ? html`<div aria-live="polite">
        ${rows.keypads?.length ? html`<ul>${rows.keypads.map(alias => html`<li><bdi>${alias ?? this._t("svk_sound_keypad")}</bdi></li>`)}</ul>`
          : html`<p>${this._t(rows.keypads === null ? "system_information_unknown" : "doorbell_empty")}</p>`}
        ${rows.unresolved ? html`<p>${this._t("doorbell_unresolved")} · ${rows.unresolved}</p>` : ""}
        <p>${this._t("svk_sound_received")}${this._time(rows.receivedAt)}</p>
      </div>` : ""}
    </section>`;
  }
  _readerQuickLockingView(selected, busy) {
    const scope = readerQuickLockingScope(selected);
    if (!scope || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const current = this._readerQuickLocking?.state;
    const state = current?.entry === selected.entry_id && current.scope === scope ? current : null;
    const result = state?.rows;
    const isCurrent = () => !this._privateActive() && this._controller.state.selected === selected;
    const choose = enabled => {
      if (isCurrent()) this._readerQuickLocking.choose(selected, result.review, enabled);
    };
    return html`<section id="reader-quick-locking" aria-label=${this._t("quick_locking")}>
      <h2>${this._t("quick_locking")}</h2>
      ${this._button(this._t("quick_locking_read"), () => {
        if (isCurrent()) this._readerQuickLocking.read(selected);
      }, busy)}
      ${state ? this._button(this._t("quick_locking_hide"), () => this._readerQuickLocking.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${result ? html`<div aria-live="polite">
        <p>${this._t("quick_locking_" + result.state)}</p>
        ${result.readers.length ? html`<dl class="routine-details">${result.readers.map(({ alias, enabled }) => html`
          <dt><bdi>${alias ?? this._t("quick_locking_reader")}</bdi></dt>
          <dd>${this._t(enabled === null ? "quick_locking_unreported" : enabled ? "yes" : "no")}</dd>`)}</dl>` : ""}
        ${result.omitted ? html`<p>${this._t("quick_locking_omitted")} · ${result.omitted}</p>` : ""}
        <p>${this._t("svk_sound_received")}${this._time(result.receivedAt)}</p>
        ${result.changed !== null ? html`<p role="status">${this._t(result.changed ? "quick_locking_saved" : "quick_locking_unchanged")}</p>` : ""}
        ${result.review && state.draft === undefined ? html`
          ${result.state !== "enabled" ? this._button(this._t("quick_locking_allow"), () => choose(true), busy) : ""}
          ${result.state !== "disabled" ? this._button(this._t("quick_locking_require"), () => choose(false), busy) : ""}
        ` : ""}
        ${result.review && state.draft !== undefined ? html`<my-verisure-card-v1
          .state=${cardState({ title: this._t("quick_locking_review"), headingLevel: 3 })}>
          <p>${this._t(state.draft ? "quick_locking_allow" : "quick_locking_require")}</p>
          ${this._button(this._t("quick_locking_save"), () => {
            if (isCurrent()) this._readerQuickLocking.save(selected, result.review);
          }, busy)}
          ${this._button(this._t("quick_locking_discard"), () => choose(null), busy)}
        </my-verisure-card-v1>` : ""}
      </div>` : ""}
    </section>`;
  }
  _svkSoundView(selected, busy) {
    const devices = svkSoundDevices(selected);
    if (!devices.length || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const scope = svkSoundScope(selected), current = this._svkSound?.state;
    const state = current?.entry === selected.entry_id && current.scope === scope ? current : null;
    return html`<section id="svk-sound" aria-label=${this._t("svk_sound")}>
      <h2>${this._t("svk_sound")}</h2>
      ${state ? this._button(this._t("svk_sound_hide"), () => this._svkSound.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      <div class="grid">${devices.map(device => {
        const rows = state?.rows?.reference === device.reference ? state.rows : null;
        const draft = state?.draft ?? rows?.levels;
        const isCurrent = () => !this._privateActive() && this._controller.state.selected === selected;
        return html`<my-verisure-card-v1 id=${"svk-sound-" + device.reference.slice(9)}
          .state=${cardState({ title: device.alias ?? this._t("svk_sound_keypad"), headingLevel: 3 })}>
          ${this._button(this._t("svk_sound_read"), () => {
            if (isCurrent()) this._svkSound.readKeypad(selected, device.reference);
          }, busy || state?.pending)}
          ${rows ? html`<div aria-live="polite"><dl class="routine-details">${svkSoundFields.map(field => {
            const level = rows.levels[field], preset = svkSoundPreset(field, level);
            return html`<dt>${this._t("svk_sound_" + field)}</dt><dd>${preset ? `${this._t("svk_sound_" + preset)} · ${level} dB` : this._t("system_information_unknown")}</dd>`;
          })}</dl><p>${this._t("svk_sound_received")}${this._time(rows.receivedAt)}</p>
            ${rows.changed ? html`<p role="status">${this._t("svk_sound_saved")}</p>` : ""}
          </div>` : ""}
          ${rows?.review ? html`<div class="routine-inputs">
            ${svkSoundFields.map(field => html`<label>${this._t("svk_sound_" + field)}
              <select .value=${String(draft[field])} ?disabled=${busy} @change=${event => {
                if (isCurrent()) this._svkSound.edit(selected, rows.review, field, Number(event.target.value));
              }}>
                ${svkSoundOptions(field).map(({ level, preset }) => html`
                  <option value=${level} ?selected=${draft[field] === level}>${this._t("svk_sound_" + preset)} · ${level} dB</option>`)}
              </select>
            </label>`)}
            ${this._button(this._t("svk_sound_save"), () => {
              if (isCurrent()) this._svkSound.save(selected, rows.review);
            }, busy || svkSoundFields.every(field => draft[field] === rows.levels[field]))}
          </div>` : ""}
        </my-verisure-card-v1>`;
      })}</div>
    </section>`;
  }
  _conectameStatusView(selected, busy) {
    const scope = conectameStatusScope(selected);
    if (!scope) return html``;
    const current = this._conectameStatus?.state;
    const state = current?.entry === selected.entry_id && current.scope === scope ? current : null;
    return html`<section id="conectame-status" aria-label=${this._t("conectame_status")}>
      <h2>${this._t("conectame_status")}</h2>
      <p>${this._t("conectame_status_manage")}</p>
      ${this._button(this._t("conectame_status_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._conectameStatus.read(selected);
      }, busy)}
      ${state ? this._button(this._t("conectame_status_hide"), () => this._conectameStatus.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("loading")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${state?.rows ? html`<div aria-live="polite">
        <p>${this._t("conectame_status_" + state.rows.status)}</p>
        <p>${this._t("conectame_status_received")}${this._time(state.rows.receivedAt)}</p>
      </div>` : ""}
    </section>`;
  }
  _installationAliasView(selected, busy) {
    const scope = installationAliasScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._installationAlias?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const rows = state?.rows;
    const canAct = () => !this._privateActive() && this._controller.state.selected === selected;
    return html`<section id="installation-alias" aria-label=${this._t("installation_alias")}>
      <h2>${this._t("installation_alias")}</h2>
      ${this._button(this._t("installation_alias_read"), () => {
        if (canAct()) this._installationAlias.read(selected);
      }, busy)}
      ${state ? this._button(this._t("installation_alias_hide"), () => this._installationAlias.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows ? html`<div class="setting">
        <dl class="routine-details"><dt>${this._t("installation_alias_current")}</dt>
          <dd><bdi dir="auto">${rows.alias ?? this._t("installation_alias_absent")}</bdi></dd></dl>
        <label>${this._t("installation_alias_input")}<input type="text" dir="auto" maxlength="15" autocomplete="off"
          .value=${state.draft ?? ""} ?disabled=${busy} @input=${event => this._installationAlias.edit(selected, event.target.value)}></label>
        ${this._button(this._t("installation_alias_save"), () => {
          if (canAct()) this._installationAlias.save(selected, rows.review);
        }, busy || !validInstallationAlias(state.draft) || state.draft === rows.alias)}
      </div>` : ""}
      ${typeof rows?.changed === "boolean" ? html`<p role="status">${this._t(rows.changed ? "installation_alias_saved" : "installation_alias_same")}</p>` : ""}
    </section>`;
  }
  _contactLanguageView(selected, busy) {
    const scope = contactLanguageScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._contactLanguage?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const rows = state?.rows;
    const option = rows?.choices.find(row => row.id === rows.current);
    const canAct = () => !this._privateActive() && this._controller.state.selected === selected;
    const status = code => this._t(code === null ? "contact_status_unreported" : "contact_status_" + code);
    return html`<section id="contact-language" aria-label=${this._t("contact_details")}>
      <h2>${this._t("contact_details")}</h2>
      ${this._button(this._t("contact_details_read"), () => {
        if (canAct()) this._contactLanguage.read(selected);
      }, busy)}
      ${state ? this._button(this._t("contact_details_hide"), () => this._contactLanguage.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows ? html`<dl class="routine-details" aria-live="polite">
        <dt>${this._t("contact_email_status")}</dt><dd>${status(rows.channels.email)}</dd>
        <dt>${this._t("contact_phone_status")}</dt><dd>${status(rows.channels.phone)}</dd>
      </dl>
      ${Object.values(rows.channels).some(code => code !== null) ? html`<p>${this._t("contact_status_official")}</p>` : ""}
      <h3>${this._t("contact_language")}</h3>
      <p>${this._t("contact_language_for_verisure")}</p>` : ""}
      ${rows && !option ? html`<p role="status">${this._t("unknown_state")}</p>` : ""}
      ${rows && option ? html`<div class="setting">
        <p>${option.label}</p>
        <label>${this._t("contact_language_choose")}<select .value=${state.choice ?? option.id} ?disabled=${busy}
          @change=${event => this._contactLanguage.choose(selected, event.target.value)}>
          ${rows.choices.map(row => html`<option value=${row.id} .selected=${row.id === (state.choice ?? option.id)}>${row.label}</option>`)}
        </select></label>
        ${this._button(this._t("contact_language_save"), () => {
          if (canAct()) this._contactLanguage.save(selected, rows.review);
        }, busy || !state.choice || state.choice === option.id)}
      </div>` : ""}
      ${typeof rows?.changed === "boolean" ? html`<p role="status">${this._t(rows.changed ? "contact_language_saved" : "contact_language_same")}</p>` : ""}
    </section>`;
  }
  _actionPlansView(selected, busy) {
    const scope = actionPlanScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._actionPlans?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const overview = state?.rows?.overview;
    const presence = exists => this._t(exists ? "action_plans_present" : "action_plans_absent");
    const enabled = value => this._t(value === null ? "unknown_state" : value ? "action_plans_on" : "action_plans_off");
    const civilTime = (day, time) => {
      const value = day && time ? `${day}T${time}` : day ?? time;
      return value ? html`<time datetime=${value}>${value.replace("T", " · ")}</time>` : this._t("unknown_state");
    };
    const vacation = overview?.vacation;
    return html`<section id="action-plans" aria-label=${this._t("action_plans")}>
      <h2>${this._t("action_plans")}</h2>
      ${this._button(this._t("action_plans_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._actionPlans.read(selected);
      }, busy)}
      ${state ? this._button(this._t("action_plans_hide"), () => this._actionPlans.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${overview ? html`<dl class="routine-details" aria-live="polite">
        <dt>${this._t("action_plans_general")}</dt><dd>${presence(overview.general_present)}</dd>
        <dt>${this._t("action_plans_vacation")}</dt><dd>${presence(overview.vacation_present)}</dd>
        ${vacation ? html`
          <dt>${this._t("action_plans_enabled")}</dt><dd>${enabled(vacation.enabled)}</dd>
          <dt>${this._t("long_term_schedule_start")}</dt><dd>${civilTime(vacation.start_date, vacation.start_time)}</dd>
          <dt>${this._t("long_term_schedule_end")}</dt><dd>${civilTime(vacation.end_date, vacation.end_time)}</dd>` : ""}
      </dl>` : ""}
    </section>`;
  }
  _longTermScheduleView(selected, busy) {
    const scope = longTermScheduleScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin === false) return "";
    const current = this._longTermSchedule?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const period = state?.rows?.schedule;
    const mode = value => value === null ? this._t("unknown") : this._t("long_term_mode_" + value);
    const wallClock = (day, time) => html`<time datetime=${day + "T" + time}>${day} · ${time}</time>`;
    return html`<section id="long-term-schedule" aria-label=${this._t("long_term_schedule")}>
      <h2>${this._t("long_term_schedule")}</h2>
      ${this._button(this._t("long_term_schedule_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._longTermSchedule.read(selected);
      }, busy)}
      ${state ? this._button(this._t("long_term_schedule_hide"), () => this._longTermSchedule.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${period === null ? html`<p role="status">${this._t("long_term_schedule_empty")}</p>` : ""}
      ${period ? html`<div class="setting">
        <dl class="routine-details">
          <dt>${this._t("long_term_schedule_start")}</dt><dd>${wallClock(period.start_date, period.start_time)}</dd>
          <dt>${this._t("long_term_schedule_end")}</dt><dd>${wallClock(period.end_date, period.end_time)}</dd>
          <dt>${this._t("long_term_schedule_interior")}</dt><dd>${mode(period.interior)}</dd>
          <dt>${this._t("long_term_schedule_exterior")}</dt><dd>${mode(period.exterior)}</dd>
        </dl>
        <p>${this._t("long_term_schedule_clock")}</p>
      </div>` : ""}
    </section>`;
  }
  _contractView(selected, busy) {
    const scope = contractScope(selected);
    if (!scope || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const observed = this._contract?.state;
    const state = observed?.scope === scope && observed.entry === selected.entry_id ? observed : null;
    const location = window.location.href;
    const user = this.hass.user.id;
    const current = () => {
      const active = this._controller?.state.selected;
      return this.isConnected && !this._privateActive() && window.location.href === location
        && this.hass.user?.id === user && this.hass.user?.is_admin === true
        && active?.entry_id === selected.entry_id && contractScope(active) === scope;
    };
    const submit = (event, action) => {
      event.preventDefault();
      const form = event.currentTarget;
      const value = form.elements.namedItem("contract-value").value;
      form.reset();
      if (current()) this._contract.submit(selected, action, value, current, this._savePrivateFile);
    };
    const phone = state?.step === "phone", code = state?.step === "code";
    return html`<section id="installation-contract" aria-label=${this._t("contract_document")}>
      <h2>${this._t("contract_document")}</h2>
      ${!state?.reference ? this._button(this._t("contract_read"),
        () => this._contract.read(selected, current, this._savePrivateFile), busy) : ""}
      ${state ? this._button(this._t("contract_cancel"), () => this._contract.clear()) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${state?.notice ? html`<p role="status">${this._t(state.notice)}</p>` : ""}
      ${phone && !state.pending ? html`<form @submit=${event => submit(event, "send")}>
        <label>${this._t("contract_phone")}
          <select name="contract-value" required><option value="" selected></option>
            ${Object.entries(state.phones).map(([id, label]) => html`<option value=${id}>${label}</option>`)}
          </select>
        </label>
        ${this._button(this._t("contract_send"), event => event.currentTarget.closest("form").requestSubmit(), busy)}
      </form>` : ""}
      ${code && !state.pending ? html`<p role="status">${this._t("contract_sms_sent")}</p>
        <form @submit=${event => submit(event, "verify")}>
          <label>${this._t("contract_code")}
            <input name="contract-value" type="password" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6,8}" required />
          </label>
          ${this._button(this._t("contract_verify"), event => event.currentTarget.closest("form").requestSubmit(), busy)}
        </form>` : ""}
    </section>`;
  }
  _invoicesView(selected, busy) {
    const scope = invoiceScope(selected);
    if (!scope || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const observed = this._invoices?.state;
    const state = observed?.scope === scope && observed.entry === selected.entry_id ? observed : null;
    const rows = state?.rows;
    const location = window.location.href;
    const user = this.hass.user.id;
    const current = () => {
      const active = this._controller?.state.selected;
      return this.isConnected && !this._privateActive() && window.location.href === location
        && this.hass.user?.id === user && this.hass.user?.is_admin === true
        && active?.entry_id === selected.entry_id && invoiceScope(active) === scope;
    };
    const dateFormat = rows ? new Intl.DateTimeFormat(this.hass.language, { dateStyle: "long", timeZone: "UTC" }) : null;
    return html`<section id="installation-invoices" aria-label=${this._t("invoices")}>
      <h2>${this._t("invoices")}</h2>
      ${this._button(this._t("invoices_read"), () => { if (current()) this._invoices.read(selected); }, busy)}
      ${state ? this._button(this._t("invoices_hide"), () => this._invoices.clear()) : ""}
      ${(state?.pending || state?.downloading) ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows?.invoices.length ? html`<ol>${rows.invoices.map(row => html`<li>
        ${row.date ? dateFormat.format(new Date(row.date + "T00:00:00Z")) : this._t("invoice_date_unknown")}
        ${this._button(this._t("invoice_download"),
          () => this._invoices.download(selected, row.reference, current, this._savePrivateFile), busy)}
      </li>`)}</ol>` : ""}
      ${rows && !rows.invoices.length && !rows.omitted ? html`<p>${this._t("invoices_empty")}</p>` : ""}
      ${rows?.omitted ? html`<p role="status">${this._t("invoices_omitted")} (${rows.omitted})</p>` : ""}
    </section>`;
  }
  _incidentHistoryView(selected, busy) {
    const scope = incidentHistoryScope(selected);
    if (scope === null || typeof this.hass?.fetchWithAuth !== "function" || this.hass.user?.is_admin !== true) return "";
    const current = this._incidents?.state;
    const state = current?.scope === scope && current.entry === selected.entry_id ? current : null;
    const rows = state?.rows;
    const location = window.location.href;
    const user = this.hass.user.id;
    const liveSelection = () => {
      const active = this._controller?.state.selected;
      return this.isConnected && !this._privateActive() && window.location.href === location
        && this.hass.user?.id === user && this.hass.user?.is_admin === true
        && active?.entry_id === selected.entry_id && incidentHistoryScope(active) === scope;
    };
    const format = rows ? new Intl.DateTimeFormat(this.hass.language, {
      timeZone: "UTC", timeZoneName: "short", year: "numeric", month: "short", day: "numeric",
      hour: "2-digit", minute: "2-digit",
    }) : null;
    const renderTime = value => {
      if (value === null) return this._t("incidents_date_unknown");
      const time = new Date(value * 1000);
      return html`<time datetime=${time.toISOString()}>${format.format(time)}</time>`;
    };
    return html`<section id="incident-history" aria-label=${this._t("incidents")}>
      <h2>${this._t("incidents")}</h2>
      ${this._button(this._t("incidents_read"), () => {
        if (!this._privateActive() && this._controller.state.selected === selected) this._incidents.read(selected);
      }, busy)}
      ${state ? this._button(this._t("incidents_hide"), () => this._incidents.clear(), false) : ""}
      ${state?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
      ${state?.error ? html`<p role="alert">${this._t(state.error)}</p>` : ""}
      ${rows?.incidents.length ? html`<ul>${rows.incidents.map(row => {
        const status = row.open === null ? "incidents_unknown" : row.open ? "incidents_open" : "incidents_closed";
        const detail = state.detail?.reference === row.reference ? state.detail : null;
        const detectionAccess = selected.incident_photo_detections === true;
        const photos = detectionAccess || !detail?.photos?.includeDetections ? detail?.photos : null;
        const detectionStatus = { empty: "incident_detections_empty", unavailable: "incident_detections_unavailable",
          verification: "incidents_intervention", paused: "incidents_paused" };
        return html`<li>${renderTime(row.date)} · ${this._t(status)}
          ${row.reference ? this._button(this._t("incident_detail_read"), () => {
            if (!this._privateActive() && this._controller.state.selected === selected) this._incidents.readDetail(selected, row.reference);
          }, busy) : ""}
          ${detail ? html`<my-verisure-card-v1 .state=${cardState({ title: this._t("incident_detail"), headingLevel: 3 })}>
            ${this._button(this._t("incident_detail_hide"), () => this._incidents.hideDetail())}
            ${detail.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
            ${detail.error ? html`<p role="alert">${this._t(detail.error)}</p>` : ""}
            ${detail.value?.report ? this._button(this._t("incident_occupancy_report_download"),
              () => this._incidents.downloadOccupancyReport(selected, row.reference, detail.value.report, liveSelection, this._savePrivateFile), busy) : ""}
            ${detail.report?.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
            ${detail.report?.error ? html`<p role="alert">${this._t(detail.report.error)}</p>` : ""}
            ${detail.report?.value ? html`<p role="status">${this._t("incident_occupancy_report_downloaded")}</p>` : ""}
            ${detail.value ? html`<p>${renderTime(detail.value.date)}</p>
              ${detail.value.summary ? html`<p><strong>${this._t("incident_detail_status")}</strong> · ${incidentSummaryText(detail.value.summary, this.hass.language)}</p>` : ""}<ul>
              ${detail.value.events.map(event => html`<li>${renderTime(event.date)} · ${incidentEventText(event, this.hass.language)}
                ${event.photo_reference ? this._button(this._t("incident_photos_show"), () => {
                  if (!this._privateActive() && this._controller.state.selected === selected)
                    this._incidents.readPhotos(selected, row.reference, event.photo_reference);
                }, busy) : ""}
                ${event.photo_reference && detectionAccess ? this._button(this._t("incident_photos_with_detections"), () => {
                  if (!this._privateActive() && this._controller.state.selected === selected)
                    this._incidents.readPhotos(selected, row.reference, event.photo_reference, true);
                }, busy) : ""}
              </li>`)}
              </ul>` : ""}
            ${photos ? html`
              ${this._button(this._t("incident_photos_hide"), () => this._incidents.hidePhotos())}
              ${photos.pending ? html`<p role="status">${this._t("pending")}</p>` : ""}
              ${photos.error ? html`<p role="alert">${this._t(photos.error)}</p>` : ""}
              ${photos.value?.length ? html`<div class="incident-gallery">${photos.value.map((source, index) => photos.detections
                ? historicalPhotoView(source, photos.detections.frames[index] ?? [], this._t("incident_photo"), this.hass?.language)
                : html`<img src=${source} alt=${this._t("incident_photo")} decoding="async">`)}</div>` : ""}
              ${photos.value?.length === 0 ? html`<p>${this._t("incident_photos_empty")}</p>` : ""}
              ${photos.value?.length && photos.detections && photos.detections.state !== "reported"
                ? html`<p role="status">${this._t(detectionStatus[photos.detections.state])}</p>` : ""}
            ` : ""}
          </my-verisure-card-v1>` : ""}
        </li>`;
      })}</ul>` : ""}
      ${rows && rows.incidents.length === 0 && rows.omitted === 0 ? html`<p>${this._t("incidents_empty")}</p>` : ""}
      ${rows?.omitted ? html`<p role="status">${this._t("incidents_partial")} (${rows.omitted})</p>` : ""}
    </section>`;
  }
  _downloadRevisionReport(entry) {
    const location = window.location.href;
    const user = this.hass.user?.id;
    const current = () => this.isConnected && !this._privateActive() && window.location.href === location
      && this.hass.user?.id === user && this._controller?.state.selected?.entry_id === entry;
    if (!current()) return;
    this._controller.downloadRemoteRevision((...args) => this.hass.fetchWithAuth(...args), this._savePrivateFile, current);
  }
  _savePrivateFile(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    try { link.click(); }
    finally { setTimeout(() => URL.revokeObjectURL(url), 1000); }
  }
  _delayView(busy) {
    const selected = this._controller?.state.selected;
    if (!delayAllowed(selected, "get_entry_exit_delays")) return "";
    const model = this._controller.panelDelays();
    return html`<section aria-label=${this._t("delays")}>
      <h2>${this._t("delays")}</h2><p>${this._t("delay_note")}</p>
      ${this._button(this._t("read_delays"), () => {
        if (!this._privateActive()) this._controller.readPanelDelays();
      }, busy)}
      <p><small>${this._t("state")}: ${this._t(model.read.state + "_state")}${this._time(model.read.observed_at)}</small></p>
      ${!model.resources.length ? html`<p>${this._t("delay_empty")}</p>` : ""}
      <div class="grid">${repeat(model.resources, row => selected.entry_id + row.reference, row => {
        const baseline = delayBaseline(row, model.choices);
        const title = row.kind === "legacy" ? this._t("delays") : row.partition_name + " · " + row.mode_label;
        const canWrite = delayAllowed(selected, row.kind === "legacy" ? "set_entry_exit_delays" : "set_partition_delays");
        return html`<my-verisure-card-v1 .state=${cardState({ title, headingLevel: 3 })}>
          ${Object.keys(row.settings).map(field => html`<section class="setting" aria-label=${this._t(field)}>
            <h4>${this._t(field)}</h4>${this._observation(row, field)}
            ${canWrite ? html`<form @submit=${event => {
              event.preventDefault();
              if (!this._privateActive()) this._controller.editPanelDelay(row.reference, field, event.currentTarget.elements.namedItem("seconds").value, baseline);
            }}>
              <label>${this._t(field)} · s<select name="seconds" aria-label=${title + " · " + this._t(field) + " · s"} required ?disabled=${busy || baseline === null}>
                <option value="">${this._t("choose_private")}</option>
                ${model.choices[field.startsWith("entry") ? "entry" : "exit"].map(value => html`<option value=${String(value)}>${value} s</option>`)}
              </select></label>
              <my-verisure-button-v1 type="submit" .disabled=${busy || baseline === null} .state=${buttonState({ label: this._t("delay_save"), variant: "primary" })}></my-verisure-button-v1>
            </form>` : ""}
          </section>`)}
        </my-verisure-card-v1>`;
      })}</div>
    </section>`;
  }
  _credentialRecoveryView(state, busy) {
    if (this.hass?.user?.is_admin === false) return "";
    const entries = state.entries.filter(entry => entry.credential_recovery === true
      && (!entry.ready || state.selected?.entry_id === entry.entry_id));
    if (!entries.length) return "";
    const recovery = this._credentialRecovery;
    return html`<div class="actions">${entries.map(entry => html`
      ${this._button(this._t("credential_recovery") + (state.entries.length > 1 ? ` · ${entry.title}` : ""),
        () => this._startCredentialRecovery(entry.entry_id), busy || recovery?.pending)}
      ${recovery?.entry === entry.entry_id && !recovery.pending ? recovery.failed
        ? html`<p role="alert">${this._t("credential_recovery_unavailable")}</p>`
        : html`<p role="status">${this._t("credential_recovery_ready")} <a href="/config/repairs">${this._t("credential_recovery_repairs")}</a></p>` : ""}
    `)}</div>`;
  }
  async _startCredentialRecovery(entry) {
    if (!this.isConnected || this.hass?.user?.is_admin === false || this._privateActive() || this._credentialRecovery?.pending
      || !this._controller?.state.entries.some(row => row.entry_id === entry && row.credential_recovery === true)) return;
    const recovery = { entry, pending: true, failed: false };
    this._credentialRecovery = recovery;
    this._revision++;
    try {
      await this.hass.callWS({ type: "my_verisure/credentials/recover", config_entry_id: entry });
    } catch {
      recovery.failed = true;
    } finally {
      if (this.isConnected && this._credentialRecovery === recovery) {
        recovery.pending = false;
        this._revision++;
      }
    }
  }
  render() {
    const state = this._controller?.state ?? {
      entries: [],
      selected: null,
      loading: true,
      busy: false,
      error: "",
      notice: "",
    };
    const privateOpen = this._privateActive();
    const busy = state.busy || state.loading || privateOpen || !!this._legacyUsers?.state?.pending || !!this._partitionedUsers?.state?.pending || !!this._longTermSchedule?.state?.pending || !!this._actionPlans?.state?.pending || !!this._contactLanguage?.state?.pending || !!this._installationAlias?.state?.pending || !!this._cameraInventory?.state?.pending
      || !!this._smartLockStatus?.state?.pending
      || !!this._smartLockSettings?.state?.pending
      || !!this._sensorSuspensions?.state?.pending
      || !!this._activityPhoto?.state?.pending
      || !!this._activityExport?.state?.pending
      || !!this._systemInformation?.state?.pending
      || !!this._maintenanceHistory?.state?.pending
      || !!this._svkSound?.state?.pending
      || !!this._doorbell?.state?.pending
      || !!this._readerQuickLocking?.state?.pending
      || !!this._wifiSignal?.state?.pending
      || !!this._panelExceptions?.state?.pending
      || !!this._conectameStatus?.state?.pending
      || !!this._incidents?.state?.pending || !!this._incidents?.state?.detail?.pending
      || !!this._incidents?.state?.detail?.report?.pending
      || !!this._invoices?.state?.pending || !!this._invoices?.state?.downloading
      || !!this._contract?.state?.pending
      || !!this._incidents?.state?.detail?.photos?.pending;
    return html`<header>
        ${this.narrow
          ? html`<button
              aria-label=${this._t("menu")}
              @click=${() =>
                this.dispatchEvent(
                  new CustomEvent("hass-toggle-menu", {
                    bubbles: true,
                    composed: true,
                  }),
                )}
            >
              ☰
            </button>`
          : ""}
        <h1>My Verisure</h1>
      </header>
      <main>
        <h2>${this._t("title")}</h2>
        <p>${this._t("note")}</p>
        <div class="toolbar">
          <label
            >${this._t("installation")}<select
              aria-label=${this._t("installation")}
              .value=${this._controller?.selection ?? ""}
              ?disabled=${state.busy || privateOpen}
              @change=${(event) => this._controller.select(event.target.value)}
            >
              <option value="" .selected=${!this._controller?.selection}>${this._t("choose")}</option>
              ${state.entries.map(
                (entry) =>
                  html`<option
                    value=${entry.entry_id}
                    .selected=${this._controller?.selection === entry.entry_id}
                    ?disabled=${!entry.ready}
                  >
                    ${entry.title}
                  </option>`,
              )}
            </select></label
          >${this._button(this._t("refresh"), () => this._refresh(), busy)}
        </div>
        <a href="/config/integrations/integration/my_verisure"
          >${this._t("settings")}</a
        >
        ${this._credentialRecoveryView(state, busy)}
        ${state.selected?.actions.includes("rename_key") ? html`<div class="actions">
          ${this._button(this._t("keys"), () => this._startKeyRename(), busy)}
        </div>` : ""}
        ${this._keyringView(state.selected, busy)}
        ${this._keyActivityView(busy)}
        ${this._legacyUsersView(state.selected, busy)}
        ${this._partitionedUsersView(state.selected, busy)}
        ${this._longTermScheduleView(state.selected, busy)}
        ${this._actionPlansView(state.selected, busy)}
        ${this._contactLanguageView(state.selected, busy)}
        ${this._installationAliasView(state.selected, busy)}
        ${this._cameraInventoryView(state.selected, busy)}
        ${this._smartLockStatusView(state.selected, busy)}
        ${this._smartLockSettingsView(state.selected, busy)}
        ${this._sensorSuspensionsView(state.selected, busy)}
        ${this._systemInformationView(state.selected, busy)}
        ${this._svkSoundView(state.selected, busy)}
        ${this._doorbellView(state.selected, busy)}
        ${this._readerQuickLockingView(state.selected, busy)}
        ${this._wifiSignalView(state.selected, busy)}
        ${this._panelPowerView(state.selected)}
        ${this._panelExceptionsView(state.selected, busy)}
        ${this._incidentHistoryView(state.selected, busy)}
        ${this._invoicesView(state.selected, busy)}
        ${this._contractView(state.selected, busy)}
        ${this._privateForm()}
        ${this._keyActivationForm()}
        ${this._keyAssignmentForm()}
        ${this._keyTrackingForm()}
        ${this._wifiControls(busy)}
        ${this._wifiForm()}
        ${this._codewordsView(busy)}
        ${this._userPinView(busy)}
        ${this._terminalsView(busy)}
        ${this._visitsView(busy)}
        ${this._maintenanceHistoryView(state.selected, busy)}
        ${this._batteriesView(busy)}
        ${state.error
          ? html`<p class="status error" role="alert">
              ${this._t(state.error)}
            </p>`
          : ""}
        ${state.notice
          ? html`<p class="status" role="status">${this._t(state.notice)}</p>`
          : ""}
        ${state.selected?.reason
          ? html`<p class="status" role="status">
              ${this._t(state.selected.reason)}
            </p>`
          : ""}
        ${this._comfortView(busy)}
        ${this._contactView(busy)}
        ${this._remoteRevisionView(busy)}
        ${this._delayView(busy)}
        ${this._conectameStatusView(state.selected, busy)}
        ${this._routineView(busy)}
        ${this._historyView(busy)}
        ${state.selected
          ? html`<h2>${this._t("devices")}</h2>
              ${!state.selected.devices.length
                ? html`<p>${this._t("empty")}</p>`
                : ""}
              <div class="grid">
                ${repeat(
                  state.selected.devices,
                  (row) => state.selected.entry_id + row.reference,
                  (row) => this._device(row, busy),
                )}
              </div>`
          : ""}
      </main>`;
  }
}
if (!customElements.get("my-verisure-panel"))
  customElements.define("my-verisure-panel", MyVerisurePanel);
