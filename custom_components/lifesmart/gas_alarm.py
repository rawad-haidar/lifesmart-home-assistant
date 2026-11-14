"""Gas-leak alarm binary sensor for LifeSmart gas sensors (SL_SC_CP / SL_SC_CH).

Spec: P1 type%2==1 means the gas concentration is above the alarm threshold.
The upstream integration only kept this as an attribute of the P1 sensor.
"""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo

from .const import (
    DEVICE_DATA_KEY,
    DEVICE_ID_KEY,
    DEVICE_NAME_KEY,
    DEVICE_TYPE_KEY,
    DEVICE_VERSION_KEY,
    GAS_SENSOR_TYPES,
    HUB_ID_KEY,
    LIFESMART_SIGNAL_UPDATE_ENTITY,
    MANUFACTURER,
)
from .runtime_data import LifeSmartAvailabilityMixin


def build_gas_alarms(devices, exclude_devices, exclude_hubs):
    return [
        GasAlarm(d)
        for d in devices
        if d[DEVICE_TYPE_KEY] in GAS_SENSOR_TYPES
        and "P1" in d.get(DEVICE_DATA_KEY, {})
        and d[DEVICE_ID_KEY] not in exclude_devices
        and d[HUB_ID_KEY] not in exclude_hubs
    ]


class GasAlarm(LifeSmartAvailabilityMixin, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_name = "Gas"
    _attr_device_class = BinarySensorDeviceClass.GAS

    def __init__(self, device):
        from . import generate_entity_id

        self._raw = device
        self._hub_id = device[HUB_ID_KEY]
        self._device_id = device[DEVICE_ID_KEY]
        self._attr_unique_id = f"gas_{self._hub_id}_{self._device_id}_alarm".lower()
        # The hub dispatches P1 updates on the P1 sensor's id.
        self._signal_id = generate_entity_id(
            device[DEVICE_TYPE_KEY], self._hub_id, self._device_id, "P1"
        )
        self._apply(device[DEVICE_DATA_KEY]["P1"])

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

    def _apply(self, io: dict) -> None:
        t = io.get("type")
        try:
            self._attr_is_on = int(str(t), 0) % 2 == 1
        except (TypeError, ValueError):
            self._attr_is_on = None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{LIFESMART_SIGNAL_UPDATE_ENTITY}_{self._signal_id}",
                self._handle_update,
            )
        )

    async def _handle_update(self, data) -> None:
        if data:
            self._apply(data)
            self.async_write_ha_state()
