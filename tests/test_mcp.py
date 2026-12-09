"""MCP 服务的协议层测试（不经子进程，直接喂消息）。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import mcp_server  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
BOARD = FIXTURES / "case_a" / "board.json"
FW = FIXTURES / "case_a" / "fw-ok.json"


class TestProtocol(unittest.TestCase):
    def test_initialize(self):
        resp = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(resp["result"]["protocolVersion"], mcp_server.PROTOCOL_VERSION)
        self.assertEqual(resp["result"]["serverInfo"]["name"], "boarddoctor")
        self.assertIn("tools", resp["result"]["capabilities"])

    def test_notification_has_no_response(self):
        self.assertIsNone(mcp_server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_tools_list(self):
        resp = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = resp["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertEqual(
            names, {"board_summary", "find_net", "pin_report", "run_checks", "write_report"}
        )
        for tool in tools:
            self.assertIn("inputSchema", tool)
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_unknown_method(self):
        resp = mcp_server.handle({"jsonrpc": "2.0", "id": 3, "method": "nope"})
        self.assertEqual(resp["error"]["code"], -32601)

    def test_unknown_tool(self):
        resp = mcp_server.handle(
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "nope"}}
        )
        self.assertTrue(resp["result"]["isError"])


class TestTools(unittest.TestCase):
    def call(self, tool, **args):
        return mcp_server.call_tool(tool, args)

    def test_board_summary(self):
        result = self.call("board_summary", board=str(BOARD))
        payload = json.loads(result["content"][0]["text"])
        self.assertEqual(payload["parts"], 19)
        self.assertEqual(payload["mcu"], "U1")
        self.assertIn("3V3", payload["power_nets"])

    def test_find_net_hit(self):
        result = self.call("find_net", board=str(BOARD), name="I2C_SCL")
        payload = json.loads(result["content"][0]["text"])
        self.assertTrue(payload["found"])
        self.assertIn("U1.58", payload["pins"])

    def test_find_net_miss(self):
        payload = json.loads(self.call("find_net", board=str(BOARD), name="NOPE")["content"][0]["text"])
        self.assertFalse(payload["found"])

    def test_pin_report(self):
        payload = json.loads(
            self.call("pin_report", board=str(BOARD), gpio="PA9", firmware=str(FW))["content"][0]["text"]
        )
        self.assertTrue(payload["found"])
        self.assertEqual(payload["net"], "USB_RXD")
        self.assertEqual(payload["firmware_signal"], "USART1_RX")

    def test_run_checks(self):
        payload = json.loads(
            self.call("run_checks", board=str(BOARD), firmware=str(FW))["content"][0]["text"]
        )
        self.assertEqual(payload["total"], 0)

    def test_write_report(self):
        out = ROOT / "tests" / "fixtures" / "_mcp_report.md"
        try:
            payload = json.loads(
                self.call(
                    "write_report",
                    board=str(BOARD),
                    firmware=str(FW),
                    out=str(out),
                )["content"][0]["text"]
            )
            self.assertTrue(Path(payload["report_md"]).exists())
            self.assertTrue(out.exists())
            self.assertIn("boarddoctor 体检报告", out.read_text(encoding="utf-8"))
        finally:
            out.unlink(missing_ok=True)
            Path(str(out).replace(".md", ".json")).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
