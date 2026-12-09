"""固件模型：把不同来源的引脚配置归一成同一张表。

来源有两种：
1. CubeMX `.ioc`（STM32 常用）
2. 我们自己的 `firmware.json`（非 CubeMX 平台，如 CH32、Arduino、手写工程）

归一后只有一件事重要：**每个 GPIO 上被配成了什么功能**。
规则引擎只依赖这个，不关心固件是哪个框架写的。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .ioc import IocProject, load_ioc

SCHEMA = "boarddoctor/firmware@1"

GPIO_SIGNALS = {"GPIO_Input", "GPIO_Output", "GPIO_Analog"}


@dataclass
class FwPin:
    name: str
    signal: str = ""
    mode: str = ""
    label: str = ""
    pull: str = ""
    initial: str = ""

    @property
    def is_gpio(self) -> bool:
        return self.signal in GPIO_SIGNALS or self.signal.startswith("GPIO_")

    @property
    def peripheral(self) -> str:
        if not self.signal or self.is_gpio:
            return ""
        return self.signal.rsplit("_", 1)[0]


@dataclass
class FirmwareModel:
    mcu: str = "U1"
    device: str = ""
    pins: dict[str, FwPin] = field(default_factory=dict)
    peripherals: list[str] = field(default_factory=list)
    source: str = ""

    def pin(self, name: str) -> FwPin | None:
        return self.pins.get(name.upper())

    def gpio_pins(self) -> list[FwPin]:
        return [p for p in self.pins.values() if p.is_gpio]

    def summary(self) -> dict[str, Any]:
        return {
            "mcu": self.mcu,
            "device": self.device,
            "pins": len(self.pins),
            "gpio": sorted(p.name for p in self.gpio_pins()),
            "peripherals": sorted({p.peripheral for p in self.pins.values() if p.peripheral}),
        }


def from_ioc(project: IocProject, mcu: str = "U1") -> FirmwareModel:
    model = FirmwareModel(mcu=mcu, device=project.mcu, source="ioc")
    for pin in project.pins.values():
        model.pins[pin.name] = FwPin(
            name=pin.name,
            signal=pin.signal,
            mode=pin.mode,
            label=pin.label,
            pull=pin.pull,
            initial=pin.pin_state,
        )
    model.peripherals = list(project.peripherals)
    return model


def from_dict(data: dict[str, Any]) -> FirmwareModel:
    model = FirmwareModel(
        mcu=data.get("mcu", "U1"),
        device=data.get("device", ""),
        source="json",
    )
    for name, item in (data.get("pins") or {}).items():
        item = item or {}
        model.pins[name.upper()] = FwPin(
            name=name.upper(),
            signal=str(item.get("signal", "")),
            mode=str(item.get("mode", "")),
            label=str(item.get("label", "")),
            pull=str(item.get("pull", "")),
            initial=str(item.get("initial", "")),
        )
    model.peripherals = list(data.get("peripherals") or [])
    return model


def load_firmware(path: str | Path) -> FirmwareModel:
    """按扩展名自动选解析器。"""

    p = Path(path)
    if p.suffix.lower() == ".ioc":
        return from_ioc(load_ioc(p))
    data = json.loads(p.read_text(encoding="utf-8"))
    if data.get("schema") not in (None, SCHEMA):
        raise ValueError(f"firmware.json 的 schema 应为 {SCHEMA}，实际是 {data.get('schema')!r}")
    return from_dict(data)
