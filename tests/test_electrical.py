"""电气推导与 R1/R5/R6 测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import electrical, rules  # noqa: E402
from boarddoctor.firmware import load_firmware  # noqa: E402
from boarddoctor.model import Board  # noqa: E402
from boarddoctor.source import load_source  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
BOARD = FIXTURES / "case_a" / "board.json"
FW = FIXTURES / "case_a" / "fw-ok.json"


def fresh_board() -> Board:
    return Board.load(BOARD)


def drop(board: Board, designator: str) -> None:
    board.parts = [p for p in board.parts if p.designator != designator]


class TestParsing(unittest.TestCase):
    def test_parse_ohms(self):
        self.assertEqual(electrical.parse_ohms("4.7kΩ"), 4700.0)
        self.assertEqual(electrical.parse_ohms("10k"), 10000.0)
        self.assertEqual(electrical.parse_ohms("100Ω"), 100.0)
        self.assertEqual(electrical.parse_ohms("4R7"), 4.7)
        self.assertIsNone(electrical.parse_ohms("100nF"))
        self.assertIsNone(electrical.parse_ohms(""))

    def test_parse_farads(self):
        self.assertAlmostEqual(electrical.parse_farads("100nF"), 1e-7)
        self.assertAlmostEqual(electrical.parse_farads("1uF"), 1e-6)
        self.assertIsNone(electrical.parse_farads("4.7kΩ"))


class TestDerivation(unittest.TestCase):
    def test_i2c_pullup_found(self):
        board = fresh_board()
        ups = electrical.pullups(board, "I2C_SCL")
        self.assertEqual([p.designator for p, _ in ups], ["R4"])
        self.assertEqual(ups[0][1], 4700.0)

    def test_reset_rc_found(self):
        board = fresh_board()
        self.assertEqual(len(electrical.pullups(board, "NRST")), 1)
        self.assertEqual(len(electrical.caps_to_gnd(board, "NRST")), 1)

    def test_boot0_pulldown(self):
        board = fresh_board()
        self.assertEqual(len(electrical.pulldowns(board, "BOOT0")), 1)


class TestR1R5(unittest.TestCase):
    def setUp(self):
        self.fw = load_firmware(FW)

    def test_correct_board_is_clean(self):
        board = fresh_board()
        self.assertEqual(rules.rule_r5_i2c_pullup(board, self.fw), [])
        self.assertEqual(rules.rule_r1_reset_boot(board, self.fw), [])

    def test_missing_pullup_is_high(self):
        board = fresh_board()
        drop(board, "R4")
        issues = rules.rule_r5_i2c_pullup(board, self.fw)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].severity, "high")
        self.assertIn("I2C_SCL", issues[0].title)

    def test_missing_reset_pullup(self):
        board = fresh_board()
        drop(board, "R3")
        issues = rules.rule_r1_reset_boot(board, self.fw)
        self.assertTrue(any("NRST" in i.title and i.severity == "high" for i in issues))

    def test_missing_reset_cap(self):
        board = fresh_board()
        drop(board, "C1")
        issues = rules.rule_r1_reset_boot(board, self.fw)
        self.assertTrue(any("电容" in i.title for i in issues))

    def test_floating_boot0(self):
        board = fresh_board()
        drop(board, "R2")
        issues = rules.rule_r1_reset_boot(board, self.fw)
        self.assertTrue(any("BOOT0" in i.title for i in issues))


class TestR6(unittest.TestCase):
    def test_delay_in_callback(self):
        src = load_source(FIXTURES / "case_f_src")
        issues = rules.rule_r6_blocking_in_isr(None, None, src)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].severity, "high")
        self.assertIn("HAL_Delay", issues[0].title)

    def test_no_delay_no_issue(self):
        src = load_source(FIXTURES / "case_e_src")
        self.assertEqual(rules.rule_r6_blocking_in_isr(None, None, src), [])


if __name__ == "__main__":
    unittest.main()
