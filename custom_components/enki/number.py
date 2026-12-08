"""Number setup for Enki integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
)
from homeassistant.helpers.entity import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EnkiConfigEntry
from .base import EnkiBaseEntity
from .coordinator import EnkiCoordinator
from .const import ENKI_CAPABILITY, ENKI_CHANGE_VIBRATION_SENSIBILITY_LEVEL, ENKI_CHECK_VIBRATION_SENSIBILITY_LEVEL

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: EnkiConfigEntry,
    async_add_entities: AddEntitiesCallback,
):
    """Set up number entities."""
    numbers = [
        entity
        for coordinator in config_entry.runtime_data.coordinators.values()
        for device in coordinator.data
        for entity in _build_number_entities(coordinator, device)
    ]
    async_add_entities(numbers)


class EnkiNumber(EnkiBaseEntity, NumberEntity):
    """Representation of an Enki number."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EnkiCoordinator,
        device: dict[str, Any],
        parameter: str,
        unit: str,
        device_class: NumberDeviceClass,
        switch_capability: ENKI_CAPABILITY,
        check_capability: ENKI_CAPABILITY,
        native_min_value: float,
        native_max_value: float,
        native_step: float,
        category: EntityCategory | None = None
    ) -> None:
        """Initialise entity."""
        super().__init__(coordinator, device)
        self.parameter = parameter
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_switch_capability = switch_capability
        self._attr_check_capability = check_capability
        self.native_max_value = native_max_value
        self.native_min_value = native_min_value
        self.native_step = native_step
        self._attr_entity_category = category

    @property
    def native_value(self) -> float | None:
        """Return the number value."""
        value = self.coordinator.get_device_parameter(self._attr_check_capability.name).get('lastReportedValue', None)

        if value is None:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        """Update the current value."""
        reported_value = str(int(value))
        await self.coordinator.api.query_endpoint(
            self.device["homeId"],
            self.node_id,
            self._attr_switch_capability,
            {"value": reported_value},
            on_success=lambda: self.coordinator.update_data(
                {self._attr_check_capability.name: {"lastReportedValue": reported_value}}
            ),
        )


class EnkiDeviceUpdateIntervalNumber(EnkiBaseEntity, NumberEntity):
    """Expose a per-device update interval as a number entity."""

    _attr_has_entity_name = True
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_icon = "mdi:timer-outline"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: EnkiCoordinator, device: dict[str, Any]) -> None:
        """Initialise the device update interval entity."""
        super().__init__(coordinator, device)
        self.parameter = "update_interval"
        self._attr_native_unit_of_measurement = "s"
        self._attr_native_min_value = 10
        self._attr_native_max_value = 3600
        self._attr_native_step = 1

    @property
    def native_value(self) -> float:
        """Return the current update interval for the device."""
        return float(self.coordinator.get_device_update_interval())

    async def async_set_native_value(self, value: float) -> None:
        """Save the new device polling interval."""
        interval = int(value)
        self.coordinator.set_device_update_interval(interval)
        self.device["update_interval"] = interval
        self.async_write_ha_state()



def _build_number_entities(coordinator: EnkiCoordinator, device: dict[str, Any]) -> list[EnkiNumber | EnkiDeviceUpdateIntervalNumber]:
    """Create all number entities for a device."""
    numbers: list[EnkiNumber | EnkiDeviceUpdateIntervalNumber] = [
        EnkiDeviceUpdateIntervalNumber(coordinator, device)
    ]

    capabilities = device.get("capabilities")
    if not isinstance(capabilities, list):
        return numbers

    # Check https://developers.home-assistant.io/docs/core/entity/number/ for device class, units and state class options
    supported_number_capabilities = [
        {
            'switch_capability': ENKI_CHANGE_VIBRATION_SENSIBILITY_LEVEL,
            'check_capability': ENKI_CHECK_VIBRATION_SENSIBILITY_LEVEL,
            'parameter': 'vibration_sensibility_level',
            'max_value': 5,
            'min_value': 1,
            'step': 1,
            'category': EntityCategory.CONFIG
        },
    ]

    for cap in supported_number_capabilities:
        if cap['check_capability'].name not in capabilities:
            continue
        numbers.append(
            EnkiNumber(
                coordinator,
                device,
                parameter=cap['parameter'],
                unit=cap.get('unit', None),
                device_class=cap.get('device_class', None),
                switch_capability=cap.get('switch_capability'),
                check_capability=cap.get('check_capability'),
                native_max_value=cap.get('max_value', None),
                native_min_value=cap.get('min_value', None),
                native_step=cap.get('step', None),
                category=cap.get('category', None)
            )
        )

    return numbers
