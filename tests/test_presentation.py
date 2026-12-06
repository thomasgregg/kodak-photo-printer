"""Check presentation and event transitions without a running Bluetooth adapter."""
import importlib
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/kodak_photo_printer"
pkg = types.ModuleType("kodak_test_pkg")
pkg.__path__ = [str(ROOT)]
sys.modules[pkg.__name__] = pkg
catalog = importlib.import_module("kodak_test_pkg.catalog")


class PresentationTests(unittest.TestCase):
    def test_presentation(self):
        names = json.loads((ROOT / "translations/en.json").read_text())["entity"]["sensor"]
        self.assertEqual(len(names), len(catalog.FIELDS))
        for field in catalog.FIELDS:
            self.assertEqual(names[field.id]["name"], field.title)
            if field.enabled:
                self.assertFalse(field.diagnostic)
        self.assertNotIn("status_printer_fault", names)
        self.assertEqual(sum(f.enabled for f in catalog.FIELDS), 11)

    def test_observed_fault_changes(self):
        events = []
        class Base:
            def _handle_coordinator_update(self):
                pass
        class Event:
            def _trigger_event(self, kind, data):
                events.append((kind, data["fault_code"]))
        def module(**attrs):
            m = types.ModuleType("stub")
            m.__dict__.update(attrs)
            return m
        with patch.dict(sys.modules, {"homeassistant.components.event": module(EventEntity=Event),
                                      "homeassistant.core": module(callback=lambda f: f),
                                      "kodak_test_pkg.entity": module(KodakEntity=Base)}):
            cls = importlib.import_module("kodak_test_pkg.event").FaultChange
        entity = cls()
        entity.previous_code = None
        c = entity.coordinator = types.SimpleNamespace(snapshot={})
        for fresh, code in [(True,0),(True,2),(True,2),(False,0),(True,2),(True,0)]:
            c.fresh = fresh
            c.snapshot.update(last_read="sample", status={"error":code, "printer_fault":str(code)})
            entity._handle_coordinator_update()
        self.assertEqual(events, [("fault_reported", 2), ("fault_cleared", 0)])
