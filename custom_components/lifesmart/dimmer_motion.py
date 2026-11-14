"""LifeSmart SL_SW_DM1 dimmer switch (dynamic dimmer with motion + light sensor).

IOs (LifeSmart device spec):
  P1  dimmed load   type%2==1 on; val = brightness 0-255
                    0x81/1 on, 0x80/0 off, 0xCF(207)/b on+brightness
  P2  indicator LED brightness (settings, not exposed)
  P3  motion        val 1 = motion
  P4  ambient light val = lux
  P5/P6 dimming / dynamic settings (not exposed)
The triac variant (DM1_V2) only has P1/P2; extra entities are created only
when the IO exists.
"""
from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import LIGHT_LUX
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
)
from .runtime_data import LifeSmartAvailabilityMixin

_LOGGER = logging.getLogger(__name__)

DIMMER_MOTION_TYPES = ["SL_SW_DM1"]


def dm_signal(hub_id: str, device_id: str, idx: str) -> str:
    return f"{LIFESMART_SIGNAL_UPDATE_ENTITY}_dm_{hub_id}_{device_id}_{idx}"


def _is_on_type(value) -> bool:
    try:
        return int(str(value), 0) % 2 == 1
    except (TypeError, ValueError):
        return False


def _dm_devices(devices, exclude_devices, exclude_hubs):
    for device in devices:
        if (
            device[DEVICE_TYPE_KEY] in DIMMER_MOTION_TYPES
            and device[DEVICE_ID_KEY] not in exclude_devices
            and device[HUB_ID_KEY] not in exclude_hubs
        ):
            yield device


def build_dm_lights(devices, exclude_devices, exclude_hubs, client):
    from . import LifeSmartDevice

    return [
        DimmerLight(LifeSmartDevice(d, client), d)
        for d in _dm_devices(devices, exclude_devices, exclude_hubs)
        if "P1" in d[DEVICE_DATA_KEY]
    ]


def build_dm_binary_sensors(devices, exclude_devices, exclude_hubs):
    return [
        DimmerMotion(d)
        for d in _dm_devices(devices, exclude_devices, exclude_hubs)
        if "P3" in d[DEVICE_DATA_KEY]
    ]


def build_dm_sensors(devices, exclude_devices, exclude_hubs):
    return [
        DimmerLux(d)
        for d in _dm_devices(devices, exclude_devices, exclude_hubs)
        if "P4" in d[DEVICE_DATA_KEY]
    ]


class _DimmerBase(LifeSmartAvailabilityMixin):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _idx = ""

    def _init_base(self, device, key):
        self._raw = device
        self._hub_id = device[HUB_ID_KEY]
        self._device_id = device[DEVICE_ID_KEY]
        self._attr_unique_id = f"dm_{self._hub_id}_{self._device_id}_{key}".lower()

    @property
    def device_info(self) -> DeviceInfo:
        from . import device_identifier, device_via_info

        return DeviceInfo(
            identifiers={device_identifier(self._hub_id, self._device_id)},
            name=self._raw.get(DEVICE_NAME_KEY),
            manufacturer=MANUFACTURER,
            model=self._raw.get(DEVICE_TYPE_KEY),
            sw_version=self._raw.get(DEVICE_VERSION_KEY),
            **device_via_info(self._raw, self._hub_id),
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                dm_signal(self._hub_id, self._device_id, self._idx),
                self._handle_update,
            )
        )

    async def _handle_update(self, data) -> None:
        if data:
            self._apply(data)
            self.async_write_ha_state()

    def _apply(self, io: dict) -> None:  # pragma: no cover - overridden
        raise NotImplementedError


class DimmerLight(_DimmerBase, LightEntity):
    """P1: the dimmed load."""

    _idx = "P1"
    _attr_name = None  # the light is the device itself
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, ha_device, device):
        self._device = ha_device
        self._init_base(device, "light")
        self._attr_brightness = None
        self._apply(device[DEVICE_DATA_KEY]["P1"])

    def _apply(self, io: dict) -> None:
        if "type" in io:
            self._attr_is_on = _is_on_type(io.get("type"))
        val = io.get("val")
        if isinstance(val, (int, float)) and val > 0:
            self._attr_brightness = max(1, min(255, int(val)))

    async def async_turn_on(self, **kwargs):
        if ATTR_BRIGHTNESS in kwargs:
            brightness = max(1, min(255, int(kwargs[ATTR_BRIGHTNESS])))
            result = await self._device.async_lifesmart_epset("0xCF", brightness, "P1")
            if result == 0:
                self._attr_brightness = brightness
        else:
            result = await self._device.async_lifesmart_epset("0x81", 1, "P1")
        if result == 0:
            self._attr_is_on = True
            self.async_write_ha_state()
        else:
            _LOGGER.warning("Dimmer %s turn on failed", self._device_id)

    async def async_turn_off(self, **kwargs):
        if await self._device.async_lifesmart_epset("0x80", 0, "P1") == 0:
            self._attr_is_on = False
            self.async_write_ha_state()
        else:
            _LOGGER.warning("Dimmer %s turn off failed", self._device_id)


class DimmerMotion(_DimmerBase, BinarySensorEntity):
    """P3: motion detector."""

    _idx = "P3"
    _attr_name = "Motion"
    _attr_device_class = BinarySensorDeviceClass.MOTION

    def __init__(self, device):
        self._init_base(device, "motion")
        self._apply(device[DEVICE_DATA_KEY]["P3"])

    def _apply(self, io: dict) -> None:
        val = io.get("val")
        if isinstance(val, (int, float)):
            self._attr_is_on = val != 0


class DimmerLux(_DimmerBase, SensorEntity):
    """P4: ambient light level."""

    _idx = "P4"
    _attr_name = "Illuminance"
    _attr_device_class = SensorDeviceClass.ILLUMINANCE
    _attr_native_unit_of_measurement = LIGHT_LUX
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, device):
        self._init_base(device, "lux")
        self._apply(device[DEVICE_DATA_KEY]["P4"])

    def _apply(self, io: dict) -> None:
        val = io.get("v", io.get("val"))
        if isinstance(val, (int, float)):
            self._attr_native_value = val
