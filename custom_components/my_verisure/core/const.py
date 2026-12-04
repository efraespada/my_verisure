"""Constants for the My Verisure integration."""

import logging

DOMAIN = "my_verisure"

LOGGER = logging.getLogger(__package__)

# Configuration keys
CONF_USER = "user"
CONF_PASSWORD = "password"
CONF_INSTALLATION_ID = "installation_id"
CONF_PHONE_ID = "phone_id"
CONF_OTP_CODE = "otp_code"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL = "auto_arm_perimeter_with_internal"
CONF_DEV_MODE = "dev_mode"
CONF_PUSH_ENABLED = "push_enabled"
CONF_NOTIFICATION_OBSERVATION = "notification_observation"
CONF_PUSH_STATE_REFRESH = "push_state_refresh"
CONF_EXTERNAL_PHOTO_UPDATES = "external_photo_updates"
CONF_ADVANCED_EVENT_BUS = "advanced_event_bus"
CONF_MANAGEMENT_ENABLED = "management_enabled"
CONF_AUTOMATION_ACTIONS = "automation_actions"

# Default values
DEFAULT_SCAN_INTERVAL = 10  # minutes

# Entity configuration
ENTITY_NAMES = {
    "alarm_control_panel": "My Verisure",
    "sensor_alarm_status": "General Alarm Status",
    "sensor_active_alarms": "Active Alarms",
    "sensor_panel_state": "Panel State",
    "sensor_last_updated": "Last Updated",
    "binary_sensor_internal_day": "Internal Day Alarm",
    "binary_sensor_internal_night": "Internal Night Alarm",
    "binary_sensor_internal_total": "Internal Total Alarm",
    "binary_sensor_external": "External Alarm",
}


# Device configuration
DEVICE_INFO = {
    "manufacturer": "Verisure",
    "model": "Alarm System",
    "sw_version": "1.1.0",
    "configuration_url": "https://github.com/efraespada/my_verisure",
}

# API endpoints
VERISURE_GRAPHQL_URL = "https://customers.securitasdirect.es/owa-api/graphql"

# File names
COORDINATOR_DATA_FILE = "coordinator_data.json"
