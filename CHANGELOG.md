# Changelog

## 1.2.3

- Package the supplied working integration under `custom_components/lifesmart` for HACS/manual installation.
- Add install links, English config-flow strings, package validation and upstream license/attribution.
- Point maintenance links at this installation repository.
- Parenthesize the multi-exception handler in `switch.py` for Python 3.12+ compatibility.
- Exclude compiled caches and hidden SMB backup/deletion files.

No device implementation behavior was intentionally changed. Live hardware validation is still required.
