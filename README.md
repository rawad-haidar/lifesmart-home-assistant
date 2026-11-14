# LifeSmart for Home Assistant — installation edition

A packaged copy of the supplied working LifeSmart custom integration, with local hub and cloud connection modes. Based on [iKaew/hass-lifesmart-addon](https://github.com/iKaew/hass-lifesmart-addon), itself derived from [Blankdlh/hass-lifesmart](https://github.com/Blankdlh/hass-lifesmart). Upstream attribution and the MIT license are retained.

[![Install in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=rawad-haidar&repository=lifesmart-home-assistant&category=integration)

## Install with HACS

1. Click **Install in HACS** above. Add this repository if prompted, with category **Integration**, then download it.
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration → LifeSmart**.
4. Choose **Local** or **Cloud** and enter your connection details.

If the button does not open your Home Assistant, add `https://github.com/rawad-haidar/lifesmart-home-assistant` to HACS custom repositories, category **Integration**.

## Manual installation

Download the repository ZIP and copy **`custom_components/lifesmart`** into your Home Assistant configuration directory, producing:

```text
config/custom_components/lifesmart/manifest.json
config/custom_components/lifesmart/__init__.py
```

Do not nest another `lifesmart` directory inside it. Restart Home Assistant, then add LifeSmart through Devices & services.

## Connection choices

**Local:** Home Assistant must be able to reach the hub on the LAN. The setup flow offers discovered hubs or manual host entry. The default port is `8888`; enter your hub's local password. The integration currently defaults that field to the standard `admin` password, not a stored household credential.

**Cloud:** provide your LifeSmart Open Platform app key/token, account ID/password, and the correct region. Enter these only in the Home Assistant configuration flow. Never commit credentials to this repository or include them in an issue.

Available features depend on the hub and device model. This source includes lights, switches, covers, climate, sensors, binary sensors, buttons, remotes and scenes, plus device-specific support files. Packaging does not certify every model or feature.

## Updating an existing LifeSmart installation

This uses the same integration domain, **`lifesmart`**. Do not install two competing LifeSmart custom integrations at once. Back up the existing `custom_components/lifesmart` folder and Home Assistant configuration first, then replace that folder with this version and restart. Existing configuration entries are intended to remain usable; do not delete them merely to update. Preserve backups until you verify your hub and devices.

## Release 1.2.3

This initial installation release packages the supplied working source (original manifest version 1.2.2). Changes are limited to repository/maintainer metadata, install documentation, packaging checks, English flow strings, and parenthesizing a multi-exception handler for Python 3.12+ syntax compatibility. The original working folder is not modified.

Cache files, compiled Python and hidden SMB deletion/backup files are excluded. No Home Assistant configuration entries or credentials are bundled.

Validation covers Python syntax, JSON metadata, config-flow strings and package layout. Live Home Assistant installation, authentication and hardware behavior have not been retested for this release. It is an initial release, not an official LifeSmart product or a claim of upstream endorsement.

## Diagnostics and support

Use this repository's Issues for this packaged edition. If you provide diagnostics, review them first: this integration's diagnostics can include device identifiers, device names and IO state in addition to redacted credentials.

## License

MIT; see [LICENSE](LICENSE). Original upstream copyright notices and source attribution are retained.
