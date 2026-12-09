"""规则引擎测试：案例 A（正例，0 误报）与案例 B（注入故障，全检出）。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor.firmware import load_firmware  # noqa: E402
from boarddoctor.model import Board  # noqa: E402
from boarddoctor.rules import count_by_severity, rule_r4_pin_conflict, run_all  # noqa: E402
from boarddoctor.ioc import load_ioc  # noqa: E402
from boarddoctor.firmware import from_ioc  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def load_board() -> Board:
    return Board.load(FIXTURES / "case_a" / "board.json")


class TestR4(unittest.TestCase):
    def setUp(self):
        self.board = load_board()

    def test_good_firmware_has_no_issue(self):
        fw = load_firmware(FIXTURES / "case_c" / "prompt-badge-fw.json")
        # 这份固件是给徽章板写的，和 case_a 的示例板不匹配，
        # 所以这里换一个专门的小固件来测"无问题"路径
        fw = load_firmware(FIXTURES / "case_a" / "fw-ok.json")
        issues = rule_r4_pin_conflict(self.board, fw)
        self.assertEqual(issues, [], [i.title for i in issues])

    def test_gpio_on_bus_net_is_fatal(self):
        fw = load_firmware(FIXTURES / "case_a" / "fw-bad.json")
        issues = run_all(self.board, fw)
        self.assertTrue(issues)
        self.assertTrue(all(i.severity == "fatal" for i in issues))
        pins = {i.gpio for i in issues}
        self.assertEqual(pins, {"PA9", "PA10"})

    def test_issue_has_evidence(self):
        fw = load_firmware(FIXTURES / "case_a" / "fw-bad.json")
        issues = rule_r4_pin_conflict(self.board, fw)
        first = issues[0]
        self.assertIn(first.net, ("USB_TXD", "USB_RXD"))
        self.assertTrue(first.evidence)
        self.assertTrue(first.pin.startswith("U1."))

    def test_peripheral_on_unconnected_pin(self):
        # I2C1 用到 PB6/PB7，把其中之一从板上"断开"即可触发
        board = load_board()
        for net in board.nets:
            if net.name in ("I2C_SCL", "I2C_SDA"):
                net.pins = [p for p in net.pins if not p.startswith("U1.")]
        fw = load_firmware(FIXTURES / "case_a" / "fw-i2c.json")
        issues = rule_r4_pin_conflict(board, fw)
        self.assertEqual(len(issues), 2)
        self.assertTrue(all("没有连接" in i.title for i in issues))


class TestBadgeBoard(unittest.TestCase):
    """用真实徽章板的 board.json（如果生成过）跑案例 B。"""

    def setUp(self):
        path = ROOT / "docs" / "board.json"
        if not path.exists():
            self.skipTest("docs/board.json 不存在（需要先跑 model build）")
        self.board = Board.load(path)

    def test_faulty_firmware_detects_all(self):
        fw = load_firmware(FIXTURES / "case_c" / "prompt-badge-fw-faulty.json")
        issues = run_all(self.board, fw)
        self.assertEqual(len(issues), 4, [i.title for i in issues])
        self.assertEqual(set(i.gpio for i in issues), {"PA11", "PA13", "PB6", "PB13"})
        self.assertEqual(count_by_severity(issues), {"fatal": 4})

    def test_correct_firmware_clean(self):
        fw = load_firmware(FIXTURES / "case_c" / "prompt-badge-fw.json")
        issues = run_all(self.board, fw)
        self.assertEqual(issues, [], [i.title for i in issues])


class TestIocAdapter(unittest.TestCase):
    def test_ioc_to_firmware(self):
        project = load_ioc(FIXTURES / "case_c" / "oled_ds18b20.ioc")
        fw = from_ioc(project)
        self.assertEqual(fw.pins["PB10"].signal, "I2C2_SCL")
        self.assertTrue(fw.pins["PA8"].is_gpio)
        self.assertFalse(fw.pins["PB10"].is_gpio)
        self.assertEqual(fw.pins["PB10"].peripheral, "I2C2")


if __name__ == "__main__":
    unittest.main()
