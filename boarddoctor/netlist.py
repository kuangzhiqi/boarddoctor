"""把嘉立创EDA 的 JLCEDA 网表 JSON 转成电气模型。

JLCEDA 网表结构（实测 4.1.126）：

    {
      "version": "2.0.0",
      "projectId": "...",
      "components": {
        "<内部uuid>": {
          "props": { "Designator": "R1", "Value": "5.1kΩ", "DeviceName": "...", ... },
          "pinInfoMap": {
            "1": { "number": "1", "name": "1", "net": "CC1" },
            "2": { "number": "2", "name": "2", "net": "GND" }
          }
        }
      },
      "designRule": { "netRule": { "GND": {...}, "3V3": {...} } }
    }

所以引脚到网络是现成的，不需要猜；网络表由 pinInfoMap 反推。
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from .model import Board, Net, Part

# 常见 MCU 的器件名前缀
MCU_PREFIXES = (
    "STM32", "CH32", "CH58", "GD32", "AT32", "APM32", "MM32",
    "HC32", "N32", "ESP32", "ESP8266", "RP2040", "NRF52",
)

# 直接认定为电源网络的固定名字
POWER_NAMES = {
    "GND", "AGND", "DGND", "PGND", "VSS", "VSSA",
    "VCC", "VDD", "VDDA", "VBAT", "VBUS", "VIN", "VSYS",
    "3V3", "3.3V", "5V", "5.0V", "1V8", "2V5",
    "+3V3", "+5V", "+3.3V", "+5.0V",
}

_POWER_PATTERN = re.compile(r"^(\+?\d+V\d*|\+?\d+\.\d+V|VCC\d*|VDD\d*|VSS\d*)$", re.IGNORECASE)

# 形如 "PA13" / "PB6"，也可能藏在 "PA13/SWDIO"、"OSC_IN/PD0" 里
_PORT_PIN_PATTERN = re.compile(r"\b(P[A-K]\d{1,2})\b")


def port_pin_of(pin_name: str) -> str:
    """从网表的引脚名里抠出 GPIO 名（PA13），抠不出返回空串。"""

    match = _PORT_PIN_PATTERN.search(pin_name or "")
    return match.group(1) if match else ""


def is_power_net(name: str) -> bool:
    if not name:
        return False
    upper = name.upper()
    if upper in POWER_NAMES:
        return True
    return bool(_POWER_PATTERN.match(upper))


def is_mcu_device(device: str) -> bool:
    return device.upper().startswith(MCU_PREFIXES)


def load_netlist_json(path: str | Path) -> dict[str, Any]:
    """读取 JLCEDA 网表。

    支持两种输入：
    1. tools/probe_cli.py 导出的原始文件（里面有 netlist.JLCEDA.text）
    2. 纯 JLCEDA 网表 JSON
    """

    data = json.loads(Path(path).read_text(encoding="utf-8"))

    if isinstance(data, dict) and "components" in data:
        return data

    try:
        text = data["netlist"]["JLCEDA"]["text"]
    except (KeyError, TypeError) as exc:
        raise ValueError(
            "这个文件既不是 JLCEDA 网表，也不是 probe_cli 的导出文件"
        ) from exc

    return json.loads(text)


def from_jlc_netlist(
    data: dict[str, Any],
    name: str = "",
    source: dict[str, Any] | None = None,
) -> Board:
    """把 JLCEDA 网表转成 Board。"""

    components = data.get("components")
    if not isinstance(components, dict) or not components:
        raise ValueError("网表里没有 components")

    parts: list[Part] = []
    net_pins: dict[str, list[str]] = defaultdict(list)
    pin_names: dict[str, str] = {}
    seen: set[str] = set()

    for key, comp in components.items():
        props = (comp or {}).get("props") or {}
        designator = str(props.get("Designator") or key)
        if designator in seen:
            # 同名位号（多页重复）不应该出现，出现了也要能看出来
            designator = f"{designator}@{key[:6]}"
        seen.add(designator)

        device = str(props.get("DeviceName") or props.get("Device") or "")
        parts.append(
            Part(
                designator=designator,
                value=str(props.get("Value") or ""),
                device=device,
                footprint=str(props.get("FootprintName") or ""),
                lcsc=str(props.get("Supplier Part") or ""),
            )
        )

        pin_map = (comp or {}).get("pinInfoMap") or {}
        for pin_no, pin in pin_map.items():
            pin = pin or {}
            gpio = port_pin_of(str(pin.get("name") or ""))
            if gpio:
                pin_names[f"{designator}.{pin_no}"] = gpio
            net_name = str(pin.get("net") or "")
            if not net_name:
                continue
            net_pins[net_name].append(f"{designator}.{pin_no}")

    nets = [
        Net(name=net_name, pins=sorted(pins), power=is_power_net(net_name))
        for net_name, pins in sorted(net_pins.items())
    ]

    mcu = ""
    for part in parts:
        if is_mcu_device(part.device):
            mcu = part.designator
            break

    return Board(
        name=name,
        mcu=mcu,
        parts=parts,
        nets=nets,
        pin_names=pin_names,
        source=source or {},
    )


def stats(board: Board) -> dict[str, Any]:
    """给命令行用的统计信息。"""

    pin_count = sum(len(n.pins) for n in board.nets)
    return {
        "parts": len(board.parts),
        "nets": len(board.nets),
        "pins": pin_count,
        "power_nets": [n.name for n in board.nets if n.power],
        "mcu": board.mcu,
        "mcu_device": (board.part(board.mcu).device if board.mcu else ""),
    }
