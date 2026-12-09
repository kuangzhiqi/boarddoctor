"""MCP 服务：把 boarddoctor 的能力暴露给 AI Agent。

协议要点（stdio 传输）：
- 每行一条 JSON-RPC 2.0 消息，用换行分隔
- 客户端先发 `initialize`，再发 `notifications/initialized`（无 id，不回应）
- `tools/list` 返回工具清单，`tools/call` 执行
- 结果统一放在 `result.content[*].text` 里

没有引入官方 SDK：一是本机装不了包，二是这套协议本身很小，
手写反而少一层依赖，评审 clone 下来就能跑。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from . import __version__, firmware, report, rules, source
from .model import Board

PROTOCOL_VERSION = "2024-11-05"

SERVER_INFO = {"name": "boarddoctor", "version": __version__}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "board_summary",
        "description": "读取 board.json，返回这块板子的概要：器件数、网络数、MCU、电源网络。",
        "inputSchema": {
            "type": "object",
            "properties": {"board": {"type": "string", "description": "board.json 路径"}},
            "required": ["board"],
        },
    },
    {
        "name": "find_net",
        "description": "按名字查一个网络：它连接了哪些引脚、是不是电源网络。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board": {"type": "string"},
                "name": {"type": "string", "description": "网络名，如 I2C_SCL"},
            },
            "required": ["board", "name"],
        },
    },
    {
        "name": "pin_report",
        "description": "查一个 GPIO 引脚：在板上接了什么网络，固件又把它配成了什么。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board": {"type": "string"},
                "gpio": {"type": "string", "description": "如 PA13"},
                "firmware": {"type": "string", "description": "可选：.ioc 或 firmware.json"},
            },
            "required": ["board", "gpio"],
        },
    },
    {
        "name": "run_checks",
        "description": "跑全部规则，返回问题列表（JSON）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board": {"type": "string"},
                "firmware": {"type": "string"},
                "source": {"type": "string", "description": "可选：固件源码目录"},
            },
            "required": ["board", "firmware"],
        },
    },
    {
        "name": "write_report",
        "description": "跑规则并生成 report.md / report.json，返回报告路径与摘要。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "board": {"type": "string"},
                "firmware": {"type": "string"},
                "source": {"type": "string"},
                "out": {"type": "string", "description": "报告输出路径，默认 report.md"},
            },
            "required": ["board", "firmware"],
        },
    },
]


def _text(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, str):
        payload = json.dumps(payload, ensure_ascii=False, indent=2)
    return {"content": [{"type": "text", "text": payload}], "isError": False}


def _load(args: dict[str, Any]) -> tuple[Board, firmware.FirmwareModel, source.SourceModel | None]:
    board = Board.load(args["board"])
    fw = firmware.load_firmware(args["firmware"])
    src = source.load_source(args["source"]) if args.get("source") else None
    return board, fw, src


def call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "board_summary":
        board = Board.load(args["board"])
        info = board.summary()
        return _text(
            {
                "name": board.name,
                "mcu": board.mcu,
                "parts": info["parts"],
                "nets": info["nets"],
                "power_nets": info["power_nets"],
            }
        )

    if name == "find_net":
        board = Board.load(args["board"])
        net = board.net(args["name"])
        if net is None:
            return _text({"found": False, "name": args["name"]})
        return _text(
            {
                "found": True,
                "name": net.name,
                "power": net.power,
                "pins": net.pins,
                "count": len(net.pins),
            }
        )

    if name == "pin_report":
        board = Board.load(args["board"])
        gpio = args["gpio"].upper()
        designator = board.mcu
        key = None
        for pin_key, pin_name in board.pin_names.items():
            if pin_name == gpio and pin_key.startswith(designator + "."):
                key = pin_key
                break
        if key is None:
            return _text({"found": False, "gpio": gpio})

        net = board.net_of_pin(key)
        payload: dict[str, Any] = {
            "found": True,
            "gpio": gpio,
            "pin": key,
            "net": net.name if net else None,
            "net_pins": net.pins if net else [],
            "power": net.power if net else False,
        }
        if args.get("firmware"):
            fw = firmware.load_firmware(args["firmware"])
            fw_pin = fw.pin(gpio)
            payload["firmware_signal"] = fw_pin.signal if fw_pin else None
        return _text(payload)

    if name in ("run_checks", "write_report"):
        board, fw, src = _load(args)
        issues = rules.run_all(board, fw, src)
        payload = {
            "total": len(issues),
            "summary": rules.count_by_severity(issues),
            "issues": [i.as_dict() for i in issues],
        }
        if name == "write_report":
            out = args.get("out") or "report.md"
            md_file, json_file = report.write_reports(
                board, fw, issues, src, out, str(Path(out).with_suffix(".json"))
            )
            payload["report_md"] = str(md_file)
            payload["report_json"] = str(json_file)
        return _text(payload)

    raise ValueError(f"未知工具：{name}")


def handle(message: dict[str, Any]) -> dict[str, Any] | None:
    method = message.get("method")
    msg_id = message.get("id")

    # 通知（没有 id）不需要回应
    if msg_id is None and method:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        params = message.get("params") or {}
        name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            result = call_tool(name, args)
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": f"调用失败：{exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"方法不存在：{method}"},
    }


def serve(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(message)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()
    return 0
