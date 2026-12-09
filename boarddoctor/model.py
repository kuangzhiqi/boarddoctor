"""电气模型：器件、引脚、网络三者的最小表示。

设计原则：
1. 只保留规则引擎真正需要的字段，不追求完整还原 EDA 文件。
2. 引脚一律用 "位号.引脚号" 的扁平字符串（如 "U1.12"），方便集合运算。
3. 模型可序列化成 JSON，作为网表解析（W3）与规则引擎（W5）之间的契约。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "boarddoctor/board@2"


@dataclass
class Part:
    """一个器件实例。"""

    designator: str
    value: str = ""
    device: str = ""
    footprint: str = ""
    lcsc: str = ""

    @property
    def is_mcu(self) -> bool:
        return self.device.upper().startswith(("STM32", "CH32", "GD32", "AT32"))


@dataclass
class Net:
    """一个电气网络。pins 里放 "位号.引脚号"。"""

    name: str
    pins: list[str] = field(default_factory=list)
    power: bool = False

    def __post_init__(self) -> None:
        # 去重但保持顺序，避免同一引脚重复计入
        seen: set[str] = set()
        unique: list[str] = []
        for pin in self.pins:
            if pin not in seen:
                seen.add(pin)
                unique.append(pin)
        self.pins = unique


@dataclass
class Board:
    """整块板子。"""

    name: str = ""
    mcu: str = ""
    parts: list[Part] = field(default_factory=list)
    nets: list[Net] = field(default_factory=list)
    # "U1.42" -> "PA13"：来自网表的引脚名，用于和 CubeMX 的 .ioc 对齐
    pin_names: dict[str, str] = field(default_factory=dict)
    source: dict[str, Any] = field(default_factory=dict)

    # ---------- 查询 ----------

    def part(self, designator: str) -> Part | None:
        for p in self.parts:
            if p.designator.upper() == designator.upper():
                return p
        return None

    def net(self, name: str) -> Net | None:
        for n in self.nets:
            if n.name.upper() == name.upper():
                return n
        return None

    def net_of_pin(self, pin: str) -> Net | None:
        for n in self.nets:
            if pin in n.pins:
                return n
        return None

    def pins(self) -> list[str]:
        out: list[str] = []
        for n in self.nets:
            out.extend(n.pins)
        return out

    def summary(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "mcu": self.mcu,
            "parts": len(self.parts),
            "nets": len(self.nets),
            "power_nets": [n.name for n in self.nets if n.power],
            "unconnected_parts": [
                p.designator for p in self.parts if not any(
                    pin.startswith(p.designator + ".") for pin in self.pins()
                )
            ],
        }

    def pin_names_for(self, designator: str) -> dict[str, str]:
        """某个器件下 "引脚号 -> GPIO 名"，如 {"42": "PA9"}。"""

        prefix = designator + "."
        out: dict[str, str] = {}
        for key, value in self.pin_names.items():
            if key.startswith(prefix):
                out[key[len(prefix):]] = value
        return out

    # ---------- 序列化 ----------

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "name": self.name,
            "mcu": self.mcu,
            "source": self.source,
            "pin_names": self.pin_names,
            "parts": [
                {
                    "designator": p.designator,
                    "value": p.value,
                    "device": p.device,
                    "footprint": p.footprint,
                    "lcsc": p.lcsc,
                }
                for p in self.parts
            ],
            "nets": [
                {"name": n.name, "pins": n.pins, "power": n.power} for n in self.nets
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Board":
        board = cls(
            name=data.get("name", ""),
            mcu=data.get("mcu", ""),
            pin_names=data.get("pin_names", {}),
            source=data.get("source", {}),
        )
        for item in data.get("parts", []):
            board.parts.append(Part(**item))
        for item in data.get("nets", []):
            board.nets.append(Net(**item))
        return board

    def save(self, path: str | Path) -> None:
        Path(path).write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: str | Path) -> "Board":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def validate(data: dict[str, Any]) -> list[str]:
    """检查一份 board.json 是否符合契约，返回问题列表（空表示通过）。"""

    problems: list[str] = []

    if not isinstance(data, dict):
        return ["根节点必须是 JSON 对象"]

    if data.get("schema") != SCHEMA:
        problems.append(f"schema 必须是 {SCHEMA}，实际是 {data.get('schema')!r}")

    parts = data.get("parts")
    if not isinstance(parts, list) or not parts:
        problems.append("parts 必须是非空数组")
        parts = []

    nets = data.get("nets")
    if not isinstance(nets, list):
        problems.append("nets 必须是数组")
        nets = []

    designators: set[str] = set()
    for i, part in enumerate(parts):
        if not isinstance(part, dict):
            problems.append(f"parts[{i}] 必须是对象")
            continue
        des = part.get("designator")
        if not des:
            problems.append(f"parts[{i}] 缺少 designator")
            continue
        if des in designators:
            problems.append(f"位号重复：{des}")
        designators.add(des)

    seen_nets: set[str] = set()
    for i, net in enumerate(nets):
        if not isinstance(net, dict):
            problems.append(f"nets[{i}] 必须是对象")
            continue
        name = net.get("name")
        if not name:
            problems.append(f"nets[{i}] 缺少 name")
            continue
        if name in seen_nets:
            problems.append(f"网络名重复：{name}")
        seen_nets.add(name)

        pins = net.get("pins")
        if not isinstance(pins, list):
            problems.append(f"网络 {name} 的 pins 必须是数组")
            continue
        for pin in pins:
            if not isinstance(pin, str) or "." not in pin:
                problems.append(f"网络 {name} 的引脚格式应为 '位号.引脚号'，实际 {pin!r}")
                continue
            des = pin.split(".", 1)[0]
            if des not in designators:
                problems.append(f"网络 {name} 引用了不存在的位号：{pin}")

    return problems
