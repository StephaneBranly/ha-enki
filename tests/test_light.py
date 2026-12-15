"""Tests for per-endpoint light control (dual-light ceiling fans)."""

import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# light.py imports EnkiConfigEntry from the package, which conftest replaces by an empty stub.
sys.modules["custom_components.enki"].EnkiConfigEntry = object

from custom_components.enki.const import (  # noqa: E402
    ENKI_CHANGE_LIGHT_STATE,
    ENKI_CHECK_ELECTRICAL_POWER,
    ENKI_CHECK_LIGHT_STATE,
    ENKI_SWITCH_ELECTRICAL_POWER,
)
from custom_components.enki.light import EnkiLight, _build_light_entities  # noqa: E402

LIGHT_A, FAN, LIGHT_B = 1, 2, 3


def _device(powers):
    """A Cadix-like ceiling fan: endpoint 1 = light A, 2 = fan, 3 = light B."""
    return {
        "homeId": "home",
        "nodeId": "node",
        "deviceId": "device",
        "capabilities": ["check_light_state", "switch_electrical_power"],
        "mainChangeCapabilityId": "switch_electrical_power",
        "mainChangeCapabilityEndpoints": [LIGHT_A, LIGHT_B],
        "endpoints": [
            {"endpointId": LIGHT_A, "type": "light"},
            {"endpointId": FAN, "type": "fan"},
            {
                "endpointId": LIGHT_B,
                "type": "light",
                "overrides": [
                    {
                        "when": [{"endpointId": FAN, "name": None, "value": "ON"}],
                        "then": {"capabilityId": "switch_electrical_power", "value": "OFF"},
                    }
                ],
            },
        ],
        ENKI_CHECK_ELECTRICAL_POWER.name: {
            "lastReportedValue": "ON" if "ON" in powers.values() else "OFF",
            "endpoints": [{"id": i, "lastReportedValue": v} for i, v in powers.items()],
        },
        ENKI_CHECK_LIGHT_STATE.name: {
            "lastReportedValue": {
                "brightness": 1.0,
                "colorMode": "ct",
                "colorTemperature": "T6500K",
                "power": "ON" if "ON" in powers.values() else "OFF",
            }
        },
    }


class FakeCoordinator:
    """Coordinator whose API records the calls and applies the on_success callbacks."""

    def __init__(self, device, confirm_after=0):
        self.device = device
        self.calls = []
        self._polls_before_confirm = confirm_after
        self.api = MagicMock()
        self.api.query_endpoint = AsyncMock(side_effect=self._query)

    async def _query(self, home_id, node_id, capability, data=None, get_previous_value=None, on_success=None, params=None):
        self.calls.append((capability, data, params))
        if capability is ENKI_CHECK_ELECTRICAL_POWER:
            # The cloud reports every endpoint ON once the device has applied the command.
            if self._polls_before_confirm > 0:
                self._polls_before_confirm -= 1
                return {"endpoints": [{"id": i, "lastReportedValue": "OFF"} for i in (LIGHT_A, FAN, LIGHT_B)]}
            return {"endpoints": [{"id": i, "lastReportedValue": "ON"} for i in (LIGHT_A, FAN, LIGHT_B)]}
        if on_success is not None:
            on_success()
        return ""

    def get_device_parameter(self, parameter):
        return self.device.get(parameter)

    def update_data(self, updated_values):
        for key, value in updated_values.items():
            if isinstance(value, dict) and isinstance(self.device.get(key), dict):
                self.device[key].update(
                    {k: (self.device[key][k] | v if isinstance(v, dict) else v) for k, v in value.items()}
                )
            else:
                self.device[key] = value

    def update_endpoint_power(self, endpoint_id, power):
        for endpoint in self.device[ENKI_CHECK_ELECTRICAL_POWER.name]["endpoints"]:
            if endpoint["id"] == endpoint_id:
                endpoint["lastReportedValue"] = power

    def powers(self):
        return {e["id"]: e["lastReportedValue"] for e in self.device[ENKI_CHECK_ELECTRICAL_POWER.name]["endpoints"]}


def _light(endpoint_id, powers, **kwargs):
    device = _device(powers)
    coordinator = FakeCoordinator(device, **kwargs)
    light = EnkiLight.__new__(EnkiLight)  # skip the entity init, which needs Home Assistant
    light.coordinator = coordinator
    light.device = device
    light._device = device
    light.node_id = "node"
    light.entity_id = f"light.test_{endpoint_id}"
    light._endpoint_id = endpoint_id
    light._color_temp_values = [2750, 3500, 4000, 5000, 6500]
    return light, coordinator


def _writes(coordinator):
    return [call for call in coordinator.calls if call[0] is not ENKI_CHECK_ELECTRICAL_POWER]


def test_one_light_entity_per_endpoint():
    lights = _build_light_entities(MagicMock(), _device({LIGHT_A: "OFF", FAN: "OFF", LIGHT_B: "OFF"}))
    assert [light._endpoint_id for light in lights] == [LIGHT_A, LIGHT_B]


@pytest.mark.asyncio
async def test_turn_on_switches_only_its_endpoint():
    light, coordinator = _light(LIGHT_B, {LIGHT_A: "OFF", FAN: "OFF", LIGHT_B: "OFF"})

    await light.async_turn_on()

    # A single power write addressed to endpoint B, no node-wide light state write.
    assert _writes(coordinator) == [(ENKI_SWITCH_ELECTRICAL_POWER, {"value": "ON"}, {"endpoints": LIGHT_B})]
    assert coordinator.powers() == {LIGHT_A: "OFF", FAN: "OFF", LIGHT_B: "ON"}
    assert light.is_on is True


@pytest.mark.asyncio
async def test_turn_off_leaves_the_other_light_on():
    light, coordinator = _light(LIGHT_A, {LIGHT_A: "ON", FAN: "OFF", LIGHT_B: "ON"})

    await light.async_turn_off()

    assert _writes(coordinator) == [(ENKI_SWITCH_ELECTRICAL_POWER, {"value": "OFF"}, {"endpoints": LIGHT_A})]
    assert coordinator.powers() == {LIGHT_A: "OFF", FAN: "OFF", LIGHT_B: "ON"}
    assert light.is_on is False
    # The node-wide light state stays ON because light B is still on.
    assert coordinator.device[ENKI_CHECK_LIGHT_STATE.name]["lastReportedValue"]["power"] == "ON"


@pytest.mark.asyncio
async def test_turn_off_last_light_sets_node_state_off():
    light, coordinator = _light(LIGHT_A, {LIGHT_A: "ON", FAN: "OFF", LIGHT_B: "OFF"})

    await light.async_turn_off()

    assert coordinator.device[ENKI_CHECK_LIGHT_STATE.name]["lastReportedValue"]["power"] == "OFF"


@pytest.mark.asyncio
async def test_brightness_is_sent_only_after_the_light_reports_on():
    light, coordinator = _light(LIGHT_B, {LIGHT_A: "OFF", FAN: "OFF", LIGHT_B: "OFF"}, confirm_after=2)

    with patch("custom_components.enki.light.asyncio.sleep", new=AsyncMock()):
        await light.async_turn_on(brightness=128)

    kinds = [call[0] for call in coordinator.calls]
    assert kinds == [
        ENKI_SWITCH_ELECTRICAL_POWER,
        ENKI_CHECK_ELECTRICAL_POWER,  # still OFF
        ENKI_CHECK_ELECTRICAL_POWER,  # still OFF
        ENKI_CHECK_ELECTRICAL_POWER,  # ON: confirmed
        ENKI_CHANGE_LIGHT_STATE,
    ]
    _, data, params = coordinator.calls[-1]
    assert data == {"power": "ON", "brightness": 0.5}
    assert params is None
    assert coordinator.powers()[LIGHT_A] == "OFF"


@pytest.mark.asyncio
async def test_brightness_does_not_wait_when_the_light_is_already_on():
    light, coordinator = _light(LIGHT_A, {LIGHT_A: "ON", FAN: "OFF", LIGHT_B: "OFF"})

    await light.async_turn_on(brightness=255)

    assert ENKI_CHECK_ELECTRICAL_POWER not in [call[0] for call in coordinator.calls]
    assert coordinator.calls[-1][0] is ENKI_CHANGE_LIGHT_STATE


@pytest.mark.asyncio
async def test_light_b_stays_off_while_the_fan_runs():
    light, coordinator = _light(LIGHT_B, {LIGHT_A: "ON", FAN: "ON", LIGHT_B: "OFF"})

    await light.async_turn_on()

    assert coordinator.calls == []
    assert light.is_on is False


@pytest.mark.asyncio
async def test_light_a_is_not_blocked_by_the_fan():
    light, coordinator = _light(LIGHT_A, {LIGHT_A: "OFF", FAN: "ON", LIGHT_B: "OFF"})

    await light.async_turn_on()

    assert _writes(coordinator) == [(ENKI_SWITCH_ELECTRICAL_POWER, {"value": "ON"}, {"endpoints": LIGHT_A})]


@pytest.mark.asyncio
async def test_single_light_device_keeps_using_the_node_light_state():
    device = _device({LIGHT_A: "OFF"})
    device["mainChangeCapabilityEndpoints"] = []
    coordinator = FakeCoordinator(device)
    light = EnkiLight.__new__(EnkiLight)
    light.coordinator, light.device, light._device = coordinator, device, device
    light.node_id, light._endpoint_id, light._color_temp_values = "node", None, []

    await light.async_turn_on()
    await light.async_turn_off()

    assert [(call[0], call[1], call[2]) for call in coordinator.calls] == [
        (ENKI_CHANGE_LIGHT_STATE, {"power": "ON"}, None),
        (ENKI_CHANGE_LIGHT_STATE, {"power": "OFF"}, None),
    ]
