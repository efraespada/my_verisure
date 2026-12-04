"""Fixed GraphQL documents for the verified management operations."""

from dataclasses import dataclass, replace

from ..application.private_pdf import PRIVATE_PDF_MAX_ENCODED


@dataclass(frozen=True)
class Query:
    """Declare one fixed provider operation and its terminal selection."""

    root: str
    declarations: str = "numinst: String!"
    arguments: str = "numinst: $numinst"
    fields: str = "res"
    mutation: bool = False
    response_limit: int | None = None
    operation_name: str | None = None

    @property
    def document(self) -> str:
        definitions = ", ".join(f"${field}" for field in self.declarations.split(", "))
        keyword = "mutation" if self.mutation else "query"
        return f"{keyword} {self.operation_name or self.root}({definitions}) {{ {self.root}({self.arguments}) {{ {self.fields} }} }}"


_NUMINST = "numinst: String!"
_NUMINST_ARG = "numinst: $numinst"
TRUSTED_TERMINALS = Query("xSGetTrustedDevices", fields="res devices { uuid alias name brand OSVersion status biometric timeStampLastAccess authorizationDate expirationDate }")
ACTIVITY = Query(
    "xSActV2",
    f"{_NUMINST}, panel: String, offset: Int!, numRows: Int!, timeFilter: TimeFilter!, "
    "singleActivityFilter: [Int], dateFrom: Datetime, dateTo: Datetime",
    f"{_NUMINST_ARG}, input: {{panel: $panel, offset: $offset, numRows: $numRows, "
    "timeFilter: $timeFilter, singleActivityFilter: $singleActivityFilter, dateFrom: $dateFrom, dateTo: $dateTo}",
    "res reg { idSignal time type signalType alias device deviceName myVerisureUser source img incidenceId }",
)
ACTIVITY_EXPORT = replace(
    ACTIVITY, fields="res reg { time alias device myVerisureUser source }", response_limit=1024 * 1024,
)
ACTIVITY_PHOTO = Query(
    "xSGetThumbnail", "numinst: String!, panel: String!, device: String, zoneId: String, idSignal: String",
    "numinst: $numinst, device: $device, panel: $panel, zoneId: $zoneId, idSignal: $idSignal",
    "idSignal deviceCode image", operation_name="mkGetThumbnail", response_limit=3 * 1024 * 1024,
)
ACTIVITY_DETECTIONS = Query(
    "xSGetDetectionMetadata", "numinst: String!, zoneId: String, idSignal: String",
    "numinst: $numinst, zoneId: $zoneId, idSignal: $idSignal",
    "res status idSignal zoneId images { results { level type bbox { coordinateX coordinateY width height } } }",
    operation_name="mkGetDetectionMetadata", response_limit=64 * 1024,
)
KEY_ACTIVITY = Query(
    "xSActV2",
    f"{_NUMINST}, panel: String, offset: Int, numRows: Int, timeFilter: TimeFilter!, "
    "singleActivityFilter: [Int], alias: String, lix: String",
    f"{_NUMINST_ARG}, input: {{panel: $panel, offset: $offset, numRows: $numRows, "
    "timeFilter: $timeFilter, singleActivityFilter: $singleActivityFilter, alias: $alias, lix: $lix}",
    "reg { idSignal time type signalType alias keyname }",
)
INBOX = Query(
    "xSGetNotificationsInbox", f"{_NUMINST}, input: GetNotificationsInboxInput",
    f"{_NUMINST_ARG}, input: $input",
    "res category pages notifications { notificationId title body creationDate unread }",
)
INBOX_COUNTS = Query("xSGetNotificationsNotifier", fields="res categories { category unread }")
INVOICE_LIST = Query(
    "xSInvoiceList", fields="res invoices { numInvoice contract date }", response_limit=256 * 1024,
)
INVOICE_DOCUMENT = Query(
    "xSInvoice", "numinst: String!, numInvoice: String!, contract: String!",
    "numinst: $numinst, numInvoice: $numInvoice, contract: $contract", "data",
    response_limit=PRIVATE_PDF_MAX_ENCODED + 65536,
)
VDOC_CONTRACT = Query(
    "xSGetVDocContract", fields="data", response_limit=PRIVATE_PDF_MAX_ENCODED + 65536,
    operation_name="GetVDocContract",
)
INCIDENT_HISTORY = Query("xSSmartNotificationsIncidenceList", fields="incidences { date incidenceNumber open }")
INCIDENT_DETAIL = Query(
    "xSSmartNotificationsIncidence", "numinst: String!, incidenceNumber: Int!",
    "numinst: $numinst, incidenceNumber: $incidenceNumber",
    "template incidenceNumber incidenceDate date mediaId type zone modeDev userName userDeviceType interfaceType eventId",
    response_limit=256 * 1024,
)
INCIDENT_OCCUPANCY_REPORT = Query(
    "xSSmartNotificationsIncidenceReport",
    "numinst: String!, incidenceNumber: Int!, eventType: String!, input: [SmartNotificationsIncidenceDescription!], "
    "labelsInput: SmartNotificationsReportLabels",
    "numinst: $numinst, incidenceNumber: $incidenceNumber, eventType: $eventType, "
    "incidencesDescription: $input, labels: $labelsInput", "data", mutation=True,
    response_limit=PRIVATE_PDF_MAX_ENCODED + 65536,
)
INCIDENT_THUMBNAILS = Query(
    "xSSmartNotificationsThumbnail", "mediaId: String!", "mediaId: $mediaId", "image type",
)
INCIDENT_THUMBNAIL_METADATA = Query(
    "xSSmartNotifThumbnailMetadata", "eventId: String!", "eventId: $eventId",
    "res status eventId images { results { level type bbox { coordinateX coordinateY width height } } }",
    operation_name="mkSmartNotifThumbnailMetadata", response_limit=64 * 1024,
)
CONTACT_STATES = Query("xSGetDSRDevicesInfo", fields="res devices { zoneId magneticState { value timestamp } }")
SMART_LOCK_STATUS = Query("xSGetLockCurrentMode", fields="res smartlockInfo { lockStatus deviceId statusTimestamp }")
_LOCK_SETTINGS_FIELDS = "features { holdBackLatchTime autolock { active timeout } }"
SMART_LOCK_SETTINGS = Query(
    "xSGetSmartlockConfig", "numinst: String!, panel: String!, deviceId: String, keytype: String, deviceType: String",
    "numinst: $numinst, panel: $panel, deviceId: $deviceId, keytype: $keytype, deviceType: $deviceType",
    f"res zoneId {_LOCK_SETTINGS_FIELDS}", response_limit=65536,
)
SMART_LOCK_REVIEW_SETTINGS = replace(
    SMART_LOCK_SETTINGS, fields="res zoneId features { holdBackLatchTime calibrationType autolock { active timeout } }",
)
DANALOCK_SETTINGS = Query(
    "xSGetDanalockConfig", "numinst: String!, panel: String!, deviceId: String!, deviceType: String!",
    "numinst: $numinst, panel: $panel, deviceId: $deviceId, deviceType: $deviceType",
    "res referenceId", response_limit=65536,
)
DANALOCK_SETTINGS_STATUS = Query(
    "xSGetDanalockConfigStatus", "numinst: String!, referenceId: String!, counter: Int!",
    "numinst: $numinst, referenceId: $referenceId, counter: $counter", f"res deviceNumber {_LOCK_SETTINGS_FIELDS}",
    response_limit=65536,
)
LOCK_AUTOLOCK_SETTINGS = Query("xSGetAutolockConfig", fields="active timeout", response_limit=65536)
SET_SMART_LOCK_ASSISTANT = Query(
    "xSEditSmartlockConfig", "numinst: String!, panel: String!, deviceId: String!, deviceType: String!, input: SmartlockConfigInput!",
    "numinst: $numinst, panel: $panel, deviceId: $deviceId, deviceType: $deviceType, input: $input",
    "res referenceId", mutation=True, response_limit=65536,
)
SET_SMART_LOCK_AUTOLOCK = Query(
    "xSEditSmartlockAutolock", "numinst: String!, panel: String!, autoLockActive: Boolean, autoLockTimeOut: String, "
    "holdBackLatchTime: Int, doorStatusCalibration: Int",
    "numinst: $numinst, panel: $panel, autoLockActive: $autoLockActive, autoLockTimeOut: $autoLockTimeOut, "
    "holdBackLatchTime: $holdBackLatchTime, doorStatusCalibration: $doorStatusCalibration",
    "res referenceId", mutation=True, response_limit=65536,
)
SMART_LOCK_ASSISTANT_STATUS = Query(
    "xSEditSmartlockAutolockStatus", "numinst: String!, referenceId: String!, counter: Int!",
    "numinst: $numinst, referenceId: $referenceId, counter: $counter", "res", response_limit=65536,
)
SENSOR_SUSPENSIONS = Query(
    "xSGetDeviceScheduler", "numinst: String!, panel: String!, device: String!",
    "numinst: $numinst, panel: $panel, device: $device",
    "res schList { device startDate startHour } active",
    operation_name="DeviceScheduler", response_limit=65536,
)
SYSTEM_INFORMATION = Query("xSGetSystemInformation", fields="res systemInfo { panelVersion panelType installationDate }")
DOORBELL_ROUTING = Query("xSGetDoorbellConfig", fields="res config { bindings { action } }")
SVK_SOUND = Query(
    "xSGetSVKConfig", "numinst: String!, zoneId: String!", "numinst: $numinst, zoneId: $zoneId",
    "res zoneId serialNumber beepsEntryExitFeedbackDb soundsDb voiceDb",
)
SET_SVK_SOUND = Query(
    "xSUpdateSVKConfig", "numinst: String!, zoneId: String!, input: XSUpdateSVKConfigInput!",
    "numinst: $numinst, zoneId: $zoneId, input: $input", "res referenceId", mutation=True,
)
SVK_SOUND_STATUS = Query(
    "xSUpdateSVKConfigStatus", "numinst: String!, referenceId: String!, counter: Int!",
    "numinst: $numinst, referenceId: $referenceId, counter: $counter",
)
CONECTAME_STATUS = Query("xSGetUnprotectedHomeConf", fields="status")
LAST_REMOTE_REVISION = Query(
    "xSGetLastRemoteRevision", "numinst: String!, instIBS: String!",
    "numinst: $numinst, instIBS: $instIBS", "res lastRemoteRevision { date }",
)
REMOTE_REVISION_REPORT = Query(
    "xSGetRemoteRevisionReport", "numinst: String!, uploadDate: String!",
    "numinst: $numinst, uploadDate: $uploadDate", "data",
)
SET_INBOX_READ_STATE = Query(
    "xSUpdateNotifications", "operation: OperationNotifEnum!, notifications: [String!]!",
    "operation: $operation, notifications: $notifications", mutation=True,
)
CODEWORDS = Query("xSCodeWords", fields="securitas customer coercion wordsKO")
SET_CODEWORD = Query(
    "xSUpdateCodeWords", "numinst: String!, input: CodeWordsInput!",
    "numinst: $numinst, input: $input", mutation=True,
)
_PIN_USER = "idUser role alias hasPin appAccess tag { lixCu } keyFob { lixCu } ngsTag { lixCu } ngsSticker { lixCu }"
_PIN_HARDWARE = "alias color lixCu physicalTechnology security mechanics"
PIN_USERS = Query("xSUsers", "numinst: String!, panel: String!",
                  "numinst: $numinst, panel: $panel", _PIN_USER)
LEGACY_PIN_USERS = Query(
    "xSUsers", "numinst: String!, panel: String!", "numinst: $numinst, panel: $panel",
    "idUser role alias login email phone pushNotifications emailNotifications tracking "
    "armModesPermissions { id armModes { id userPermissions { leaveState enterState } } } "
    f"tag {{ {_PIN_HARDWARE} }} ngsTag {{ {_PIN_HARDWARE} }} ngsSticker {{ {_PIN_HARDWARE} }} "
    "keyFob { alias color lixCu } hasPin appAccess periods { day from to }",
)
SET_USER_PIN = Query(
    "xSUpdateUserDevices", "numinst: String!, userId: String!, input: UserDevicesInput!",
    "numinst: $numinst, userId: $userId, input: $input", "res msg referenceId", True,
)
SET_LEGACY_USER_PIN = Query(
    "xSEditUser", "numinst: String!, panel: String!, input: UserInput!, dataToUpdate: [String], alias: String, userToOperate: String",
    "numinst: $numinst, panel: $panel, input: $input, dataToUpdate: $dataToUpdate, alias: $alias, userToOperate: $userToOperate",
    "res msg referenceId", True,
)
USER_PIN_STATUS = Query(
    "xSUpdateUserDevicesStatus", "referenceId: String!", "referenceId: $referenceId", "res msg",
)
LEGACY_USER_PIN_STATUS = Query(
    "xSEditUserStatus", "referenceId: String!, counter: Int!",
    "referenceId: $referenceId, counter: $counter", "res msg",
)
_PANEL = f"{_NUMINST}, panel: String!"
_PANEL_ARG = f"{_NUMINST_ARG}, panel: $panel"
_USER = f"{_NUMINST}, user: String!"
_USER_ARG = f"{_NUMINST_ARG}, user: $user"
_USER_PANEL = f"{_USER}, panel: String!"
_USER_PANEL_ARG = f"{_USER_ARG}, panel: $panel"
_CODE = f"{_PANEL}, code: String!"
_CODE_ARG = f"{_PANEL_ARG}, code: $code"


def _status(root: str, *, panel: bool = False, user: bool = False,
            fields: str = "res", optional_counter: bool = False) -> Query:
    declarations = _USER_PANEL if user else _PANEL if panel else _NUMINST
    arguments = _USER_PANEL_ARG if user else _PANEL_ARG if panel else _NUMINST_ARG
    counter = "Int" if optional_counter else "Int!"
    return Query(
        root, f"{declarations}, referenceId: String!, counter: {counter}",
        f"{arguments}, referenceId: $referenceId, counter: $counter", fields,
    )


RENAME = Query(
    "xSUpdateDevice", f"{_PANEL}, device: String!, type: String!, alias: String!",
    f"{_PANEL_ARG}, input: {{device: $device, panel: $panel, type: $type, alias: $alias}}",
    "res referenceId", True,
)
RENAME_STATUS = _status("xSUpdateDeviceStatus")
DEVICE_ALIAS_INVENTORY = Query(
    "xSDeviceList", _PANEL, _PANEL_ARG, "res devices { id code name type idService }", response_limit=128 * 1024,
)
SMART_LOCK_ROSTER = replace(DEVICE_ALIAS_INVENTORY, fields="res devices { id code type idService }", response_limit=65536)
READER_QUICK_LOCKING = Query(
    "xSDeviceList", f"{_PANEL}, filterByType: String", f"{_PANEL_ARG}, filterByType: $filterByType",
    "res devices { id code type idService config { flags { quickLocking } } }", response_limit=64 * 1024,
)
SET_READER_QUICK_LOCKING = Query(
    "xSUpdMokSetting", "numinst: String!, input: [UpdateMokSettingInput!]",
    "numinst: $numinst, input: $input", "res referenceId", mutation=True, response_limit=64 * 1024,
)
READER_QUICK_LOCKING_STATUS = Query(
    "xSUpdMokSettingStatus", "numinst: String!, referenceId: String!, counter: Int!",
    "numinst: $numinst, referenceId: $referenceId, counter: $counter", "res status", response_limit=64 * 1024,
)
SENSOR_MODES = Query("xSGetDeviceProgram", _CODE, _CODE_ARG, "res referenceId")
SENSOR_MODES_STATUS = _status("xSGetDeviceProgramStatus", panel=True, fields="res armModes")
SET_SENSOR_MODES = Query(
    "xSUpdateDeviceProgram", f"{_CODE}, armModes: [String!]!",
    f"{_CODE_ARG}, armModes: $armModes", "res referenceId", True,
)
SET_SENSOR_MODES_STATUS = _status("xSUpdateDeviceProgramStatus", panel=True, fields="res armModes")
SET_CHIME = Query(
    "xSUpdateChime", f"{_PANEL}, device: String!, action: ChimeAction!",
    f"{_PANEL_ARG}, device: $device, action: $action", "res referenceId", True,
)
SET_CHIME_STATUS = _status("xSUpdateChimeStatus", panel=True)
LEGACY_DELAYS = Query("xSGetPanelConfig", _USER_PANEL, _USER_PANEL_ARG, "res referenceId")
LEGACY_DELAYS_STATUS = _status(
    "xSGetPanelConfigStatus", user=True,
    fields="res alarmModes { entryTimeF exitTimeF entryTimeP exitTimeP }",
)
SET_LEGACY_DELAYS = Query(
    "xSUpdatePanelConfig",
    f"{_PANEL}, delayEnter: Int!, delayExit: Int!, delayEnterPartial: Int, delayExitPartial: Int",
    f"{_PANEL_ARG}, delayEnter: $delayEnter, delayExit: $delayExit, "
    "delayEnterPartial: $delayEnterPartial, delayExitPartial: $delayExitPartial",
    "res referenceId", True,
)
SET_LEGACY_DELAYS_STATUS = _status("xSUpdatePanelConfigStatus", optional_counter=True)
PARTITION_DELAYS = Query(
    "xSGetAlarmPartitions", _USER, _USER_ARG,
    "res alarmPartitions { id name armModes { id label entryTime exitTime } }",
)
SET_PARTITION_DELAYS = Query(
    "xSUpdateAlarmPartitions", f"{_NUMINST}, input: AlarmPartitionsUpdateInput!",
    f"{_NUMINST_ARG}, input: $input", "res referenceId", True,
)
SET_PARTITION_DELAYS_STATUS = _status("xSUpdateAlarmPartitionsStatus")
WIFI_CONFIG = Query("xSGetConnectionConfig", fields="res wifi { ssid }")
LEGACY_WIFI_CONFIG = Query("xSGetWifiConnectionFast", fields="res referenceId", mutation=True)
LEGACY_WIFI_CONFIG_STATUS = _status("xSGetWifiConnectionFastStatus", fields="res wifi { ssid }")
_WIFI_SIGNAL_LIMIT = 64 * 1024
WIFI_SIGNAL_LEGACY = Query("xSWifiFastStrength", fields="res referenceId", mutation=True, response_limit=_WIFI_SIGNAL_LIMIT)
WIFI_SIGNAL_LEGACY_STATUS = replace(
    _status("xSWifiFastStrengthStatus", fields="res status connectedToRouter"), response_limit=_WIFI_SIGNAL_LIMIT,
)
WIFI_SIGNAL_CU = Query("xSWifiCuStrength", fields="res referenceId", mutation=True, response_limit=_WIFI_SIGNAL_LIMIT)
WIFI_SIGNAL_CU_STATUS = replace(_status("xSWifiCuStrengthStatus", fields="res status"), response_limit=_WIFI_SIGNAL_LIMIT)
_WIFI_INPUT = f"{_NUMINST}, input: UpdateWifiConnectionInput!"
_WIFI_INPUT_ARG = f"{_NUMINST_ARG}, input: $input"
SET_WIFI_CU = Query("xSUpdateWifiCuConnection", _WIFI_INPUT, _WIFI_INPUT_ARG, "res referenceId", True)
SET_WIFI_CU_STATUS = _status("xSUpdateWifiCuConnectionStatus")
SET_WIFI_LEGACY = Query("xSUpdateWifiFastConnection", _WIFI_INPUT, _WIFI_INPUT_ARG, "res referenceId", True)
SET_WIFI_LEGACY_STATUS = _status("xSUpdateWifiFastConnectionStatus")
_KEY_FIELDS = "alias keyType activate controlled"
_KEY_DETAIL_FIELDS = f"{_KEY_FIELDS} lix lixCu armType serialNumber workOrder sendEmail sendPush user {{ idUser }}"
_USER_MODE_PERMISSIONS = "armModesPermissions { id armModes { id userPermissions { leaveState enterState } } }"
KEYS = Query("xSKeys", _PANEL, _PANEL_ARG, f"keysList {{ {_KEY_FIELDS} }}")
INSTALLATION_USERS = Query(
    "xSUsers", _PANEL, _PANEL_ARG,
    f"alias role appAccess hasPin {_USER_MODE_PERMISSIONS}",
)
PRIVATE_INSTALLATION_USERS = replace(INSTALLATION_USERS, response_limit=256 * 1024)
LEGACY_INSTALLATION_USERS = Query(
    "xSSecondUsers", "numinst: String", _NUMINST_ARG, "res users { login installations { numinst } }",
)
KEY_ASSIGNMENT_USERS = Query("xSUsers", _PANEL, _PANEL_ARG, f"{_PIN_USER} {_USER_MODE_PERMISSIONS}")
KEY_DETAILS = Query("xSKeys", _PANEL, _PANEL_ARG, f"keysList {{ {_KEY_DETAIL_FIELDS} }}")
KEY_ACTIVATION_DETAILS = Query("xSKeys", _PANEL, _PANEL_ARG, f"keysList {{ {_KEY_DETAIL_FIELDS} lostKey }}")
KEY_ACTIVITY_DETAILS = Query("xSKeys", _PANEL, _PANEL_ARG, f"keysList {{ {_KEY_FIELDS} lix lixCu workOrder serialNumber lostKey }}")
RENAME_KEY = Query(
    "xSUpdateKey", f"{_PANEL}, input: KeyUpdateInput!", f"{_PANEL_ARG}, input: $input", "res referenceId", True,
)
RENAME_KEY_STATUS = Query(
    "xSKeyupdStatus", f"{_PANEL}, referenceId: String!, counter: Int!, input: KeyUpdStatusInput!",
    f"{_PANEL_ARG}, referenceId: $referenceId, counter: $counter, input: $input",
)
SEND_KEY_RENAME_SMS = Query(
    "xSSendOtp", "recordId: Int!, otpHash: String!", "recordId: $recordId, otpHash: $otpHash", "res msg", True,
)
SEND_CONTRACT_SMS = replace(SEND_KEY_RENAME_SMS, response_limit=64 * 1024, operation_name="mkSendOTP")
KEY_TRACKING_UPDATE = Query(
    "xSUpdateKeyTrackingStatus", f"{_NUMINST}, input: KeyUpdateTrackingStatusInput!",
    f"{_NUMINST_ARG}, input: $input", "res", True,
)
MAINTENANCE = Query("xSListAppointment", fields="res maintenances { id date slot duration type suspended }")
MAINTENANCE_HISTORY = Query("xSGetMaintenanceHistory", fields="res maintenances { date callType }")
PRIVATE_MAINTENANCE_HISTORY = Query(
    "xSGetMaintenanceHistory", fields="res maintenances { maintenanceIndex date description technician }",
    response_limit=512 * 1024,
)
_APPOINTMENT = f"{_NUMINST}, maintenanceId: String!"
_APPOINTMENT_ARG = f"{_NUMINST_ARG}, maintenanceId: $maintenanceId"
MAINTENANCE_SLOTS = Query(
    "xSAppointmentCapacity", f"{_APPOINTMENT}, dateFrom: Datetime!",
    f"{_APPOINTMENT_ARG}, dateFrom: $dateFrom",
    "res maintenance { highPrio { date slot } lowPrio { date slot } }",
)
SCHEDULE_MAINTENANCE = Query(
    "xSScheduleAppointment", f"{_APPOINTMENT}, date: Datetime!, slot: String!",
    f"{_APPOINTMENT_ARG}, date: $date, slot: $slot, isFlexible: false", mutation=True,
)
CANCEL_MAINTENANCE = Query(
    "xSCancelAppointment", f"{_APPOINTMENT}, reason: String!",
    f"{_APPOINTMENT_ARG}, reason: $reason", mutation=True,
)
COMFORT = Query("xSComfort", fields=(
    "res devices { alias zone status { temperature humidity airQualityCode } } "
    "forecast { currentHum currentTemp forecastCode forecastedDays { date forecastCode maxTemp minTemp } }"
))
PRIVATE_COMFORT = Query("xSComfort", fields=(
    "res devices { alias zone status { temperature humidity } } "
    "forecast { currentHum currentTemp forecastedDays { date maxTemp minTemp } }"
), response_limit=256 * 1024)
COMFORT_THRESHOLD_TARGETS = Query("xSComfort", fields="res devices { zone }", response_limit=128 * 1024)
COMFORT_THRESHOLDS = Query(
    "xSComfortConfig", f"{_NUMINST}, zone: String!",
    f"{_NUMINST_ARG}, zone: $zone",
    "res config { zone temperature { min max } humidity { min max } }",
)
SET_COMFORT_THRESHOLDS = Query(
    "xSUpdateConfortDeviceConfig", f"{_NUMINST}, deviceConfig: XSConfortDeviceConfigInput!",
    f"{_NUMINST_ARG}, deviceConfig: $deviceConfig", "res", True,
)
PRIVATE_COMFORT_THRESHOLDS = replace(COMFORT_THRESHOLDS, response_limit=64 * 1024)
PRIVATE_SET_COMFORT_THRESHOLDS = replace(SET_COMFORT_THRESHOLDS, response_limit=64 * 1024)
BATTERIES = Query(
    "xSDiyList", _PANEL, _PANEL_ARG,
    "res DIYList { idMant alias name state remainingDays mediaType steps { pos advice text } } "
    "noDigitalDIYList { idMant }",
)
BATTERY_OVERVIEW = Query(
    "xSDiyList", _PANEL, _PANEL_ARG,
    "res DIYList { idMant alias name state remainingDays } noDigitalDIYList { idMant }",
)
BATTERY_DELIVERY = Query(
    "xSDiyGetBatteriesTracking", "maintenanceId: String!", "maintenanceId: $maintenanceId",
    "res maintenanceId deliveryDeadlineDate courierCompany",
)
BATTERY_DELIVERY_HISTORY = Query(
    "xSDiyGetBatteriesTrackingDetails", "maintenanceId: String!", "maintenanceId: $maintenanceId",
    "tracking { date status incident }",
)
ROUTINES = Query(
    "xSSmartRoutines", fields=(
        "res scheduledTasks { smartRoutineType schedulerType active "
        "schedulerInfo { description startDate endDate time repeat prenotification days active alarmType action } "
        "reminderInfo { description startDate endDate time repeat prenotification days active action } }"
    ),
)
SMART_ROUTINE_GROUPS = Query(
    "xSSmartRoutines", fields=(
        "res scheduledTasks { smartRoutineId smartRoutineType schedulerType active "
        "schedulerInfo { idSch description startDate endDate time repeat prenotification days active alarmType action zones userId partialArmId } "
        "reminderInfo { idSch description startDate endDate time repeat prenotification days active action partialArmId } } "
        "additionalInfo { legal }"
    ),
)
ACTIVATE_SMART_ROUTINE = Query(
    "xSUpdateStateSmartRoutine", f"{_NUMINST}, smartRoutineId: Int!",
    f"{_NUMINST_ARG}, smartRoutineId: $smartRoutineId", "res msg referenceId", True,
)
_WEEKLY_FIELDS = "description action startDate endDate time repeat prenotification days active onFly cancel postpone postponeTime"
_SCHEDULE_FIELDS = f"scheduleList {{ {_WEEKLY_FIELDS} }}"
LEGACY_ROUTINES = Query("xSScheduler", fields=f"{_SCHEDULE_FIELDS} legal notifOnlyKo")
LEGACY_PROGRAMS = Query("xSScheduler", fields=f"scheduleList {{ idSch {_WEEKLY_FIELDS} }} legal notifOnlyKo")
_CAMERA_FLAGS = "config { name enabled }"
CONNECTED_CAMERA_INVENTORY = Query(
    "xSGetAllCameras", f"{_NUMINST}, user: String!, lang: String!, userCameraTypes: [String]",
    f"{_NUMINST_ARG}, user: $user, lang: $lang, userCameraTypes: $userCameraTypes",
    "res "
    f"cameras {{ brand model alias serial {_CAMERA_FLAGS} }} "
    f"pir {{ type deviceId alias {_CAMERA_FLAGS} }} "
    f"vc4 {{ type serial alias {_CAMERA_FLAGS} }} "
    f"verisure {{ type serial alias {_CAMERA_FLAGS} }} "
    f"arlo {{ catalog {{ brand model alias serial {_CAMERA_FLAGS} }} custom {{ brand model alias serial {_CAMERA_FLAGS} }} }}",
)
INSTALLATION_ALIAS = Query("xSGetInstallationFullData", fields="res fullData { installationNumber alias }")
SET_INSTALLATION_ALIAS = Query(
    "xSUpdateInstallationAlias", f"{_NUMINST}, alias: String!", f"{_NUMINST_ARG}, alias: $alias", mutation=True,
)
CONTACT_COMMUNICATIONS = Query(
    "xSGetSrvCommData", fields="res data { lang emailProcessStatus phoneProcessStatus } languages { id desc }",
)
SET_CONTACT_LANGUAGE = Query(
    "xSUpdateInstallationContactLanguage", f"{_NUMINST}, language: String!",
    f"{_NUMINST_ARG}, language: $language", mutation=True,
)
ACTION_PLAN_OVERVIEW = Query(
    "xSPlans", fields="plans { id vacationPlan { activated startDate endDate startTime endTime } }",
)
LONG_TERM_SCHEDULE = Query(
    "xSLongTermSchedule", fields="res schedule { id startDate endDate startHour endHour interior exterior }",
)
_PROGRAM_TIMING = "actionSch: String!, startDate: Datetime!, endDate: Datetime, timeSch: Time!, descSch: String!, daysSch: String!"
_PROGRAM_INPUT = ("{actionSch: $actionSch, startDate: $startDate, repeat: true, endDate: $endDate, "
                  "prenotification: true, timeSch: $timeSch, descSch: $descSch, daysSch: $daysSch}")
CREATE_LEGACY_PROGRAM = Query(
    "xSAddScheduler", f"{_NUMINST}, {_PROGRAM_TIMING}", f"{_NUMINST_ARG}, input: {_PROGRAM_INPUT}", "res msg referenceId", True,
)
UPDATE_LEGACY_PROGRAM = Query(
    "xSUpdateScheduler", f"{_NUMINST}, active: Boolean!, idSch: String!, {_PROGRAM_TIMING}",
    f"{_NUMINST_ARG}, idSch: $idSch, active: $active, input: {_PROGRAM_INPUT}",
    "res msg referenceId", True,
)
DELETE_LEGACY_PROGRAM = Query(
    "xSDeleteScheduler", f"{_NUMINST}, idSch: String!, actionSch: String!",
    f"{_NUMINST_ARG}, idSch: $idSch, actionSch: $actionSch", "res msg", True,
)
LEGACY_PROGRAM_STATUS = Query(
    "xSGetSchedulerConfigurationStatus", f"{_NUMINST}, referenceId: String!, counter: Int!",
    f"{_NUMINST_ARG}, referenceId: $referenceId, counter: $counter", "res msg",
)
ROUTINE_NOTIFICATIONS = Query("xSScheduler", fields="notifOnlyKo")
SET_ROUTINE_NOTIFICATIONS = Query(
    "xSNotifyScheduler", f"{_NUMINST}, notify: Boolean!", f"{_NUMINST_ARG}, notify: $notify",
    mutation=True,
)
REMINDERS = Query("xSProtectMe", fields=f"{_SCHEDULE_FIELDS} legal")
REMINDER_DETAILS = Query(
    "xSProtectMe", fields="legal scheduleList { idSch description action startDate endDate time "
    "repeat prenotification days active onFly cancel postpone postponeTime }",
)
UPDATE_REMINDER = Query(
    "xSUpdateProtectMe",
    f"{_NUMINST}, active: Boolean!, idSch: String!, actionSch: ProtectMeTask!, startDate: Datetime!, "
    "endDate: Datetime, timeSch: Time!, descSch: String!, daysSch: String!",
    f"{_NUMINST_ARG}, idSch: $idSch, active: $active, input: {{actionSch: $actionSch, startDate: $startDate, "
    "repeat: true, endDate: $endDate, prenotification: false, timeSch: $timeSch, descSch: $descSch, daysSch: $daysSch}",
    mutation=True,
)
CREATE_REMINDER = Query(
    "xSAddProtectMe",
    f"{_NUMINST}, actionSch: ProtectMeTask!, startDate: Datetime!, endDate: Datetime, "
    "timeSch: Time!, descSch: String!, daysSch: String!",
    f"{_NUMINST_ARG}, input: {{actionSch: $actionSch, startDate: $startDate, repeat: true, endDate: $endDate, "
    "prenotification: false, timeSch: $timeSch, descSch: $descSch, daysSch: $daysSch}",
    "res msg",
    True,
)
DELETE_REMINDER = Query(
    "xSDeleteProtectMe", f"{_NUMINST}, idSch: String!", f"{_NUMINST_ARG}, idSch: $idSch", "res msg", True,
)
DOOR_LOCK_SCHEDULES = Query("xSDoorlockScheduler", fields=_SCHEDULE_FIELDS)
