"""JLCEDA 网表解析的测试。

用一份手工构造的小网表，验证"引脚 → 网络"反推、MCU 识别、电源网判定。
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor.netlist import (  # noqa: E402
    from_jlc_netlist,
    is_mcu_device,
    is_power_net,
    load_netlist_json,
)

SAMPLE = {
    "version": "2.0.0",
    "projectId": "test",
    "components": {
        "aaaa": {
            "props": {
                "Designator": "U1",
                "DeviceName": "STM32F103RCT6",
                "Value": "STM32F103RCT6",
                "FootprintName": "LQFP-64",
                "Supplier Part": "C8323",
            },
            "pinInfoMap": {
                "42": {"number": "42", "name": "PA9", "net": "UART_TX"},
                "43": {"number": "43", "name": "PA10", "net": "UART_RX"},
                "7": {"number": "7", "name": "NRST", "net": "NRST"},
                "19": {"number": "19", "name": "VDD", "net": "3V3"},
                "60": {"number": "60", "name": "BOOT0", "net": ""},
            },
        },
        "bbbb": {
            "props": {"Designator": "R1", "DeviceName": "RES", "Value": "10k"},
            "pinInfoMap": {
                "1": {"number": "1", "net": "NRST"},
                "2": {"number": "2", "net": "3V3"},
            },
        },
        "cccc": {
            "props": {"Designator": "C1", "DeviceName": "CAP", "Value": "100nF"},
            "pinInfoMap": {
                "1": {"number": "1", "net": "NRST"},
                "2": {"number": "2", "net": "GND"},
            },
        },
    },
}


class TestParse(unittest.TestCase):
    def setUp(self):
        self.board = from_jlc_netlist(SAMPLE, name="sample")

    def test_parts(self):
        self.assertEqual(len(self.board.parts), 3)
        self.assertEqual(self.board.parts[0].designator, "U1")
        self.assertEqual(self.board.parts[0].device, "STM32F103RCT6")

    def test_nets_from_pins(self):
        net = self.board.net("NRST")
        self.assertIsNotNone(net)
        self.assertEqual(sorted(net.pins), ["C1.1", "R1.1", "U1.7"])

    def test_empty_net_is_skipped(self):
        # BOOT0 引脚 net 为空字符串，不应产生任何网络
        self.assertNotIn("BOOT0", [n.name for n in self.board.nets])
        self.assertIsNone(self.board.net_of_pin("U1.60"))

    def test_mcu_detected(self):
        self.assertEqual(self.board.mcu, "U1")

    def test_power_net(self):
        self.assertTrue(self.board.net("3V3").power)
        self.assertTrue(self.board.net("GND").power)
        self.assertFalse(self.board.net("NRST").power)

    def test_summary(self):
        summary = self.board.summary()
        self.assertEqual(summary["parts"], 3)
        self.assertEqual(summary["nets"], 5)  # UART_TX, UART_RX, NRST, 3V3, GND


class TestHelpers(unittest.TestCase):
    def test_power_names(self):
        for name in ("GND", "3V3", "5V", "VBUS", "VCC", "VDD", "+3V3", "1V8"):
            self.assertTrue(is_power_net(name), name)
        for name in ("NRST", "UART_TX", "SCL1", "KEY"):
            self.assertFalse(is_power_net(name), name)

    def test_mcu_prefixes(self):
        self.assertTrue(is_mcu_device("STM32F103RCT6"))
        self.assertTrue(is_mcu_device("CH32V203C8T6"))
        self.assertFalse(is_mcu_device("RES"))

    def test_load_plain_netlist(self):
        tmp = ROOT / "tests" / "fixtures" / "_plain.json"
        try:
            tmp.write_text(json.dumps(SAMPLE), encoding="utf-8")
            data = load_netlist_json(tmp)
            self.assertIn("components", data)
        finally:
            tmp.unlink(missing_ok=True)

    def test_load_wrapped_export(self):
        tmp = ROOT / "tests" / "fixtures" / "_wrapped.json"
        try:
            wrapped = {"netlist": {"JLCEDA": {"text": json.dumps(SAMPLE)}}}
            tmp.write_text(json.dumps(wrapped), encoding="utf-8")
            data = load_netlist_json(tmp)
            self.assertIn("components", data)
        finally:
            tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
