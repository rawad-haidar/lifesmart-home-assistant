"""Tests for removing registry entries that are no longer created."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

import conftest  # noqa: F401  (sets up the package without Home Assistant)

stale = importlib.import_module("custom_components.lifesmart.stale_entities")


class FakeRegistry:
    def __init__(self, *entries):
        self.entries = {
            f"{platform}.{uid}": SimpleNamespace(
                entity_id=f"{platform}.{uid}", config_entry_id=entry_id
            )
            for platform, uid, entry_id in entries
        }

    def async_get_entity_id(self, platform, domain, unique_id):
        assert domain == "lifesmart"
        key = f"{platform}.{unique_id}"
        return key if key in self.entries else None

    def async_get(self, entity_id):
        return self.entries.get(entity_id)

    def async_remove(self, entity_id):
        del self.entries[entity_id]


def make_uid(device_type, hub, me, port):
    return f"{device_type}_{hub}_{me}_{port}"


def device(cls, ports):
    return {"devtype": cls, "agt": "H", "me": "1", "data": {p: {} for p in ports}}


def run(reg, dev):
    return stale.remove_stale_entities(reg, "e1", [dev], make_uid)


def test_controller_inputs_removed_relays_kept():
    reg = FakeRegistry(
        *(("binary_sensor", f"SL_P_H_1_P{n}", "e1") for n in (5, 6, 7)),
        *(("switch", f"SL_P_H_1_P{n}", "e1") for n in (2, 3, 4)),
        ("sensor", "SL_P_H_1_P1", "e1"),
    )
    assert len(run(reg, device("SL_P", [f"P{n}" for n in range(1, 8)]))) == 3
    assert sorted(reg.entries) == [
        "sensor.SL_P_H_1_P1",
        "switch.SL_P_H_1_P2",
        "switch.SL_P_H_1_P3",
        "switch.SL_P_H_1_P4",
    ]


def test_old_switch_removed_only_when_light_exists():
    reg = FakeRegistry(
        ("switch", "SL_SW_ND2_H_1_P1", "e1"),
        ("light", "SL_SW_ND2_H_1_P1", "e1"),
        ("switch", "SL_SW_ND2_H_1_P2", "e1"),
    )
    run(reg, device("SL_SW_ND2", ["P1", "P2"]))
    assert sorted(reg.entries) == [
        "light.SL_SW_ND2_H_1_P1",
        "switch.SL_SW_ND2_H_1_P2",
    ]


def test_other_types_and_other_config_entries_untouched():
    reg = FakeRegistry(
        ("binary_sensor", "SL_JEMA_H_1_P5", "e1"),
        ("binary_sensor", "SL_P_H_1_P5", "other"),
    )
    assert run(reg, device("SL_JEMA", ["P5"])) == []
    assert run(reg, device("SL_P", ["P5"])) == []
    assert len(reg.entries) == 2
