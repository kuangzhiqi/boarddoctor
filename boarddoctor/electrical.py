"""从网表里推导电气属性：这根线上有没有上拉、串了多大电阻、有没有对地电容。

这是 boarddoctor 从"字符串匹配"变成"电气推理"的那一层：
  不是看网络叫什么名字，而是看它**实际连了哪些器件、器件另一端去了哪里**。

器件值来自 BOM 的 Value 字段（`4.7kΩ`、`100nF`、`10k`），
所以只需要解析阻值/容值，不需要器件库。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import Board, Part

_OHM_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([kKmM]?)\s*(?:Ω|ohm|R|r)?\s*$", re.IGNORECASE)
_FARAD_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([pnuµm]?)\s*F\s*$", re.IGNORECASE)
_RKM_RE = re.compile(r"^\s*(\d+)\s*[rR]\s*(\d+)\s*$")  # 4R7 这种写法

_MULTIPLIER = {"": 1.0, "k": 1e3, "m": 1e6}
_FARAD_MULTIPLIER = {"": 1.0, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3}


def parse_ohms(value: str) -> float | None:
    """`4.7kΩ` -> 4700.0，`100` -> 100.0，解析不了返回 None。"""

    if not value:
        return None
    text = value.strip()

    rkm = _RKM_RE.match(text)  # 4R7
    if rkm:
        return float(f"{rkm.group(1)}.{rkm.group(2)}")

    match = _OHM_RE.match(text)
    if not match:
        return None
    result = float(match.group(1)) * _MULTIPLIER.get(match.group(2).lower(), 1.0)
    return result if result > 0 else None


def parse_farads(value: str) -> float | None:
    if not value:
        return None
    match = _FARAD_RE.match(value.strip())
    if not match:
        return None
    return float(match.group(1)) * _FARAD_MULTIPLIER.get(match.group(2).lower(), 1.0)


def part_nets(board: Board, designator: str) -> dict[str, str]:
    """某个器件每个引脚接的网络：{"1": "3V3", "2": "SCL1"}。"""

    prefix = designator + "."
    out: dict[str, str] = {}
    for net in board.nets:
        for pin in net.pins:
            if pin.startswith(prefix):
                out[pin[len(prefix):]] = net.name
    return out


def bridges(board: Board, a: str, b: str) -> list[Part]:
    """一端在网 a、另一端在网 b 的器件。"""

    out: list[Part] = []
    for part in board.parts:
        nets = part_nets(board, part.designator)
        values = list(nets.values())
        if a in values and b in values:
            out.append(part)
    return out


def _resistors_between(board: Board, net: str, target_power: str) -> list[tuple[Part, float]]:
    out: list[tuple[Part, float]] = []
    for part in bridges(board, net, target_power):
        ohms = parse_ohms(part.value)
        if ohms:
            out.append((part, ohms))
    return out


def pullups(board: Board, net: str) -> list[tuple[Part, float]]:
    """net 上拉到电源的电阻（值折算成欧姆）。"""

    out: list[tuple[Part, float]] = []
    for power_net in board.nets:
        if not power_net.power or power_net.name.upper() == "GND":
            continue
        out.extend(_resistors_between(board, net, power_net.name))
    return out


def pulldowns(board: Board, net: str) -> list[tuple[Part, float]]:
    return _resistors_between(board, net, "GND")


def caps_to_gnd(board: Board, net: str) -> list[tuple[Part, float]]:
    out: list[tuple[Part, float]] = []
    for part in bridges(board, net, "GND"):
        farads = parse_farads(part.value)
        if farads:
            out.append((part, farads))
    return out


@dataclass
class NetElectrical:
    net: str
    pullups: list[tuple[str, float]]
    pulldowns: list[tuple[str, float]]
    caps_to_gnd: list[tuple[str, float]]

    def as_dict(self) -> dict:
        return {
            "net": self.net,
            "pullups": [{"part": p, "ohms": v} for p, v in self.pullups],
            "pulldowns": [{"part": p, "ohms": v} for p, v in self.pulldowns],
            "caps_to_gnd": [{"part": p, "farads": v} for p, v in self.caps_to_gnd],
        }


def describe(board: Board, net_name: str) -> NetElectrical:
    net = board.net(net_name)
    if net is None:
        return NetElectrical(net_name, [], [], [])
    return NetElectrical(
        net=net_name,
        pullups=[(p.designator, v) for p, v in pullups(board, net_name)],
        pulldowns=[(p.designator, v) for p, v in pulldowns(board, net_name)],
        caps_to_gnd=[(p.designator, v) for p, v in caps_to_gnd(board, net_name)],
    )
