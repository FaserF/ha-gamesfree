"""Pytest configuration for GamesFree tests."""

from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import MagicMock

if "homeassistant" not in sys.modules:
    try:
        import homeassistant  # noqa: F401
    except ImportError:
        for mod_name in (
            "homeassistant",
            "homeassistant.components",
            "homeassistant.components.frontend",
            "homeassistant.components.http",
            "homeassistant.components.sensor",
            "homeassistant.components.binary_sensor",
            "homeassistant.components.switch",
            "homeassistant.components.button",
            "homeassistant.components.calendar",
            "homeassistant.components.repairs",
            "homeassistant.config_entries",
            "homeassistant.const",
            "homeassistant.core",
            "homeassistant.helpers",
            "homeassistant.helpers.aiohttp_client",
            "homeassistant.helpers.device_registry",
            "homeassistant.helpers.entity_platform",
            "homeassistant.helpers.issue_registry",
            "homeassistant.helpers.selector",
            "homeassistant.helpers.storage",
            "homeassistant.helpers.update_coordinator",
            "voluptuous",
            "croniter",
        ):
            mod = ModuleType(mod_name)
            mod.__getattr__ = lambda _name: MagicMock()  # type: ignore[method-assign]
            sys.modules[mod_name] = mod

if "segno" not in sys.modules:
    try:
        import segno  # noqa: F401
    except ImportError:
        _segno_mod = ModuleType("segno")

        def _fake_make_qr(_data: object, **_kwargs: object) -> MagicMock:
            qr = MagicMock()
            qr.svg_inline.return_value = "<svg/>"
            qr.svg_data_uri.return_value = "data:image/svg+xml;base64,PHN2Zy8+"
            qr.save.side_effect = lambda buf, **_kw: buf.write(b"\x89PNG\r\n\x1a\n")
            return qr

        _segno_mod.make = _fake_make_qr  # type: ignore[attr-defined]
        _segno_mod.make_qr = _fake_make_qr  # type: ignore[attr-defined]
        sys.modules["segno"] = _segno_mod

if "croniter" not in sys.modules:
    try:
        import croniter  # noqa: F401
    except ImportError:
        _croniter_mod = ModuleType("croniter")
        _croniter_mod.croniter = MagicMock()  # type: ignore[attr-defined]
        sys.modules["croniter"] = _croniter_mod
