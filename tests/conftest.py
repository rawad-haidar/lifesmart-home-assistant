"""Load the local client without a Home Assistant install.

The command watchdog only needs asyncio. When Home Assistant is not
installed, stub the few modules the client imports at load time, and load
the client module without running the integration's __init__.py.
"""

from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path
from unittest import mock

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "lifesmart"

try:
    import homeassistant  # noqa: F401
except ImportError:
    for name in (
        "homeassistant",
        "homeassistant.components",
        "homeassistant.components.climate",
        "homeassistant.components.network",
        "homeassistant.const",
        "homeassistant.core",
    ):
        sys.modules[name] = mock.MagicMock(name=name)

if "custom_components.lifesmart" not in sys.modules:
    root = types.ModuleType("custom_components")
    root.__path__ = [str(PACKAGE_DIR.parent)]
    package = types.ModuleType("custom_components.lifesmart")
    package.__path__ = [str(PACKAGE_DIR)]
    sys.modules.setdefault("custom_components", root)
    sys.modules["custom_components.lifesmart"] = package

local_client = importlib.import_module(
    "custom_components.lifesmart.lifesmart_client_local"
)


def pytest_pyfunc_call(pyfuncitem):
    """Run `async def` tests on a fresh event loop (no pytest-asyncio needed)."""
    import asyncio
    import inspect

    if not inspect.iscoroutinefunction(pyfuncitem.obj):
        return None
    names = pyfuncitem._fixtureinfo.argnames
    kwargs = {name: pyfuncitem.funcargs[name] for name in names}
    asyncio.run(pyfuncitem.obj(**kwargs))
    return True
