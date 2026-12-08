"""Tests for radiator setpoints and schedule slots."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from custom_components.enki.api import API
from custom_components.enki.const import (
    ENKI_CREATE_COMMAND_OVERRIDE,
    ENKI_GET_SCHEDULE,
    ENKI_SET_HEATING_POLICY,
)
from custom_components.enki.heating import (
    enabled_policies,
    next_slot_start,
    timeslot_starts,
)

PARIS = timezone(timedelta(hours=1))
MONDAY_18H = datetime(2026, 12, 7, 18, 5, tzinfo=PARIS)

SCHEDULE = {
    "timeslots": {
        "MONDAY": [{"startTime": "00:00:00"}, {"startTime": "06:30:00"}, {"startTime": "22:00:00"}],
        "TUESDAY": [{"startTime": "00:00:00"}, {"startTime": "07:00:00"}],
    }
}

POLICIES = {
    "policies": [
        {"type": "FROST_PROTECTION", "enabled": True, "configuration": None},
        {"type": "MANUAL", "enabled": True, "current": True, "configuration": None},
        {
            "type": "INDIVIDUAL_SCHEDULE",
            "enabled": True,
            "configuration": {"scheduleId": "sched-1"},
        },
        {"type": "COLLECTIVE_SCHEDULE", "enabled": False, "configuration": None},
    ]
}


def test_enabled_policies_keep_configuration():
    assert enabled_policies(POLICIES) == {
        "FROST_PROTECTION": {},
        "MANUAL": {},
        "INDIVIDUAL_SCHEDULE": {"scheduleId": "sched-1"},
    }


def test_next_slot_same_day():
    assert next_slot_start(timeslot_starts(SCHEDULE), MONDAY_18H) == datetime(
        2026, 12, 7, 22, 0, tzinfo=PARIS
    )


def test_next_slot_at_a_slot_start_is_the_following_one():
    now = datetime(2026, 12, 7, 22, 0, tzinfo=PARIS)
    assert next_slot_start(timeslot_starts(SCHEDULE), now) == datetime(
        2026, 12, 8, 0, 0, tzinfo=PARIS
    )


def test_next_slot_wraps_the_week_and_reads_days_shape():
    starts = timeslot_starts({"days": {"MONDAY": [{"startTime": "07:00"}]}})
    now = datetime(2026, 12, 8, 9, 0, tzinfo=PARIS)  # Tuesday
    assert next_slot_start(starts, now) == datetime(2026, 12, 14, 7, 0, tzinfo=PARIS)


def test_unreadable_schedule_has_no_next_slot():
    assert next_slot_start(timeslot_starts({"unexpected": 1}), MONDAY_18H) is None


def _radiator(policy):
    return {
        "homeId": "home-1",
        "nodeId": "node-noirot",
        "heating_policy": policy,
        "heating_policies": enabled_policies(POLICIES),
    }


def _api(responses=None):
    api = API("user", "password")
    api.query_endpoint = AsyncMock(side_effect=lambda h, n, cap, data=None: (responses or {}).get(cap, {}))
    return api


@pytest.mark.asyncio
async def test_setpoint_on_manual_radiator_writes_manual_policy():
    api = _api()
    await api.set_thermostat_target_temperature(_radiator("MANUAL"), 19.5, MONDAY_18H)

    api.query_endpoint.assert_awaited_once_with(
        "home-1",
        "node-noirot",
        ENKI_SET_HEATING_POLICY,
        {"type": "MANUAL", "capabilityId": "change_thermostat_target_temperature", "value": 19.5},
    )


@pytest.mark.asyncio
async def test_setpoint_on_schedule_derogates_until_next_slot():
    api = _api({ENKI_GET_SCHEDULE: SCHEDULE})
    await api.set_thermostat_target_temperature(
        _radiator("INDIVIDUAL_SCHEDULE"), 21.0, MONDAY_18H
    )

    calls = api.query_endpoint.await_args_list
    assert calls[0].args[:3] == ("home-1", "sched-1", ENKI_GET_SCHEDULE)
    assert calls[1].args[2] is ENKI_CREATE_COMMAND_OVERRIDE
    body = calls[1].args[3]
    assert body["type"] == "DEROGATION"
    assert body["value"] == 21.0
    assert body["endTime"] == "2026-12-07T21:00:00Z"  # 22:00 Paris


@pytest.mark.asyncio
async def test_setpoint_on_schedule_without_timeslots_derogates_24h():
    api = _api({ENKI_GET_SCHEDULE: {}})
    await api.set_thermostat_target_temperature(
        _radiator("INDIVIDUAL_SCHEDULE"), 21.0, MONDAY_18H
    )

    body = api.query_endpoint.await_args_list[-1].args[3]
    assert body["endTime"] == "2026-12-08T17:05:00Z"


@pytest.mark.asyncio
async def test_setpoint_without_policies_keeps_derogation():
    api = _api()
    radiator = {"homeId": "home-1", "nodeId": "node-1", "heating_policy": None, "heating_policies": {}}
    await api.set_thermostat_target_temperature(radiator, 20.0, MONDAY_18H)

    api.query_endpoint.assert_awaited_once()
    assert api.query_endpoint.await_args.args[2] is ENKI_CREATE_COMMAND_OVERRIDE


@pytest.mark.asyncio
async def test_individual_schedule_policy_carries_its_schedule_id():
    api = _api()
    await api.set_heating_policy(_radiator("MANUAL"), "INDIVIDUAL_SCHEDULE")

    api.query_endpoint.assert_awaited_once_with(
        "home-1",
        "node-noirot",
        ENKI_SET_HEATING_POLICY,
        {"type": "INDIVIDUAL_SCHEDULE", "capabilityId": None, "value": "sched-1"},
    )
