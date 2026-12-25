"""Remove registry entries the integration no longer creates."""

from __future__ import annotations

import logging

from .const import (
    DEVICE_DATA_KEY,
    DEVICE_ID_KEY,
    DEVICE_TYPE_KEY,
    DOMAIN,
    GENERIC_CONTROLLER_BINARY_PORTS,
    HUB_ID_KEY,
    RELAY_LIGHT_TYPES,
    switch_ports_for,
)

_LOGGER = logging.getLogger(__name__)


def remove_stale_entities(ent_reg, entry_id, devices, make_unique_id) -> list[str]:
    """Remove leftovers of two entity kinds that are no longer created.

    * SL_P status inputs P5-P7, once binary sensors (see
      binary_sensor._generic_controller_inputs_active).
    * Wall-switch relays that were switches before they became lights. The old
      switch is removed only when its light is registered.

    Entries are matched by exact platform and unique ID, and must belong to
    this config entry, so no other entity can be removed.
    """
    removed = []

    def lookup(platform, unique_id):
        entity_id = ent_reg.async_get_entity_id(platform, DOMAIN, unique_id)
        entry = ent_reg.async_get(entity_id) if entity_id else None
        return entry if entry and entry.config_entry_id == entry_id else None

    for device in devices:
        device_type = device.get(DEVICE_TYPE_KEY)
        if device_type == "SL_P":
            platform, ports = "binary_sensor", GENERIC_CONTROLLER_BINARY_PORTS
        elif device_type in RELAY_LIGHT_TYPES:
            platform, ports = "switch", switch_ports_for(device_type)
        else:
            continue
        for port in ports:
            if port not in device.get(DEVICE_DATA_KEY, {}):
                continue
            unique_id = make_unique_id(
                device_type, device[HUB_ID_KEY], device[DEVICE_ID_KEY], port
            )
            entry = lookup(platform, unique_id)
            if entry is None:
                continue
            if platform == "switch" and lookup("light", unique_id) is None:
                continue
            ent_reg.async_remove(entry.entity_id)
            removed.append(entry.entity_id)

    if removed:
        _LOGGER.info("Removed entities no longer provided: %s", ", ".join(removed))
    return removed
