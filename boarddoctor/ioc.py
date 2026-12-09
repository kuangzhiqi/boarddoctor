"""解析 CubeMX 生成的 .ioc 工程文件。

.ioc 就是 `key=value` 的文本，例如：

    Mcu.Pin4=PB10
    PB10.Mode=I2C
    PB10.Signal=I2C2_SCL
    NVIC.PriorityGroup=NVIC_PRIORITYGROUP_4
    PA8.PinState=GPIO_PIN_SET

引脚键名可能带后缀（`PC13-TAMPER-RTC`、`PD0-OSC_IN`），统一裁成 `PC13`、`PD0`。
`VP_` 开头的是虚拟引脚（电源、SysTick 之类），跳过。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# 引脚键：P + 端口字母 + 1~2 位数字，可带 -后缀
_PIN_KEY = re.compile(r"^(P[A-K]\d{1,2})(?:[-_].*)?$")

GPIO_SIGNALS = {"GPIO_Input", "GPIO_Output", "GPIO_Analog"}


def _unescape(value: str) -> str:
    return value.replace("\\:", ":").replace("\\n", "\n").replace("\\\\", "\\")


def canonical_pin(raw: str) -> str:
    """`PC13-TAMPER-RTC` -> `PC13`；无法识别返回空串。"""

    match = _PIN_KEY.match(raw.strip())
    return match.group(1) if match else ""


@dataclass
class IocPin:
    name: str
    raw: str = ""
    signal: str = ""
    mode: str = ""
    label: str = ""
    pin_state: str = ""
    pull: str = ""

    @property
    def is_gpio(self) -> bool:
        return self.signal in GPIO_SIGNALS

    @property
    def peripheral(self) -> str:
        """`I2C2_SCL` -> `I2C2`；纯 GPIO 返回空串。"""

        if not self.signal or self.is_gpio:
            return ""
        return self.signal.rsplit("_", 1)[0]


@dataclass
class IocProject:
    mcu: str = ""
    package: str = ""
    toolchain: str = ""
    firmware_package: str = ""
    project_name: str = ""
    pins: dict[str, IocPin] = field(default_factory=dict)
    peripherals: list[str] = field(default_factory=list)
    nvic: dict[str, str] = field(default_factory=dict)
    priority_group: str = ""
    clocks: dict[str, str] = field(default_factory=dict)
    raw: dict[str, str] = field(default_factory=dict)

    def pin(self, name: str) -> IocPin | None:
        return self.pins.get(name.upper())

    def gpio_pins(self) -> list[IocPin]:
        return [p for p in self.pins.values() if p.is_gpio]

    def peripheral_pins(self) -> list[IocPin]:
        return [p for p in self.pins.values() if p.signal and not p.is_gpio]


def parse_ioc(text: str) -> IocProject:
    kv: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        kv[key.strip()] = _unescape(value.strip())

    project = IocProject(raw=kv)
    project.mcu = kv.get("Mcu.Name", "")
    project.package = kv.get("Mcu.Package", "")
    project.toolchain = kv.get("ProjectManager.TargetToolchain", "")
    project.firmware_package = kv.get("ProjectManager.FirmwarePackage", "")
    project.project_name = kv.get("ProjectManager.ProjectName", "")
    project.priority_group = kv.get("NVIC.PriorityGroup", "")

    # 1. 由 Mcu.PinN 得到引脚全集
    pin_names: list[str] = []
    for key, value in kv.items():
        if key.startswith("Mcu.Pin"):
            pin_names.append(value)

    for raw in pin_names:
        name = canonical_pin(raw)
        if not name:
            continue  # VP_ 虚拟引脚等
        pin = IocPin(name=name, raw=raw)
        pin.signal = kv.get(f"{raw}.Signal", "") or kv.get(f"{name}.Signal", "")
        pin.mode = kv.get(f"{raw}.Mode", "") or kv.get(f"{name}.Mode", "")
        pin.pin_state = kv.get(f"{raw}.PinState", "") or kv.get(f"{name}.PinState", "")
        pin.pull = kv.get(f"{raw}.GPIO_PuPd", "") or kv.get(f"{name}.GPIO_PuPd", "")
        pin.label = kv.get(f"{raw}.GPIO_Label", "") or kv.get(f"{name}.GPIO_Label", "")
        project.pins[name] = pin

    # 2. 外设清单
    ips: list[str] = []
    for key, value in kv.items():
        if key.startswith("Mcu.IP") and not key.startswith("Mcu.IPNb"):
            ips.append(value)
    project.peripherals = [ip for ip in ips if ip]

    # 3. NVIC 与时钟
    project.nvic = {
        key[len("NVIC."):]: value
        for key, value in kv.items()
        if key.startswith("NVIC.") and key != "NVIC.PriorityGroup"
    }
    project.clocks = {
        key[len("RCC."):]: value for key, value in kv.items() if key.startswith("RCC.")
    }

    return project


def load_ioc(path: str | Path) -> IocProject:
    return parse_ioc(Path(path).read_text(encoding="utf-8", errors="replace"))


def summary(project: IocProject) -> dict[str, object]:
    return {
        "mcu": project.mcu,
        "package": project.package,
        "toolchain": project.toolchain,
        "project": project.project_name,
        "pins": len(project.pins),
        "gpio": [p.name for p in project.gpio_pins()],
        "peripheral_pins": [f"{p.name}={p.signal}" for p in project.peripheral_pins()],
        "peripherals": project.peripherals,
        "priority_group": project.priority_group,
    }
