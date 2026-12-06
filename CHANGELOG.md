# Changelog

## 1.2.5

- Local: detect a dead hub connection. After a hub reboot or Wi-Fi drop the TCP session could stay half-open: commands went nowhere and no push arrived until the hub was reloaded. Now TCP keepalive is enabled, a command that gets no reply within 5 s closes the dead session, the listener reconnects, and the command is sent once more.
- Local: a failed write closes the session so it reconnects instead of staying stuck.

## 1.2.4

- Local: keep the logged-in hub's ID. Device discovery overwrote it with the agent of the last discovered endpoint, so with cascaded hubs the hub identity depended on endpoint order, scenes were labelled with the wrong hub and scene/IR commands were rejected.
- Local: read scenes from the connected hub instead of the alphabetically first agent.
- Local: allow SPOT IR endpoints that belong to a cascaded agent.
- NATURE thermostat: powering the panel on now restores its last reported mode (e.g. Heat) instead of showing Auto, and mode changes made while it was off are kept.
- NATURE thermostat: mode, setpoint, temperature and fan are resynced after a local reconnect, so heating automations don't act on stale values.
- ZigBee sensors: fall back to the older µg/m³ constant so a core without `UnitOfDensity` no longer fails to load the whole integration.

## 1.2.3

- Package the supplied working integration under `custom_components/lifesmart` for HACS/manual installation.
- Add install links, English config-flow strings, package validation and upstream license/attribution.
- Point maintenance links at this installation repository.
- Parenthesize the multi-exception handler in `switch.py` for Python 3.12+ compatibility.
- Exclude compiled caches and hidden SMB backup/deletion files.

No device implementation behavior was intentionally changed. Live hardware validation is still required.
