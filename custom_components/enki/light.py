"""Light setup for our Integration."""

import asyncio
from typing import Optional
from typing import Any

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.components.light.const import DEFAULT_MIN_KELVIN, DEFAULT_MAX_KELVIN 
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EnkiConfigEntry
from .base import EnkiBaseEntity
from .coordinator import EnkiCoordinator
from .const import (
    ENKI_CHANGE_LIGHT_STATE,
    ENKI_CHECK_ELECTRICAL_POWER,
    ENKI_CHECK_LIGHT_STATE,
    ENKI_SWITCH_ELECTRICAL_POWER,
    LOGGER,
)

# Power commands are asynchronous: wait at most this long (s) for the device to report them.
POWER_CONFIRM_TIMEOUT = 10
POWER_CONFIRM_INTERVAL = 0.5

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: EnkiConfigEntry,
    async_add_entities: AddEntitiesCallback,
):
    """Set up the Binary Sensors."""
    lights = [
        entity
        for coordinator in config_entry.runtime_data.coordinators.values()
        for device in coordinator.data
        for entity in _build_light_entities(coordinator, device)
    ]

    async_add_entities(lights)

class EnkiLight(EnkiBaseEntity, LightEntity):
    """Implementation of an light depending on its capabilities."""
    _attr_supported_color_modes = set()
    _attr_color_mode = None
    _attr_min_color_temp_kelvin = None
    _attr_max_color_temp_kelvin = None

    BRIGHTNESS_SCALE = (1,255)
    SATURATION_SCALE = (1,100)
    HUE_SCALE = (1,100)

    def __init__(
        self,
        coordinator: EnkiCoordinator,
        device: dict[str, Any],
        parameter: str,
        endpoint_id: int | None = None,
    ) -> None:
        """Initialise entity."""
        super().__init__(coordinator, device)
        self._device = device
        self._endpoint_id = endpoint_id
        self._color_temp_values = []
        self.parameter = parameter
        self._attr_supported_color_modes = set()  # instance-level to avoid class mutation
        self._attr_color_mode = None

        capabilities = _capabilities_set(device)
        if "possibleValues" in device and "change_brightness" in device["possibleValues"]:
            min_value = device["possibleValues"]["change_brightness"]["range"]["min"]
            max_value = device["possibleValues"]["change_brightness"]["range"]["max"]
            self.BRIGHTNESS_SCALE = (min_value, max_value)

        
        if "change_hue" in capabilities or "change_saturation" in capabilities:
            self._attr_supported_color_modes.add(ColorMode.HS)
            self._attr_color_mode = ColorMode.HS
            if "possibleValues" in device and "change_hue" in device["possibleValues"]:
                min_value = device["possibleValues"]["change_hue"]["range"]["min"]
                max_value = device["possibleValues"]["change_hue"]["range"]["max"]
                self.HUE_SCALE = (min_value, max_value)
            if "possibleValues" in device and "change_saturation" in device["possibleValues"]:
                min_value = device["possibleValues"]["change_saturation"]["range"]["min"]
                max_value = device["possibleValues"]["change_saturation"]["range"]["max"]
                self.SATURATION_SCALE = (min_value, max_value)

        if "change_color_temperature" in capabilities:
            self._attr_supported_color_modes.add(ColorMode.COLOR_TEMP)
            if self._attr_color_mode is None:
                self._attr_color_mode = ColorMode.COLOR_TEMP
            if "possibleValues" in device and "change_color_temperature" in device["possibleValues"]:
                values = device["possibleValues"]["change_color_temperature"]["values"]
                min_value = int(values[0][1:-1])
                max_value = int(values[-1][1:-1])
                self._attr_min_color_temp_kelvin=min_value
                self._attr_max_color_temp_kelvin=max_value
                for val in values:
                    self._color_temp_values.append(int(val[1:-1]))
            else:
                self._attr_min_color_temp_kelvin=DEFAULT_MIN_KELVIN
                self._attr_max_color_temp_kelvin=DEFAULT_MAX_KELVIN

        if "change_brightness" in capabilities:
            if self._attr_color_mode is None:
                self._attr_color_mode = ColorMode.BRIGHTNESS

        if "switch_electrical_power" in capabilities:
            if len(self._attr_supported_color_modes) == 0:
                self._attr_supported_color_modes.add(ColorMode.ONOFF)
                self._attr_color_mode = ColorMode.ONOFF

        if len(self._attr_supported_color_modes) > 1:
            if ColorMode.COLOR_TEMP in self._attr_supported_color_modes and self.extract_light_state().get('colorMode') == 'hs':
                self._attr_color_mode = ColorMode.COLOR_TEMP
                
            if ColorMode.HS in self._attr_supported_color_modes and self.extract_light_state().get('colorMode') == 'ct':
                self._attr_color_mode = ColorMode.HS

        if self._attr_color_mode is None:
            self._attr_color_mode = ColorMode.UNKNOWN

    def _reported_endpoint_power(self, endpoint_id: Any) -> str | None:
        """Return the last reported power ("ON"/"OFF") of an endpoint, if known."""
        endpoints = (self.coordinator.get_device_parameter(ENKI_CHECK_ELECTRICAL_POWER.name) or {}).get("endpoints", [])
        if not isinstance(endpoints, list):
            return None
        for endpoint in endpoints:
            if not isinstance(endpoint, dict) or endpoint.get("id") != endpoint_id:
                continue
            value = endpoint.get("lastReportedValue")
            if isinstance(value, dict):
                value = value.get("power")
            return value if value in ("ON", "OFF") else None
        return None

    @property
    def is_on(self) -> bool | None:
        """Return if the light is on."""
        if self._endpoint_id is not None:
            power = self._reported_endpoint_power(self._endpoint_id)
            if power is not None:
                return power == "ON"

        # Fallback for devices without per-endpoint status shape.
        last_reported_values = self.extract_light_state()
        if isinstance(last_reported_values, dict):
            power = last_reported_values.get("power")
            return power == "ON" if power is not None else None
        return None

    def closest_temp_value(self, target_value):
        return min(self._color_temp_values, key=lambda x: abs(x - target_value)) 

    def _light_endpoint_ids(self) -> list[int]:
        """Return endpoint ids used by light entities on this device."""
        return _main_change_capability_endpoint_ids(self._device)

    def _blocked_by_override(self) -> bool:
        """Return True when the device forces this endpoint OFF.

        The Enki API declares such rules per endpoint, e.g. on a ceiling fan with two
        lights, light B is forced OFF while the fan is running. The device ignores a
        turn on in that case, so we must not pretend it worked.
        """
        for endpoint in self.device.get("endpoints") or []:
            if not isinstance(endpoint, dict) or endpoint.get("endpointId") != self._endpoint_id:
                continue
            for override in endpoint.get("overrides") or []:
                then = override.get("then") or {}
                conditions = override.get("when") or []
                if then.get("capabilityId") != "switch_electrical_power" or then.get("value") != "OFF":
                    continue
                if conditions and all(
                    isinstance(condition, dict)
                    and self._reported_endpoint_power(condition.get("endpointId")) == condition.get("value")
                    for condition in conditions
                ):
                    return True
        return False

    def update_light_state(self, changes: dict[str, Any]) -> None:
        """Update cached light state after a successful write."""
        self.coordinator.update_data(
            {ENKI_CHECK_LIGHT_STATE.name: {"lastReportedValue": changes}}
        )

    def _update_endpoint_power(self, power: str) -> None:
        """Optimistically update the cache after switching this light's endpoint."""
        self.coordinator.update_endpoint_power(self._endpoint_id, power)
        any_on = any(
            self._reported_endpoint_power(endpoint_id) == "ON"
            for endpoint_id in self._light_endpoint_ids()
        )
        self.update_light_state({"power": "ON" if any_on else "OFF"})

    async def _switch_endpoint_power(self, power: str) -> None:
        """Switch only this light's endpoint, leaving the other endpoints untouched."""
        await self.coordinator.api.query_endpoint(
            self.device["homeId"],
            self.node_id,
            ENKI_SWITCH_ELECTRICAL_POWER,
            {"value": power},
            params={"endpoints": self._endpoint_id},
            on_success=lambda: self._update_endpoint_power(power),
        )

    async def _wait_for_endpoint_power(self, power: str) -> None:
        """Wait until the cloud reports this endpoint in the wanted power state.

        Power commands are asynchronous: a brightness or colour change sent while the
        light is still switching on is dropped by the device.
        """
        loop = asyncio.get_running_loop()
        deadline = loop.time() + POWER_CONFIRM_TIMEOUT
        while True:
            reported = await self.coordinator.api.query_endpoint(
                self.device["homeId"], self.node_id, ENKI_CHECK_ELECTRICAL_POWER
            )
            for endpoint in (reported or {}).get("endpoints", []):
                if isinstance(endpoint, dict) and endpoint.get("id") == self._endpoint_id:
                    if endpoint.get("lastReportedValue") == power:
                        return
            if loop.time() >= deadline:
                LOGGER.debug("Endpoint %s did not report %s in time", self._endpoint_id, power)
                return
            await asyncio.sleep(POWER_CONFIRM_INTERVAL)

    async def _change_light_state(self, changes: dict[str, Any]) -> None:
        """Write brightness, colour and power. These are shared by the whole node."""
        await self.coordinator.api.query_endpoint(
            self.device["homeId"],
            self.node_id,
            ENKI_CHANGE_LIGHT_STATE,
            changes,
            ENKI_CHECK_LIGHT_STATE,
            on_success=lambda: self.update_light_state(changes),
        )

    def extract_light_state(self):
        state = self.coordinator.get_device_parameter(ENKI_CHECK_LIGHT_STATE.name).get("lastReportedValue", {})
        return state


    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the entity on."""
        changes: dict[str, Any] = {"power": "ON"}
        if "brightness" in kwargs:
            ha_value = kwargs["brightness"]
            value = round(ha_value / 255, 2)
            changes["brightness"] = value
        
        if "color_temp_kelvin" in kwargs:
            new_color_mode = 'ct'
            ha_value = kwargs["color_temp_kelvin"]
            value = self.closest_temp_value(ha_value)
            changes["colorMode"] = new_color_mode
            changes["colorTemperature"] = "T" + str(value) + "K"
            self._attr_color_mode = ColorMode.COLOR_TEMP
        elif "hs_color" in kwargs:
            new_color_mode = 'hs'
            ha_hue, ha_saturation = kwargs["hs_color"]
            hue_value = round(ha_hue / 360, 2)
            saturation_value = round(ha_saturation /100, 2)
            changes["colorMode"] = new_color_mode
            changes["hue"] = hue_value
            changes["saturation"] = saturation_value
            self._attr_color_mode = ColorMode.HS

        if self._endpoint_id is None:
            await self._change_light_state(changes)
            return

        if self._blocked_by_override():
            LOGGER.warning(
                "%s cannot be turned on right now: the device keeps it off while another part of it is running (e.g. the fan)",
                self.entity_id,
            )
            return

        was_on = self.is_on
        await self._switch_endpoint_power("ON")
        # Brightness and colour are shared by all the lights of the device: they are
        # written through the node-wide light state once this light is on. The power
        # in that write does not touch the other lights (it is already ON).
        if len(changes) > 1:
            if not was_on:
                await self._wait_for_endpoint_power("ON")
            await self._change_light_state(changes)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the entity off."""
        if self._endpoint_id is None:
            await self._change_light_state({"power": "OFF"})
            return
        await self._switch_endpoint_power("OFF")

    @property
    def brightness(self) -> Optional[int]:
        """Return the current brightness."""
        
        last_reported_values = self.extract_light_state()
        if "brightness" not in last_reported_values:
            return None
        return int(last_reported_values['brightness']*255/self.BRIGHTNESS_SCALE[1])
    
    @property
    def color_temp_kelvin(self) -> int | None:
        """Return the color temperature in Kelvin."""
        last_reported_values = self.extract_light_state()
        if "colorTemperature" not in last_reported_values:
            return None
        return int(last_reported_values["colorTemperature"][1:-1])

    @property
    def hs_color(self) -> tuple[float, float] | None:
        """Return the color in HS format."""
        last_reported_values = self.extract_light_state()
        if "hue" not in last_reported_values or "saturation" not in last_reported_values:
            return None
        hue = last_reported_values["hue"] *(360/self.HUE_SCALE[1])
        saturation = last_reported_values["saturation"] *(100/self.SATURATION_SCALE[1])
        return (hue, saturation)

    @property
    def supported_color_modes(self):
        return self._attr_supported_color_modes

    @property
    def color_mode(self):
        last_reported_values = self.extract_light_state()
        capabilities = _capabilities_set(self.device)
        color_mode = last_reported_values.get('colorMode', None)
        if color_mode == 'hs':
            return ColorMode.HS
        if color_mode == 'ct':
            return ColorMode.COLOR_TEMP
        if "change_brightness" in capabilities:
            return ColorMode.BRIGHTNESS
        if "switch_electrical_power" in capabilities:
            return ColorMode.ONOFF
        return ColorMode.UNKNOWN

def _build_light_entities(coordinator: EnkiCoordinator, device: dict[str, Any]) -> list[LightEntity]:
    """Create light entities from power capability and BFF endpoint metadata."""
    if not _has_check_light_state(device):
        return []

    endpoint_ids = _main_change_capability_endpoint_ids(device)
    if endpoint_ids:
        return [
            EnkiLight(coordinator, device, parameter=f"light_{chr(ord('a') + i)}", endpoint_id=endpoint_id)
            for i, endpoint_id in enumerate(endpoint_ids)
        ]

    return [EnkiLight(coordinator, device, parameter="light", endpoint_id=None)]

def _has_check_light_state(device: dict[str, Any]) -> bool:
    """Check whether the device supports switch_electrical_power capability."""
    return "check_light_state" in _capabilities_set(device)

def _main_change_capability_endpoint_ids(device: dict[str, Any]) -> list[int]:
    """Return BFF endpoints for mainChangeCapability=switch_electrical_power."""
    if device.get("mainChangeCapabilityId") != "switch_electrical_power":
        return []

    raw_endpoints = device.get("mainChangeCapabilityEndpoints")
    if not isinstance(raw_endpoints, list):
        return []

    endpoint_ids: set[int] = set()
    for endpoint in raw_endpoints:
        if isinstance(endpoint, int):
            endpoint_ids.add(endpoint)
            continue
        if isinstance(endpoint, dict):
            endpoint_id = endpoint.get("id")
            if isinstance(endpoint_id, int):
                endpoint_ids.add(endpoint_id)

    return sorted(endpoint_ids)


def _capabilities_set(device: dict[str, Any]) -> set[str]:
    """Return a safe capability set from device metadata."""
    capabilities = device.get("capabilities")
    if isinstance(capabilities, list):
        return {capability for capability in capabilities if isinstance(capability, str)}
    if isinstance(capabilities, dict):
        return set(capabilities.keys())
    return set()