"""电气模型的契约测试。

这些测试不依赖嘉立创EDA 客户端，任何机器上都能跑：
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor.model import Board, Net, Part, validate  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "case_a" / "board.json"


def load_fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


class TestValidate(unittest.TestCase):
    def test_fixture_is_valid(self):
        self.assertEqual(validate(load_fixture()), [])

    def test_rejects_wrong_schema(self):
        data = load_fixture()
        data["schema"] = "something/else"
        problems = validate(data)
        self.assertTrue(any("schema" in p for p in problems))

    def test_rejects_duplicate_designator(self):
        data = load_fixture()
        data["parts"].append({"designator": "U1", "value": "dup"})
        problems = validate(data)
        self.assertTrue(any("位号重复" in p for p in problems))

    def test_rejects_unknown_designator_in_net(self):
        data = load_fixture()
        data["nets"][0]["pins"].append("U9.1")
        problems = validate(data)
        self.assertTrue(any("不存在的位号" in p for p in problems))

    def test_rejects_bad_pin_format(self):
        data = load_fixture()
        data["nets"][0]["pins"].append("U1")
        problems = validate(data)
        self.assertTrue(any("引脚格式" in p for p in problems))

    def test_rejects_empty_parts(self):
        data = load_fixture()
        data["parts"] = []
        problems = validate(data)
        self.assertTrue(any("parts" in p for p in problems))


class TestBoard(unittest.TestCase):
    def setUp(self):
        self.board = Board.from_dict(load_fixture())

    def test_summary_counts(self):
        summary = self.board.summary()
        self.assertEqual(summary["parts"], 19)
        self.assertEqual(summary["nets"], 13)
        self.assertEqual(summary["mcu"], "U1")
        self.assertIn("3V3", summary["power_nets"])

    def test_net_of_pin(self):
        net = self.board.net_of_pin("U1.58")
        self.assertIsNotNone(net)
        self.assertEqual(net.name, "I2C_SCL")

    def test_pin_without_net(self):
        self.assertIsNone(self.board.net_of_pin("U1.99"))

    def test_no_unconnected_parts(self):
        self.assertEqual(self.board.summary()["unconnected_parts"], [])

    def test_roundtrip(self):
        tmp = ROOT / "tests" / "fixtures" / "_roundtrip.json"
        try:
            self.board.save(tmp)
            again = Board.load(tmp)
            self.assertEqual(again.to_dict(), self.board.to_dict())
        finally:
            tmp.unlink(missing_ok=True)

    def test_net_dedupes_pins(self):
        net = Net(name="X", pins=["U1.1", "U1.1", "R1.2"])
        self.assertEqual(net.pins, ["U1.1", "R1.2"])

    def test_part_is_mcu(self):
        self.assertTrue(Part(designator="U1", device="STM32F103RCT6").is_mcu)
        self.assertFalse(Part(designator="R1", device="RES").is_mcu)


if __name__ == "__main__":
    unittest.main()
