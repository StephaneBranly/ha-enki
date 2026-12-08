"""Radiator helpers: policies and schedule timeslots (no Home Assistant imports)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

POLICY_MANUAL = "MANUAL"
POLICY_FROST_PROTECTION = "FROST_PROTECTION"
POLICY_INDIVIDUAL_SCHEDULE = "INDIVIDUAL_SCHEDULE"
POLICY_COLLECTIVE_SCHEDULE = "COLLECTIVE_SCHEDULE"
SCHEDULE_POLICIES = (POLICY_INDIVIDUAL_SCHEDULE, POLICY_COLLECTIVE_SCHEDULE)

SETPOINT_CAPABILITY = "change_thermostat_target_temperature"
DEFAULT_DEROGATION = timedelta(hours=24)

WEEK = ("MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY")


def is_heater(capabilities: set[str]) -> bool:
    """Whether a device is a radiator / pilot-wire heater."""
    return bool(capabilities & {SETPOINT_CAPABILITY, "switch_pilot_wire_mode"})


def enabled_policies(policies_doc: Any) -> dict[str, dict[str, Any]]:
    """{policy type: configuration} for the enabled policies of a radiator."""
    out: dict[str, dict[str, Any]] = {}
    if not isinstance(policies_doc, dict):
        return out
    for policy in policies_doc.get("policies") or []:
        if isinstance(policy, dict) and policy.get("type") and policy.get("enabled", True):
            out[policy["type"]] = policy.get("configuration") or {}
    return out


def _minutes(value: Any) -> int | None:
    """'07:30' or '07:30:00' -> minutes since midnight."""
    try:
        hours, minutes = str(value).split(":")[:2]
        return int(hours) * 60 + int(minutes)
    except ValueError:
        return None


def timeslot_starts(schedule_doc: Any) -> dict[str, list[int]]:
    """Slot start times (minutes) per day, from {"timeslots": {...}} or {"days": {...}}."""
    if not isinstance(schedule_doc, dict):
        return {}
    days = schedule_doc
    for key in ("timeslots", "days"):
        if isinstance(schedule_doc.get(key), dict):
            days = schedule_doc[key]
            break
    out: dict[str, list[int]] = {}
    for day in WEEK:
        starts = {
            minutes
            for slot in days.get(day) or []
            if isinstance(slot, dict) and (minutes := _minutes(slot.get("startTime"))) is not None
        }
        if starts:
            out[day] = sorted(starts)
    return out


def next_slot_start(starts: dict[str, list[int]], now: datetime) -> datetime | None:
    """First slot start strictly after `now` (an aware datetime in the home's time zone)."""
    if not starts:
        return None
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    now_minutes = now.hour * 60 + now.minute
    for offset in range(8):
        for start in starts.get(WEEK[(now.weekday() + offset) % 7], []):
            if offset == 0 and start <= now_minutes:
                continue
            return midnight + timedelta(days=offset, minutes=start)
    return None


def utc_iso(moment: datetime) -> str:
    """Enki's endTime format: UTC, seconds, trailing Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
