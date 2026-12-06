"""Constants for Enki integration."""
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

# This is the internal name of the integration, it should also match the directory
# name for the integration.
GITHUB_REPO = "https://github.com/StephaneBranly/ha-enki"
DOMAIN = "enki"
NAME = "Enki"

DEFAULT_SCAN_INTERVAL = 60

ENKI_OIDC_URL = "https://keycloak-prod.iot.leroymerlin.fr/realms/enki/protocol/openid-connect/token"
ENKI_URL = "https://enki.api.devportal.adeo.cloud"
ENKI_REFERENTIEL_API_KEY = "3uk9rlaIUgBsz1tEPV7GQMhhGfRwPFJY"

class ENKI_ENDPOINT:
    path: str = None
    x_api_key: str = None

class ENKI_CAPABILITY(ENKI_ENDPOINT):
    name: str = None
    api_name: str = None
    method: str = None
    coverage: int = 100


### HOME

class ENKI_HOMES_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-home-prod/v1/homes'
    x_api_key = "FULsxyI3x1f7MtLVOsP6V1DeAPmBQJCB"

class ENKI_HOMES_LIST(ENKI_CAPABILITY, ENKI_HOMES_ENDPOINT):
    _ = None

### BFF
class ENKI_BFF_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-mobile-bff-prod/v1/dashboard/homes/<home_id>?hasGroups=true'
    x_api_key = "Bco7qBHRHOQiSVcEHdgS0rijpebMBwkB"

class ENKI_BFF_ITEMS(ENKI_CAPABILITY, ENKI_BFF_ENDPOINT):
    _ = None

### NODE

class ENKI_NODE_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-node-agg-prod/v1/nodes/<node_id>'
    x_api_key = 'UBb0Kv6xXpG6bOvD8VZ9A63uxqQ4G1A3'

class ENKI_NODE_CAPABILITY(ENKI_CAPABILITY, ENKI_NODE_ENDPOINT):
    _ = None


### SCENARIOS

class ENKI_SCENARIO_LIST_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-scenario-prod/v1/scenarios?homeId=<home_id>'
    x_api_key = "PCnbndkIqlfXwXGhFkqSWWMn4HcWza9J"

class ENKI_SCENARIO_LIST_CAPABILITY(ENKI_CAPABILITY, ENKI_SCENARIO_LIST_ENDPOINT):
    _ = None

class ENKI_SCENARIO_ACTIVATE_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-scenario-prod/v1/scenarios/<node_id>/activate'
    x_api_key = "PCnbndkIqlfXwXGhFkqSWWMn4HcWza9J"

class ENKI_SCENARIO_ACTIVATE_CAPABILITY(ENKI_CAPABILITY, ENKI_SCENARIO_ACTIVATE_ENDPOINT):
    method = 'POST'


### LIGHTS
class ENKI_LIGHTS_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-lighting-prod/v1/lighting/<node_id>/<capability>'
    x_api_key = "3OVsNulRsUXfr7Hze54OHx8l6qDu2UcE"

class ENKI_CHANGE_LIGHT_STATE(ENKI_CAPABILITY, ENKI_LIGHTS_ENDPOINT):
    name = 'change_light_state'

class ENKI_CHECK_LIGHT_STATE(ENKI_CAPABILITY, ENKI_LIGHTS_ENDPOINT):
    name = 'check_light_state'

### TEMPERATURE HUMIDTY

class ENKI_TEMPERATURE_HUMIDITY_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-temperature-humidity-sensor-prod/v1/sensors/<node_id>/<capability>'
    x_api_key = "V6mMQHQAGNNVwjhuBXlVhQNYzZOxARJ3"

class ENKI_CHECK_CURRENT_TEMPERATURE(ENKI_CAPABILITY, ENKI_TEMPERATURE_HUMIDITY_ENDPOINT):
    name = 'check_current_temperature'

class ENKI_CHECK_CURRENT_HUMIDITY(ENKI_CAPABILITY, ENKI_TEMPERATURE_HUMIDITY_ENDPOINT):
    name = 'check_current_humidity'

### AIRFLOW

class ENKI_AIRFLOW_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-airflow-prod/v1/airflow/<node_id>/<capability>"
    x_api_key = "hder4GeBrdbzQlV2R22dm2a9pbfTTHPj"

class ENKI_CHECK_FAN_SPEED(ENKI_CAPABILITY, ENKI_AIRFLOW_ENDPOINT):
    name = 'check_fan_speed'

class ENKI_CHECK_FAN_ROTATION_DIRECTION(ENKI_CAPABILITY, ENKI_AIRFLOW_ENDPOINT):
    name = 'check_fan_rotation_direction'

class ENKI_CHECK_AIRFLOW_MODE(ENKI_CAPABILITY, ENKI_AIRFLOW_ENDPOINT):
    name = 'check_airflow_mode'

class ENKI_CHANGE_FAN_SPEED(ENKI_CAPABILITY, ENKI_AIRFLOW_ENDPOINT):
    name = 'change_fan_speed'

class ENKI_CHANGE_FAN_ROTATION_DIRECTION(ENKI_CAPABILITY, ENKI_AIRFLOW_ENDPOINT):
    name = 'change_fan_rotation_direction'

class ENKI_CHANGE_AIRFLOW_MODE(ENKI_CAPABILITY, ENKI_AIRFLOW_ENDPOINT):
    name = 'change_airflow_mode'

### POWER

class ENKI_POWER_ENDPOINT(ENKI_ENDPOINT):
    path = '/api-enki-power-prod/v1/power/<node_id>/<capability>'
    x_api_key = 'DZ9MSuTT7sQxJWxxkBokAGvIt57qVl9N'

class ENKI_SWITCH_ELECTRICAL_POWER(ENKI_CAPABILITY, ENKI_POWER_ENDPOINT):
    name = 'switch_electrical_power'

class ENKI_CHECK_ELECTRICAL_POWER(ENKI_CAPABILITY, ENKI_POWER_ENDPOINT):
    name = 'check_electrical_power'

### BATTERY HEALTH

class ENKI_BATTERY_HEALTH_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-battery-health-prod/v1/sensors/<node_id>/<capability>"
    x_api_key = "WcydJ76nQUo8AiwkV05kn3kiNyM31b3M"

class ENKI_CHECK_BATTERY_HEALTH(ENKI_CAPABILITY, ENKI_BATTERY_HEALTH_ENDPOINT):
    name = 'check_battery_health'

### PRESENCE DETECTOR

class ENKI_PRESENCE_DETECTOR_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-presence-detector-prod/v1/sensors/<node_id>/<capability>"
    x_api_key = "bHEwVewJI2aNUiDX6KXt9ErzazfkarYp"

class ENKI_CHECK_MOTION_DETECTION(ENKI_CAPABILITY, ENKI_PRESENCE_DETECTOR_ENDPOINT):
    name = "check_motion_detection"

class ENKI_CHECK_MOTION_DETECTOR_STATE(ENKI_CAPABILITY, ENKI_PRESENCE_DETECTOR_ENDPOINT):
    name = "check_motion_detector_state"


### CONTACT SENSOR

class ENKI_CONTACT_SENSOR_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-contact-sensor-prod/v1/sensors/<node_id>/<capability>"
    x_api_key = "B2K2xlXnpVGEPylKq0Xn79LRuBG60w30"

class ENKI_CHECK_CONTACT_SENSOR_STATE(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = "check_contact_sensor_state"

class ENKI_CHECK_VIBRATION_DETECTION(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = "check_vibration_detection"

# class ENKI_CHECK_VIBRATION_DETECTOR_STATE(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
#     name = "check_vibration_detector_state"

class ENKI_CHECK_VIBRATION_DETECTION_ACTIVATION(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = 'check_vibration_detection_activation'

class ENKI_ACTIVATE_VIBRATION_DETECTION(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = 'activate_vibration_detection'

class ENKI_CHECK_CONTACT_DETECTION_ACTIVATION(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = 'check_contact_detection_activation'

class ENKI_ACTIVATE_CONTACT_DETECTION(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = 'activate_contact_detection'

class ENKI_CHECK_VIBRATION_SENSIBILITY_LEVEL(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = 'check_vibration_sensibility_level'

class ENKI_CHANGE_VIBRATION_SENSIBILITY_LEVEL(ENKI_CAPABILITY, ENKI_CONTACT_SENSOR_ENDPOINT):
    name = 'change_vibration_sensibility_level'


### SIREN

class ENKI_SIREN_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-siren-prod/v1/siren/<node_id>/<capability>"
    x_api_key = "9jDuso0Im0tTAvj6Ecf0B1HWENeOykZa"

class ENKI_CHECK_SIREN_GLOBAL_STATUS(ENKI_CAPABILITY, ENKI_SIREN_ENDPOINT):
    name = 'check_siren_global_state'

class ENKI_SWITCH_SIREN_STATUS(ENKI_CAPABILITY, ENKI_SIREN_ENDPOINT):
    name = 'switch_siren_status'

### ROLLER SHUTTER (access & motorizations)

# Family reverse-engineered from Enki APK 2.25.1: base path
# /api-enki-rolling-prod/v1/shutter/<node_id>/<capability>. The legacy slug
# api-enki-access-and-motorizations-prod maps to this same service.
class ENKI_ROLLING_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-rolling-prod/v1/shutter/<node_id>/<capability>"
    x_api_key = "QegWuQR3zSKLlJZ2OITv94vjtSaaPkDp"

# check-roller-shutter-state returns lastReportedValue as a dict:
# {"shutterPosition": 0-100, "shutterOpening": "OPEN"|"CLOSED"|null, "shutterModeEnum": "NORMAL"|"INVERTED"}
class ENKI_CHECK_ROLLER_SHUTTER_STATE(ENKI_CAPABILITY, ENKI_ROLLING_ENDPOINT):
    name = 'check_roller_shutter_state'

class ENKI_CHANGE_SHUTTER_POSITION(ENKI_CAPABILITY, ENKI_ROLLING_ENDPOINT):
    name = 'change_shutter_position'

# Stop takes no body; get_method() maps it to POST via the 'change' substring.
class ENKI_STOP_CHANGE_SHUTTER_POSITION(ENKI_CAPABILITY, ENKI_ROLLING_ENDPOINT):
    name = 'stop_change_shutter_position'

class ENKI_CHANGE_ROLLER_SHUTTER_MODE(ENKI_CAPABILITY, ENKI_ROLLING_ENDPOINT):
    name = 'change_roller_shutter_mode'


### WATER

class ENKI_WATER_SENSOR_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-water-leak-detector-prod/v1/detectors/<node_id>/<capability>"
    x_api_key = "TZckkGN2S5wHuImS8BSdJ9dfuTfDxgHi"

class ENKI_CHECK_WATER_SENSOR_STATE(ENKI_CAPABILITY, ENKI_WATER_SENSOR_ENDPOINT):
    name = 'check_water_sensor_state'


### ALARM

class ENKI_ALARM_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-home-security-prod/v1/security?homeId=<home_id>"
    x_api_key = "zhy6g1QFDd9OaeLm50eX7f5FVK9kg7Sm"

class ENKI_GET_ALARM_STATUS(ENKI_CAPABILITY, ENKI_ALARM_ENDPOINT):
    _ = None

class ENKI_ALARM_CHANGE_ENDPOINT(ENKI_ALARM_ENDPOINT):
    path = "/api-enki-home-security-prod/v1/security/<node_id>/homes/<home_id>/<capability>"
   

class ENKI_CHANGE_ALARM_HOME(ENKI_CAPABILITY, ENKI_ALARM_CHANGE_ENDPOINT):
    method = 'PATCH'
    name = 'currentMode'

### HEATING (radiators, pilot wire)

class ENKI_THERMOSTAT_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-thermostat-prod/v1/heating/<node_id>/<capability>"
    x_api_key = "2t3Qtt6jSI98PQc89kIlvDo7maleKL8l"

class ENKI_CHECK_THERMOSTAT_TARGET_TEMPERATURE(ENKI_CAPABILITY, ENKI_THERMOSTAT_ENDPOINT):
    name = 'check_thermostat_target_temperature'

class ENKI_CHECK_THERMOSTAT_RUNNING_STATE(ENKI_CAPABILITY, ENKI_THERMOSTAT_ENDPOINT):
    name = 'check_thermostat_running_state'

class ENKI_CHECK_PILOT_WIRE_STATE(ENKI_CAPABILITY, ENKI_THERMOSTAT_ENDPOINT):
    name = 'check_pilot_wire_state'

class ENKI_SWITCH_PILOT_WIRE_MODE(ENKI_CAPABILITY, ENKI_THERMOSTAT_ENDPOINT):
    name = 'switch_pilot_wire_mode'

# A radiator runs one heating-controller "policy": MANUAL, FROST_PROTECTION,
# INDIVIDUAL_SCHEDULE or COLLECTIVE_SCHEDULE. These have no capability name, so
# refresh_node reads them explicitly for heaters.
class ENKI_HEATING_POLICIES_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-heating-controller-prod/v1/nodes/<node_id>/policies"
    x_api_key = "S7oIs0Jxp53KSgZS9rhiJWWj38FJo9hq"

class ENKI_GET_HEATING_POLICIES(ENKI_CAPABILITY, ENKI_HEATING_POLICIES_ENDPOINT):
    _ = None

class ENKI_SET_HEATING_POLICY(ENKI_CAPABILITY, ENKI_HEATING_POLICIES_ENDPOINT):
    method = 'POST'

class ENKI_CURRENT_HEATING_POLICY_ENDPOINT(ENKI_HEATING_POLICIES_ENDPOINT):
    path = "/api-enki-heating-controller-prod/v1/nodes/<node_id>/policies/current"

class ENKI_GET_CURRENT_HEATING_POLICY(ENKI_CAPABILITY, ENKI_CURRENT_HEATING_POLICY_ENDPOINT):
    _ = None

# Setpoint while a schedule runs: a timed DEROGATION, after which the schedule
# resumes. On a MANUAL radiator a derogation is accepted and ignored.
class ENKI_COMMAND_OVERRIDE_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-command-override-prod/v1/override-commands"
    x_api_key = "1E4MjXFFSuKKULDytsNnGC3bKX4RV3Wc"

class ENKI_CREATE_COMMAND_OVERRIDE(ENKI_CAPABILITY, ENKI_COMMAND_OVERRIDE_ENDPOINT):
    method = 'POST'

# Weekly timeslots of an individual schedule (policies[].configuration.scheduleId).
class ENKI_SCHEDULE_ENDPOINT(ENKI_ENDPOINT):
    path = "/api-enki-schedule-prod/v1/schedules/<node_id>"
    x_api_key = "idY3dRVvCmzdDfWf5L9hX8BLX0Y7c5mu"

class ENKI_GET_SCHEDULE(ENKI_CAPABILITY, ENKI_SCHEDULE_ENDPOINT):
    _ = None

HEATING_POLICY_KEY = "heating_policy"
HEATING_POLICIES_KEY = "heating_policies"
HEATING_POLICY_VALUE_KEY = "heating_policy_value"
