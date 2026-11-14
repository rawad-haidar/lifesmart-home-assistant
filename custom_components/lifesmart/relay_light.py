"""On/off light entities for LifeSmart wall-switch relays (POLAR BS, MJ series).

Same commands and push updates as the switch platform; only the HA domain
changes to `light`, so these gangs show up as lights everywhere in HA.
"""
from __future__ import annotations

import logging

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo

from .const import (
    DEVICE_DATA_KEY,
    DEVICE_ID_KEY,
    DEVICE_NAME_KEY,
    DEVICE_TYPE_KEY,
    DEVICE_VERSION_KEY,
    HUB_ID_KEY,
    LIFESMART_SIGNAL_UPDATE_ENTITY,
    MANUFACTURER,
    RELAY_LIGHT_TYPES,
    switch_ports_for,
)
from .entity_names import resolve_channel_name
from .runtime_data import LifeSmartAvailabilityMixin

_LOGGER = logging.getLogger(__name__)


def _is_on_type(value) -> bool:
    try:
        return int(str(value), 0) % 2 == 1
    except (TypeError, ValueError):
        return False


def build_relay_lights(devices, exclude_devices, exclude_hubs, client):
    from . import LifeSmartDevice

    entities = []
    for device in devices:
        device_type = device[DEVICE_TYPE_KEY]
        if (
            device_type not in RELAY_LIGHT_TYPES
            or device[DEVICE_ID_KEY] in exclude_devices
            or device[HUB_ID_KEY] in exclude_hubs
        ):
            continue
        ha_device = LifeSmartDevice(device, client)
        ports = switch_ports_for(device_type)
        for key, io in device[DEVICE_DATA_KEY].items():
            if key in ports:
                entities.append(LifeSmartRelayLight(ha_device, device, key, io, client))
    return entities


class LifeSmartRelayLight(LifeSmartAvailabilityMixin, LightEntity):
    """One relay gang exposed as an on/off light."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}

    def __init__(self, device, raw_device_data, sub_device_key, sub_device_data, client):
        from . import configure_entity_identity, generate_entity_id

        self._device = device
        self._client = client
        self.raw_device_data = raw_device_data
        self.device_type = raw_device_data[DEVICE_TYPE_KEY]
        self.hub_id = raw_device_data[HUB_ID_KEY]
        self.device_id = raw_device_data[DEVICE_ID_KEY]
        self.sub_device_key = sub_device_key
        self._attr_name = resolve_channel_name(
            sub_device_data.get(DEVICE_NAME_KEY, ""), sub_device_key
        )
        # Same id/signal as the switch platform, so push updates keep working.
        configure_entity_identity(
            self,
            generate_entity_id(
                self.device_type, self.hub_id, self.device_id, sub_device_key
            ),
        )
        self._attr_is_on = _is_on_type(sub_device_data.get("type"))

    @property
    def device_info(self) -> DeviceInfo:
        from . import device_identifier, device_via_info

        return DeviceInfo(
            identifiers={device_identifier(self.hub_id, self.device_id)},
            name=self.raw_device_data[DEVICE_NAME_KEY],
            manufacturer=MANUFACTURER,
            model=self.device_type,
            sw_version=self.raw_device_data.get(DEVICE_VERSION_KEY),
            **device_via_info(self.raw_device_data, self.hub_id),
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{LIFESMART_SIGNAL_UPDATE_ENTITY}_{self.unique_id}",
                self._update_state,
            )
        )

    async def _update_state(self, data) -> None:
        if data is not None:
            self._attr_is_on = _is_on_type(data.get("type"))
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs):
        if (
            await self._client.turn_on_light_swith_async(
                self.sub_device_key, self.hub_id, self.device_id
            )
            == 0
        ):
            self._attr_is_on = True
            self.async_write_ha_state()
        else:
            _LOGGER.warning("Turn on failed for %s %s", self.device_id, self.sub_device_key)

    async def async_turn_off(self, **kwargs):
        if (
            await self._client.turn_off_light_swith_async(
                self.sub_device_key, self.hub_id, self.device_id
            )
            == 0
        ):
            self._attr_is_on = False
            self.async_write_ha_state()
        else:
            _LOGGER.warning("Turn off failed for %s %s", self.device_id, self.sub_device_key)
