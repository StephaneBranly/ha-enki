"""Climate (radiator / pilot wire) setup for Enki integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    PRESET_AWAY,
    PRESET_COMFORT,
    PRESET_ECO,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from custom_components.enki.const import (
    ENKI_CHECK_CURRENT_TEMPERATURE,
    ENKI_CHECK_PILOT_WIRE_STATE,
    ENKI_CHECK_THERMOSTAT_RUNNING_STATE,
    ENKI_CHECK_THERMOSTAT_TARGET_TEMPERATURE,
    ENKI_SWITCH_PILOT_WIRE_MODE,
    HEATING_POLICIES_KEY,
    HEATING_POLICY_KEY,
    HEATING_POLICY_VALUE_KEY,
)

from . import EnkiConfigEntry
from .base import EnkiBaseEntity
from .coordinator import EnkiCoordinator
from .heating import (
    POLICY_FROST_PROTECTION,
    POLICY_MANUAL,
    SCHEDULE_POLICIES,
    SETPOINT_CAPABILITY,
    is_heater,
)

# Enki reports a command's effect (setpoint, running state) after a few seconds:
# read the radiator again shortly after each command instead of waiting for the poll.
REFRESH_DELAYS = (15, 45)

PRESET_MANUAL = "manual"
PRESET_SCHEDULE = "schedule"

# Pilot-wire modes <-> Home Assistant presets.
PILOT_WIRE_PRESETS = {
    PRESET_COMFORT: "COMFORT",
    "comfort_1": "COMFORT_1",
    "comfort_2": "COMFORT_2",
    PRESET_ECO: "ECO",
    PRESET_AWAY: "FROST_PROTECTION",
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: EnkiConfigEntry,
    async_add_entities: AddEntitiesCallback,
):
    """Set up climate entities."""
    async_add_entities(
        EnkiClimate(coordinator, device)
        for coordinator in config_entry.runtime_data.coordinators.values()
        for device in coordinator.data
        if is_heater(_capabilities_set(device))
    )


class EnkiClimate(EnkiBaseEntity, ClimateEntity):
    """An Enki radiator.

    Setpoints follow the Enki app: a derogation until the next slot while a
    schedule runs, a MANUAL policy otherwise. Presets are the radiator's
    policies (manual / schedule / frost protection), or its pilot-wire modes.
    """

    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_translation_key = "thermostat"
    _attr_hvac_modes = [HVACMode.HEAT]

    def __init__(self, coordinator: EnkiCoordinator, device: dict[str, Any]) -> None:
        super().__init__(coordinator, device)
        self.parameter = "thermostat"

        capabilities = _capabilities_set(device)
        self._supports_setpoint = SETPOINT_CAPABILITY in capabilities
        self._supports_pilot_wire = "switch_pilot_wire_mode" in capabilities

        setpoint_range = _possible_values(device).get(SETPOINT_CAPABILITY, {}).get("range") or {}
        self._attr_min_temp = float(setpoint_range.get("min", 7))
        self._attr_max_temp = float(setpoint_range.get("max", 28))
        self._attr_target_temperature_step = float(setpoint_range.get("step") or 0.5)

        features = ClimateEntityFeature(0)
        if self._supports_setpoint:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE

        self._policy_presets: dict[str, str] = {}
        if self._supports_pilot_wire:
            features |= (
                ClimateEntityFeature.PRESET_MODE
                | ClimateEntityFeature.TURN_ON
                | ClimateEntityFeature.TURN_OFF
            )
            self._attr_hvac_modes = [HVACMode.HEAT, HVACMode.OFF]
            self._attr_preset_modes = list(PILOT_WIRE_PRESETS)
        else:
            policies = device.get(HEATING_POLICIES_KEY) or {}
            if POLICY_MANUAL in policies:
                self._policy_presets[PRESET_MANUAL] = POLICY_MANUAL
            if schedule := next((p for p in SCHEDULE_POLICIES if p in policies), None):
                self._policy_presets[PRESET_SCHEDULE] = schedule
            if POLICY_FROST_PROTECTION in policies:
                self._policy_presets[PRESET_AWAY] = POLICY_FROST_PROTECTION
            if self._policy_presets:
                features |= ClimateEntityFeature.PRESET_MODE
                self._attr_preset_modes = list(self._policy_presets)
        self._attr_supported_features = features

    def _refresh_soon(self) -> None:
        """Re-read the radiator shortly after a command."""
        for delay in REFRESH_DELAYS:
            self.async_on_remove(async_call_later(self.hass, delay, self._delayed_refresh))

    async def _delayed_refresh(self, _now: Any) -> None:
        await self.coordinator.async_request_refresh()

    def _value(self, capability) -> Any:
        return self.coordinator.get_device_capability_parameter(capability)

    @property
    def native_current_temperature(self) -> float | None:
        return _float(self._value(ENKI_CHECK_CURRENT_TEMPERATURE))

    @property
    def native_target_temperature(self) -> float | None:
        target = _float(self._value(ENKI_CHECK_THERMOSTAT_TARGET_TEMPERATURE))
        if target is None and self.coordinator.get_device_parameter(HEATING_POLICY_KEY) == POLICY_MANUAL:
            target = _float(self.coordinator.get_device_parameter(HEATING_POLICY_VALUE_KEY))
        return target

    # Older Home Assistant versions only read the non-native names.
    if not hasattr(ClimateEntity, "native_current_temperature"):
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature
        _attr_temperature_unit = UnitOfTemperature.CELSIUS

    @property
    def hvac_mode(self) -> HVACMode:
        if self._value(ENKI_CHECK_PILOT_WIRE_STATE) == "OFF":
            return HVACMode.OFF
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        running = self._value(ENKI_CHECK_THERMOSTAT_RUNNING_STATE)
        if not isinstance(running, str):
            return None
        return HVACAction.HEATING if running.upper() == "HEAT" else HVACAction.IDLE

    @property
    def preset_mode(self) -> str | None:
        if self._supports_pilot_wire:
            mode = self._value(ENKI_CHECK_PILOT_WIRE_STATE)
            return next((k for k, v in PILOT_WIRE_PRESETS.items() if v == mode), None)
        policy = self.coordinator.get_device_parameter(HEATING_POLICY_KEY)
        return next((k for k, v in self._policy_presets.items() if v == policy), None)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the setpoint (derogation on a schedule, MANUAL otherwise)."""
        if (temperature := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        temperature = float(temperature)
        await self.coordinator.api.set_thermostat_target_temperature(
            self.device, temperature, dt_util.now()
        )
        updates: dict[str, Any] = {
            ENKI_CHECK_THERMOSTAT_TARGET_TEMPERATURE.name: {"lastReportedValue": temperature}
        }
        if self.device.get(HEATING_POLICIES_KEY) and (
            self.device.get(HEATING_POLICY_KEY) not in SCHEDULE_POLICIES
        ):
            updates[HEATING_POLICY_KEY] = POLICY_MANUAL
            updates[HEATING_POLICY_VALUE_KEY] = temperature
        self.coordinator.update_data(updates)
        self._refresh_soon()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if self._supports_pilot_wire:
            await self._set_pilot_wire(PILOT_WIRE_PRESETS[preset_mode])
            return
        policy = self._policy_presets[preset_mode]
        temperature = self.native_target_temperature if policy == POLICY_MANUAL else None
        await self.coordinator.api.set_heating_policy(self.device, policy, temperature)
        self.coordinator.update_data({HEATING_POLICY_KEY: policy})
        self._refresh_soon()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if self._supports_pilot_wire:
            await self._set_pilot_wire("OFF" if hvac_mode == HVACMode.OFF else "COMFORT")

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def _set_pilot_wire(self, mode: str) -> None:
        await self.coordinator.api.query_endpoint(
            self.device["homeId"], self.node_id, ENKI_SWITCH_PILOT_WIRE_MODE, {"value": mode}
        )
        self.coordinator.update_data(
            {ENKI_CHECK_PILOT_WIRE_STATE.name: {"lastReportedValue": mode}}
        )
        self._refresh_soon()


def _float(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _possible_values(device: dict[str, Any]) -> dict[str, Any]:
    values = device.get("possibleValues")
    return values if isinstance(values, dict) else {}


def _capabilities_set(device: dict[str, Any]) -> set[str]:
    """Return capabilities as a normalized string set."""
    capabilities = device.get("capabilities")
    if isinstance(capabilities, list):
        return {capability for capability in capabilities if isinstance(capability, str)}
    if isinstance(capabilities, dict):
        return set(capabilities.keys())
    return set()
