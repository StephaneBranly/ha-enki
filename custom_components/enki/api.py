"""Enki API."""

from __future__ import annotations

import aiohttp
import asyncio
import json
from datetime import datetime
from typing import Any, Callable
import time

from .const import (
    ENKI_GET_ALARM_STATUS,
    ENKI_BFF_ITEMS,
    ENKI_CAPABILITY,
    ENKI_HOMES_LIST,
    ENKI_NODE_CAPABILITY,
    ENKI_SCENARIO_LIST_CAPABILITY,
    LOGGER,
    ENKI_OIDC_URL,
    ENKI_URL,
    ENKI_REFERENTIEL_API_KEY,
    ENKI_CREATE_COMMAND_OVERRIDE,
    ENKI_GET_CURRENT_HEATING_POLICY,
    ENKI_GET_HEATING_POLICIES,
    ENKI_GET_SCHEDULE,
    ENKI_SET_HEATING_POLICY,
    HEATING_POLICIES_KEY,
    HEATING_POLICY_KEY,
    HEATING_POLICY_VALUE_KEY,
)
from .heating import (
    DEFAULT_DEROGATION,
    POLICY_INDIVIDUAL_SCHEDULE,
    POLICY_MANUAL,
    SCHEDULE_POLICIES,
    SETPOINT_CAPABILITY,
    enabled_policies,
    is_heater,
    next_slot_start,
    timeslot_starts,
    utc_iso,
)

proxy = None

class API:
    """Class for Enki API."""

    def __init__(self, user: str, pwd: str) -> None:
        """Initialise."""
        self.user = user
        self.pwd = pwd

    @property
    def controller_name(self) -> str:
        """Return the name of the controller."""
        return self.user

    async def check_connected(self) -> bool:
        """Tell if token is still valid"""
        if not hasattr(self, '_access_token') or time.time()>self._tokenExpiresTime:
            await self.connect()
        return True

    async def connect(self) -> bool:
        """Connect to the Enki API."""
        try:
            async with aiohttp.ClientSession() as session, session.request(
                method="POST",
                url=ENKI_OIDC_URL,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type":"password",
                    "client_id": "enki-front",
                    "username": self.user,
                    "password": self.pwd},
                proxy=proxy,) as resp:

                    if resp.status == 200:
                        response = await resp.json()
                        self._access_token = response["access_token"]
                        self._refresh_token = response["refresh_token"]
                        self._token_type = response["token_type"]
                        tokenExpiresTime = time.time() + response["expires_in"]
                        self._tokenExpiresTime = tokenExpiresTime
                        return True
                    else:
                        response = await resp.text()
                        LOGGER.error("Error connecting to api. status %s, response %s", resp.status, str(response))
                        raise APIAuthError("Error connecting to api. Invalid username or password.")
        except APIAuthError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise APIConnectionError("Error connecting to api : " + repr(err)) from err
        except Exception as err:
            raise APIConnectionError("Unexpected error connecting to api : " + repr(err)) from err

# *******************************************************
    async def get_homes(self):
        """Get list of homes."""
        response = await self.query_endpoint(None, None, ENKI_HOMES_LIST)
        homes = []
        for home in response["items"]:
            homes.append(home["id"])
        return homes

    def merge_properties(self, device: dict[str, Any], properties: dict[str, Any] | None) -> None:
        if not properties:
            return
        for prop in properties:
            if prop != "id":
                device[prop] = properties[prop]

    async def get_items_in_section_for_home(self, home_id) -> list[dict[str, Any]]:
        """Get sections in home."""
        devices = []
        response = await self.query_endpoint(home_id, None, ENKI_BFF_ITEMS)
           
        for section in response["sections"]:
            for item in section["items"]:
                if 'deviceId' in item["metadata"].keys():
                    ### PHYSICAL DEVICE
                    device = {
                        "integrationType": "physicalDevice",
                        "homeId": home_id,
                        "deviceId": item["metadata"]["deviceId"],
                        "nodeId": item["metadata"]["nodeId"],
                        "deviceType": item["metadata"].get("deviceType"),
                        "mainChangeCapabilityId": item["metadata"].get("mainChangeCapabilityId"),
                        "mainCheckCapabilityId": item["metadata"].get("mainCheckCapabilityId"),
                        "mainChangeCapabilityEndpoints": [
                            endpoint.get("id")
                            for endpoint in item["metadata"].get("mainChangeCapability", {}).get("endpoints", [])
                            if endpoint.get("id") is not None
                        ] if item["metadata"].get("mainChangeCapability") is not None else [],
                        "deviceName": item["title"]["label"],
                        "state": item["state"],
                        "isEnabled": item["isEnabled"],
                    }
                    node_info = await self.get_node(home_id, device.get("nodeId"))
                    self.merge_properties(device, node_info)
                elif item['template'] == 'SECURITY':
                    device = {
                        "integrationType": "security",
                        "homeId": home_id,
                        "deviceId": None,
                        "modelNumber": "Enki Security",
                        "nodeId": item["metadata"]["securityId"],
                        "deviceName": 'Security',
                        "state": item["state"],
                        "isEnabled": item["isEnabled"],
                    }
                else:
                    continue

                devices.append(device)
                await self.refresh_node(device)
        return devices
        

    async def load_scenarios(self, home_id: str) -> list[dict[str, Any]]:
        """Get scenarios in home."""
        response = await self.query_endpoint(home_id, None, ENKI_SCENARIO_LIST_CAPABILITY)
        scenarios = []
        for item in response.get("items", []):
            scenario = {
                "integrationType": "scenario",
                "homeId": home_id,
                "scenarioId": item.get("id"),
                "scenarioName": item.get("label"),
                "isEnabled": item.get("enabled"),
            }
            scenarios.append(scenario)
        return scenarios
    
    async def refresh_node(self, device): 
        """Update device details"""

        home_id = device.get('homeId', None)

        if device.get('integrationType', None) == 'scenarios':
            scenarios = await self.load_scenarios(home_id)
            self.merge_properties(device, { 'scenarios':  scenarios})
            return device

        if device.get('integrationType', None) == 'security':
            values = await self.query_endpoint(device.get("homeId"), device.get("nodeId"), ENKI_GET_ALARM_STATUS)
            self.merge_properties(device, {ENKI_GET_ALARM_STATUS.name: values})
            return device
        
        node_id = device.get('nodeId', None)
        
        node_info = await self.get_node(home_id, node_id)
        self.merge_properties(device, node_info)

        if not device.get("isEnabled"):
            return device
        
        device_info = await self.get_device(device.get("deviceId"))
        self.merge_properties(device, device_info)

        capabilities = _capabilities_set(device)

        for enki_capability in ENKI_CAPABILITY.__subclasses__():
            if enki_capability.name in capabilities and self.get_method(enki_capability) == 'get':
                try:
                    values = await self.query_endpoint(device.get("homeId"), device.get("nodeId"), enki_capability)
                    self.merge_properties(device, {enki_capability.name: values})
                except Exception as err:
                    LOGGER.error("Error refreshing device %s for capability %s: %s", device, enki_capability.name, repr(err))
                    continue

        if is_heater(capabilities):
            await self._refresh_heating_policy(device)

        return device

    async def _refresh_heating_policy(self, device: dict[str, Any]) -> None:
        """Read the radiator's active policy (and, once, the policies it offers)."""
        home_id, node_id = device.get("homeId"), device.get("nodeId")
        try:
            if HEATING_POLICIES_KEY not in device:
                policies = await self.query_endpoint(home_id, node_id, ENKI_GET_HEATING_POLICIES)
                device[HEATING_POLICIES_KEY] = enabled_policies(policies)
            current = await self.query_endpoint(home_id, node_id, ENKI_GET_CURRENT_HEATING_POLICY)
            current = current if isinstance(current, dict) else {}
            device[HEATING_POLICY_KEY] = current.get("type")
            # A MANUAL policy carries its setpoint: radiators that advertise no
            # check_thermostat_target_temperature still get a target this way.
            device[HEATING_POLICY_VALUE_KEY] = (current.get("state") or {}).get("value")
        except Exception as err:  # noqa: BLE001 - a radiator without policies keeps working
            LOGGER.debug("No heating policy for %s: %s", node_id, repr(err))
            device.setdefault(HEATING_POLICIES_KEY, {})
            device[HEATING_POLICY_KEY] = None

    async def set_heating_policy(
        self, device: dict[str, Any], policy: str, temperature: float | None = None
    ) -> None:
        """Switch a radiator's policy; MANUAL may carry its setpoint.

        INDIVIDUAL_SCHEDULE is refused (400) without the schedule it follows:
        its id goes in `value`.
        """
        value: Any = temperature
        if policy == POLICY_INDIVIDUAL_SCHEDULE:
            value = (device.get(HEATING_POLICIES_KEY) or {}).get(policy, {}).get("scheduleId")
        await self.query_endpoint(
            device.get("homeId"),
            device.get("nodeId"),
            ENKI_SET_HEATING_POLICY,
            {
                "type": policy,
                "capabilityId": SETPOINT_CAPABILITY if temperature is not None else None,
                "value": value,
            },
        )

    async def set_thermostat_target_temperature(
        self, device: dict[str, Any], temperature: float, now: datetime
    ) -> None:
        """Set a radiator setpoint the way the Enki app does.

        On a schedule: a DEROGATION until the schedule's next slot (24 h when the
        timeslots cannot be read), after which the schedule resumes. Otherwise a
        MANUAL policy carrying the value: a derogation on a MANUAL radiator is
        accepted and ignored (seen on a Noirot).
        """
        policy = device.get(HEATING_POLICY_KEY)
        if policy not in SCHEDULE_POLICIES and device.get(HEATING_POLICIES_KEY):
            await self.set_heating_policy(device, POLICY_MANUAL, temperature)
            return
        end = await self._derogation_end(device, policy, now)
        await self.query_endpoint(
            device.get("homeId"),
            None,
            ENKI_CREATE_COMMAND_OVERRIDE,
            {
                "homeId": device.get("homeId"),
                "nodeId": device.get("nodeId"),
                "type": "DEROGATION",
                "capabilityId": SETPOINT_CAPABILITY,
                "value": temperature,
                "endTime": utc_iso(end),
            },
        )

    async def _derogation_end(
        self, device: dict[str, Any], policy: str | None, now: datetime
    ) -> datetime:
        """Start of the running schedule's next slot, or now + 24 h."""
        schedule_id = (
            (device.get(HEATING_POLICIES_KEY) or {}).get(POLICY_INDIVIDUAL_SCHEDULE, {}).get("scheduleId")
            if policy == POLICY_INDIVIDUAL_SCHEDULE
            else None
        )
        if schedule_id:
            try:
                schedule = await self.query_endpoint(device.get("homeId"), schedule_id, ENKI_GET_SCHEDULE)
                if end := next_slot_start(timeslot_starts(schedule), now):
                    return end
            except Exception as err:  # noqa: BLE001 - fall back to a fixed derogation
                LOGGER.debug("Schedule %s unreadable: %s", schedule_id, repr(err))
        return now + DEFAULT_DEROGATION

    async def get_node(self, home_id, node_id):
        """Get details on a node."""
        return await self.query_endpoint(home_id, node_id, ENKI_NODE_CAPABILITY)

    async def get_device(self, id):
        """Get details on a device."""
        await self.check_connected()
        async with aiohttp.ClientSession() as session, session.request(
            method="GET",
            url=f"{ENKI_URL}/api-enki-referentiel-agg-prod/v1/devices/{id}",
            headers={"Authorization": f"{self._token_type} {self._access_token}",
                    "X-Gateway-APIKey": ENKI_REFERENTIEL_API_KEY},
            proxy=proxy,) as resp:

                if resp.status == 200:
                    response = await resp.json()
                    return response

                else:
                    response = await resp.text()
                    if resp.status == 404:
                        LOGGER.debug("Device not found on get_device. status %s, response %s", resp.status, str(response))
                        return {}
                    LOGGER.error("Error on get_device. status %s, response %s", resp.status, str(response))
                    raise ValueError("bad credentials")
                
    def get_api_name(self, capability: ENKI_CAPABILITY):
        if capability.api_name:
            return capability.api_name
        if capability.name is None:
            return None
        return capability.name.replace('_', '-')
    
    def get_method(self, capability: ENKI_CAPABILITY):
        if capability.method:
            return capability.method
        if not capability.name:
            return 'get'
        if capability.name.__contains__('check'):
            return 'get'
        if capability.name.__contains__('change'):
            return 'post'
        if capability.name.__contains__('switch'):
            return 'post'
        if capability.name.__contains__('activate'):
            return 'post'
        return 'get'
    
    def get_full_endpoint(self, capability: ENKI_CAPABILITY, home_id: str | None, node_id: str | None):
        endpoint_path = capability.path
        if capability_name := self.get_api_name(capability):
            endpoint_path = endpoint_path.replace('<capability>', capability_name)
        if home_id:
            endpoint_path = endpoint_path.replace('<home_id>', home_id)
        if node_id:
            endpoint_path = endpoint_path.replace('<node_id>', node_id)
        return f"{ENKI_URL}{endpoint_path}"

    async def query_endpoint(
        self,
        home_id: str | None,
        node_id: str | None,
        capability: ENKI_CAPABILITY,
        data: dict | None = None,
        get_previous_value: ENKI_CAPABILITY | None = None,
        on_success: Callable[[], None] | None = None,
        params: dict[str, Any] | None = None,
    ):
        """Query a capability endpoint.

        ``params`` are sent as URL query parameters. The power API uses
        ``endpoints=<id>`` to address a single endpoint of a multi-endpoint device.
        """
        await self.check_connected()
        endpoint_url = self.get_full_endpoint(capability, home_id, node_id)

        if get_previous_value is not None and data is not None:
            new_data = (await self.query_endpoint(home_id, node_id, get_previous_value)).get("lastReportedValue", {})
            new_data.update(data)
            data = new_data

        method = self.get_method(capability)

        headers = {
            "Authorization": f"{self._token_type} {self._access_token}",
            "X-Gateway-APIKey": capability.x_api_key,
        }
        if home_id:
            headers['homeId'] = home_id
        async with aiohttp.ClientSession() as session, session.request(
             method=method,
             url=endpoint_url,
             headers=headers,
             params=params,
             proxy=proxy,
             json=data) as resp:
                if resp.ok:
                    if method == 'get':
                        response = await resp.text()
                        if not response.strip():
                            return {}
                        try:
                            return json.loads(response)
                        except json.JSONDecodeError:
                            LOGGER.warning("Non-JSON response on %s. status %s, response %s", capability.name, resp.status, str(response))
                            return {}
                    else:
                        response = await resp.text()
                        if on_success is not None:
                            on_success()
                    return response
                    
                else:
                    response = await resp.text()
                    LOGGER.error(f"Error on {capability.name}. status {resp.status}, response {str(response)}")

                    if resp.status == 404:
                        # to do log
                        return {}
                    # to do meilleur retour
                    raise ValueError("bad credentials") # to do, revoir cette valeur de retour

    async def get_devices(self) -> list[dict[str, Any]]:
        """Get devices on api."""
        homes = await self.get_homes()
        devices = []
        for home in homes:
            devices.extend(await self.get_items_in_section_for_home(home))
            scenarios_device = {"integrationType": "scenarios",
                    "homeId": home,
                    "nodeId": 'scenarios',
                    "deviceId": 'scenarios',
                    "modelNumber": "Enki Scenarios",
                    "deviceName": 'Scenarios',
                    "isEnabled": True,}
            devices.append(scenarios_device)
            await self.refresh_node(scenarios_device)

        return devices

class APIAuthError(Exception):
    """Exception class for auth error."""

class APIConnectionError(Exception):
    """Exception class for connection error."""


def _capabilities_set(device: dict[str, Any]) -> set[str]:
    """Return capabilities as a normalized string set."""
    capabilities = device.get("capabilities")
    if isinstance(capabilities, list):
        return {capability for capability in capabilities if isinstance(capability, str)}
    if isinstance(capabilities, dict):
        return set(capabilities.keys())
    return set()
