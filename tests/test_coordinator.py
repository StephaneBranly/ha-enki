"""Tests for the per-device refresh interval of the Enki coordinator."""

from unittest.mock import MagicMock, patch

from custom_components.enki.coordinator import EnkiCoordinator


def _coordinator(node_id, overrides):
    # Skip DataUpdateCoordinator.__init__, which needs a running Home Assistant.
    coordinator = EnkiCoordinator.__new__(EnkiCoordinator)
    coordinator.hass = MagicMock()
    coordinator.device = {"nodeId": node_id}
    coordinator.node_id = node_id
    coordinator.poll_interval = 60
    coordinator._device_interval_overrides = overrides
    coordinator._device_interval_store = MagicMock()
    coordinator._device_refresh_unsub = None
    return coordinator


def test_set_interval_only_updates_this_device():
    """Changing one device keeps the other overrides, keyed by node id."""
    overrides = {"other": 30}
    coordinator = _coordinator("radiator", overrides)

    with patch.object(EnkiCoordinator, "_reschedule_device_update") as reschedule:
        coordinator.set_device_update_interval(15)

    assert overrides == {"other": 30, "radiator": 15}
    assert coordinator._device_interval_overrides is overrides
    assert coordinator.get_device_update_interval() == 15
    reschedule.assert_called_once_with(15)
    coordinator.hass.async_create_task.call_args.args[0].close()


def test_set_interval_keeps_minimum_of_ten_seconds():
    """Values under 10 s are raised to 10 s before being saved."""
    overrides = {}
    coordinator = _coordinator("radiator", overrides)

    with patch.object(EnkiCoordinator, "_reschedule_device_update"):
        coordinator.set_device_update_interval(3)

    assert overrides == {"radiator": 10}
    coordinator.hass.async_create_task.call_args.args[0].close()
