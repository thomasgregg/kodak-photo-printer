import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("protocol", ROOT / "custom_components/kodak_photo_printer/protocol.py")
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)
raw = {k: bytes.fromhex(v) for k, v in json.loads(Path(__file__).with_name("packets.json").read_text()).items()}


class ProtocolTests(unittest.TestCase):
    def test_idle(self):
        result = protocol.decode_status(raw["status"])
        self.assertEqual((result["operation"], result["printer_fault"], result["model_code"]), (0, "none", 6))
        self.assertIsNone(result["print_pass"])

    def test_history(self):
        after = protocol.decode_statistics(raw["after"])
        self.assertEqual(after["next_buffer_index"], 4)
        self.assertEqual(len(after["history"]), 4)
        self.assertEqual(after["history"][-1]["transfer_time"], 63)
        self.assertEqual(after["history"][-1]["print_time"], 75)
        self.assertEqual(after["history"][-1]["jpg_size"], 972047)

    def test_delta(self):
        before, after = [protocol.decode_statistics(raw[k])["counters"] for k in ("before", "after")]
        self.assertEqual(len(after), 29)
        self.assertEqual(after["success"] - before["success"], 1)
        self.assertEqual(after["bluetooth_prints"] - before["bluetooth_prints"], 1)
        self.assertEqual(after["usb_prints"], 0)

    def test_ambiguous_layout(self):
        p = bytearray(raw["after"])
        p[64] = 2
        self.assertFalse(protocol.decode_statistics(p)["history_complete"])

    def test_index_first(self):
        p = raw["after"]
        swapped = bytearray(p[:64] + p[-1:] + p[64:-1])
        swapped[-1] = 255  # Non-index byte in the last slot disambiguates this layout.
        result = protocol.decode_statistics(swapped)
        self.assertEqual(result["history_layout"], "android_index_first")
        self.assertEqual(result["history"][3]["print_time"], 75)

    def test_truncation(self):
        self.assertFalse(protocol.decode_statistics(raw["after"][:70])["history_complete"])
        for decoder, size in ((protocol.decode_statistics, 64), (protocol.decode_info, 342), (protocol.decode_status, 3)):
            with self.assertRaises(ValueError):
                decoder(bytes(size))

    def test_faults_and_stages(self):
        for code, fault in protocol.FAULTS.items():
            self.assertEqual(protocol.decode_status(bytes((6, 0, 7, code)))["printer_fault"], fault)
        for stage, name in protocol.PASSES.items():
            self.assertEqual(protocol.decode_status(bytes((6, 1, stage, 0)))["print_pass"], name)
        self.assertEqual(protocol.decode_status(bytes((6, 0, 7, 255)))["printer_fault"], "unknown")
