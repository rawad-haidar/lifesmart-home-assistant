"""Sensors for LifeSmart ZigBee devices (devtype "ZG#...") not covered upstream.

IO definitions from LifeSmart's ZigBee API device table.
"""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant import const as ha_const
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricPotential,
    UnitOfTemperature,
)
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo

from .runtime_data import LifeSmartAvailabilityMixin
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

# UnitOfDensity only exists in newer cores; without this fallback an older
# core fails to import the whole integration, not just these sensors.
if hasattr(ha_const, "UnitOfDensity"):
    UG = ha_const.UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
else:
    UG = ha_const.CONCENTRATION_MICROGRAMS_PER_CUBIC_METER

# devtype -> {io: (name, device_class, unit, divisor)}
ZIGBEE_SENSORS: dict[str, dict[str, tuple]] = {
    # In-wall air quality detector
    "ZG#PMT300-S-ZTN": {
        "T1": ("Temperature", SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, 10),
        "H1": ("Humidity", SensorDeviceClass.HUMIDITY, PERCENTAGE, 10),
        "PM1": ("PM2.5", SensorDeviceClass.PM25, UG, 1),  # IO "PM1" is PM2.5
        "PM(1)1": ("PM1", SensorDeviceClass.PM1, UG, 1),
        "PM(10)1": ("PM10", SensorDeviceClass.PM10, UG, 1),
    },
    # Photoelectric smoke detector
    "ZG#MIR-SM100-E": {
        "BAT1": ("Battery", SensorDeviceClass.BATTERY, PERCENTAGE, 1),
        "V1": ("Battery voltage", SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, 10),
    },
}

# devtype -> {io: (name, device_class)}; on when val != 0
ZIGBEE_BINARY_SENSORS: dict[str, dict[str, tuple]] = {
    "ZG#MIR-SM100-E": {
        "A1": ("Smoke", BinarySensorDeviceClass.SMOKE),
    },
}


def zigbee_signal(hub_id: str, device_id: str, idx: str) -> str:
    """Dispatcher signal used for real-time ZigBee IO updates."""
    return f"{LIFESMART_SIGNAL_UPDATE_ENTITY}_zg_{hub_id}_{device_id}_{idx}"


def build_zigbee_sensors(devices, exclude_devices, exclude_hubs) -> list[SensorEntity]:
    entities: list[SensorEntity] = []
    for device in devices:
        spec = ZIGBEE_SENSORS.get(device.get(DEVICE_TYPE_KEY))
        if (
            not spec
            or device[DEVICE_ID_KEY] in exclude_devices
            or device[HUB_ID_KEY] in exclude_hubs
        ):
            continue
        data = device.get(DEVICE_DATA_KEY, {})
        for idx, (name, dclass, unit, div) in spec.items():
            if idx in data:
                entities.append(ZigbeeSensor(device, idx, name, dclass, unit, div))
    return entities


class ZigbeeSensor(LifeSmartAvailabilityMixin, SensorEntity):
    """One measurement channel of a ZigBee sensor."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, device, idx, name, dclass, unit, divisor):
        self._device = device
        self._idx = idx
        self._div = divisor
        self._hub_id = device[HUB_ID_KEY]
        self._device_id = device[DEVICE_ID_KEY]
        self._attr_name = name
        self._attr_device_class = dclass
        self._attr_native_unit_of_measurement = unit
        safe_idx = "".join(ch for ch in idx.lower() if ch.isalnum())
        self._attr_unique_id = (
            f"sensor.zg_{self._hub_id}_{self._device_id}_{safe_idx}".lower()
        )
        self._set(device.get(DEVICE_DATA_KEY, {}).get(idx, {}))

    @property
    def device_info(self) -> DeviceInfo:
        from . import device_identifier, device_via_info

        return DeviceInfo(
            identifiers={device_identifier(self._hub_id, self._device_id)},
            name=self._device.get(DEVICE_NAME_KEY),
            manufacturer=MANUFACTURER,
            model=self._device.get(DEVICE_TYPE_KEY),
            sw_version=self._device.get(DEVICE_VERSION_KEY),
            **device_via_info(self._device, self._hub_id),
        )

    def _set(self, io: dict) -> None:
        val = io.get("val")
        if isinstance(val, (int, float)):
            self._attr_native_value = round(val / self._div, 1) if self._div != 1 else val
        else:
            v = io.get("v")
            self._attr_native_value = v if isinstance(v, (int, float)) else None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                zigbee_signal(self._hub_id, self._device_id, self._idx),
                self._handle_update,
            )
        )

    async def _handle_update(self, data) -> None:
        if data:
            self._set(data)
            self.async_write_ha_state()


def build_zigbee_binary_sensors(devices, exclude_devices, exclude_hubs):
    entities = []
    for device in devices:
        spec = ZIGBEE_BINARY_SENSORS.get(device.get(DEVICE_TYPE_KEY))
        if (
            not spec
            or device[DEVICE_ID_KEY] in exclude_devices
            or device[HUB_ID_KEY] in exclude_hubs
        ):
            continue
        data = device.get(DEVICE_DATA_KEY, {})
        for idx, (name, dclass) in spec.items():
            if idx in data:
                entities.append(ZigbeeBinarySensor(device, idx, name, dclass))
    return entities


class ZigbeeBinarySensor(LifeSmartAvailabilityMixin, BinarySensorEntity):
    """Alarm channel of a ZigBee sensor (val != 0 means alarm)."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, device, idx, name, dclass):
        self._device = device
        self._idx = idx
        self._hub_id = device[HUB_ID_KEY]
        self._device_id = device[DEVICE_ID_KEY]
        self._attr_name = name
        self._attr_device_class = dclass
        safe_idx = "".join(ch for ch in idx.lower() if ch.isalnum())
        self._attr_unique_id = (
            f"binary_sensor.zg_{self._hub_id}_{self._device_id}_{safe_idx}".lower()
        )
        self._set(device.get(DEVICE_DATA_KEY, {}).get(idx, {}))

    device_info = ZigbeeSensor.device_info

    def _set(self, io: dict) -> None:
        val = io.get("val")
        self._attr_is_on = bool(val) if isinstance(val, (int, float)) else None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                zigbee_signal(self._hub_id, self._device_id, self._idx),
                self._handle_update,
            )
        )

    async def _handle_update(self, data) -> None:
        if data:
            self._set(data)
            self.async_write_ha_state()
