"""源码解析与 R2/R3 规则测试。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor.firmware import load_firmware  # noqa: E402
from boarddoctor.model import Board  # noqa: E402
from boarddoctor.rules import (  # noqa: E402
    rule_r2_uart_not_started,
    rule_r3_callback_not_rearmed,
)
from boarddoctor.source import load_source, strip_comments  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"


def board_and_fw():
    board = Board.load(FIXTURES / "case_c" / "board.json") if (
        FIXTURES / "case_c" / "board.json"
    ).exists() else Board.load(FIXTURES / "case_a" / "board.json")
    fw = load_firmware(FIXTURES / "case_c" / "prompt-badge-fw.json")
    return board, fw


class TestStripComments(unittest.TestCase):
    def test_line_comment_removed(self):
        out = strip_comments("a = 1; // HAL_UART_Receive_IT(&huart1, 1);\nb = 2;\n")
        self.assertNotIn("HAL_UART_Receive_IT", out)
        self.assertIn("b = 2", out)

    def test_block_comment_removed_keeps_lines(self):
        src = "a;\n/* 这里是\n   HAL_UART_Receive_IT(&huart1..);\n*/\nb;\n"
        out = strip_comments(src)
        self.assertNotIn("Receive", out)
        self.assertEqual(out.count("\n"), src.count("\n"))

    def test_string_preserved(self):
        out = strip_comments('char *s = "http://x";')
        self.assertIn("http://x", out)


class TestSourceParsing(unittest.TestCase):
    def test_case_d_commented_receive(self):
        src = load_source(FIXTURES / "case_d_src")
        self.assertIn("USART1", src.uart_inits)
        self.assertFalse(src.receive_active.get("USART1"))
        self.assertTrue(src.receive_commented.get("USART1"))

    def test_case_e_callback_without_rearm(self):
        src = load_source(FIXTURES / "case_e_src")
        self.assertTrue(src.receive_active.get("USART1"))
        self.assertEqual(len(src.callbacks), 1)
        self.assertFalse(src.callbacks[0].rearms)


class TestR2R3(unittest.TestCase):
    def test_r2_flags_commented(self):
        src = load_source(FIXTURES / "case_d_src")
        issues = rule_r2_uart_not_started(None, None, src)  # 这两条规则不用 board/fw
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].severity, "high")
        self.assertIn("注释", issues[0].title)

    def test_r3_flags_missing_rearm(self):
        src = load_source(FIXTURES / "case_e_src")
        issues = rule_r3_callback_not_rearmed(None, None, src)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].severity, "high")
        self.assertIn("Core\\Src\\main.c" if "\\" in issues[0].evidence[0] else "main.c", issues[0].evidence[0])

    def test_clean_source_no_issue(self):
        src = load_source(FIXTURES / "case_e_src")
        # 手动补上重新装载，应无问题
        src.callbacks[0].rearms = True
        self.assertEqual(rule_r3_callback_not_rearmed(None, None, src), [])


class TestRealProjects(unittest.TestCase):
    """如果本机有用户的真实工程，顺带跑一遍（没有就跳过）。"""

    CASES = {
        "uartb": "D:/stm32daima/uartb",
        "chuan": "D:/stm32daima/chuan",
        "UART_DMA_RINGBUF": "D:/stm32daima/UART_DMA_RINGBUF",
    }

    def test_clean_projects_are_clean(self):
        for name in ("uartb", "chuan"):
            root = self.CASES[name]
            if not Path(root).exists():
                self.skipTest(f"跳过：{root} 不存在")
            src = load_source(root)
            self.assertEqual(rule_r3_callback_not_rearmed(None, None, src), [], name)
            self.assertEqual(rule_r2_uart_not_started(None, None, src), [], name)


if __name__ == "__main__":
    unittest.main()
