"""规则引擎。

每条规则是 `(Board, FirmwareModel) -> list[Issue]` 的纯函数，不读写文件、不调外部服务，
所以结果可复现、可测试。

v1 只实现 R4（引脚功能冲突）。其余规则按 W5–W6 的排期逐步加。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .firmware import FirmwareModel
from .model import Board
from .source import SourceModel

# 看起来像"总线/专用功能"的网络名。GPIO 挂在这些网络上基本就是配错了。
_BUS_RE = re.compile(
    r"(^|_)(USB|SWDIO|SWCLK|SWD|JTAG|SCL|SDA|MOSI|MISO|SCK|TX|RX|UART|USART|SPI|I2C|CAN|OSC)(_|\d|$)",
    re.IGNORECASE,
)

SEVERITY_ORDER = {"fatal": 0, "high": 1, "medium": 2, "low": 3}


@dataclass
class Issue:
    rule: str
    severity: str
    title: str
    designator: str = ""
    pin: str = ""
    gpio: str = ""
    net: str = ""
    firmware: str = ""
    message: str = ""
    evidence: list[str] = field(default_factory=list)

    @property
    def order(self) -> int:
        return SEVERITY_ORDER.get(self.severity, 9)

    def as_dict(self) -> dict:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "title": self.title,
            "designator": self.designator,
            "pin": self.pin,
            "gpio": self.gpio,
            "net": self.net,
            "firmware": self.firmware,
            "message": self.message,
            "evidence": self.evidence,
        }


def _looks_like_bus(net_name: str) -> bool:
    return bool(net_name) and bool(_BUS_RE.search(net_name))


def rule_r4_pin_conflict(board: Board, fw: FirmwareModel) -> list[Issue]:
    """R4：固件把引脚配成的功能，和板上实际接的网络对不上。"""

    issues: list[Issue] = []
    designator = fw.mcu or board.mcu
    names = board.pin_names_for(designator)

    # GPIO 名 -> "U1.42"
    key_of = {gpio: f"{designator}.{pin_no}" for pin_no, gpio in names.items()}

    for fw_pin in fw.pins.values():
        key = key_of.get(fw_pin.name)
        if key is None:
            issues.append(
                Issue(
                    rule="R4",
                    severity="medium",
                    title=f"固件配置了 {fw_pin.name}，但网表里找不到这个引脚",
                    designator=designator,
                    gpio=fw_pin.name,
                    firmware=fw_pin.signal,
                    message="可能是位号对不上，或者这颗芯片的引脚名不在网表里。",
                    evidence=[f"{designator} 的已知引脚：{len(names)} 个"],
                )
            )
            continue

        net = board.net_of_pin(key)
        net_name = net.name if net else ""

        # (a) 固件当普通 GPIO，板上却是总线引脚
        if fw_pin.is_gpio and _looks_like_bus(net_name):
            issues.append(
                Issue(
                    rule="R4",
                    severity="fatal",
                    title=f"{fw_pin.name} 被配成普通 GPIO，但板上接的是 {net_name}",
                    designator=designator,
                    pin=key,
                    gpio=fw_pin.name,
                    net=net_name,
                    firmware=fw_pin.signal,
                    message=(
                        f"这条线在板上是 {net_name}，属于专用功能或总线；"
                        f"固件把它当 {fw_pin.signal} 用会直接失效，或者把总线拉死。"
                    ),
                    evidence=[
                        f"固件：{fw_pin.signal}",
                        f"网表：{key} 属于网络 {net_name}（共 {len(net.pins)} 个引脚）",
                    ],
                )
            )
            continue

        # (b) 固件启用了外设，板上这根脚却没接东西
        if not fw_pin.is_gpio and fw_pin.signal and not net_name:
            issues.append(
                Issue(
                    rule="R4",
                    severity="high",
                    title=f"固件启用了 {fw_pin.signal}，但板上 {fw_pin.name} 没有连接",
                    designator=designator,
                    pin=key,
                    gpio=fw_pin.name,
                    firmware=fw_pin.signal,
                    message='外设初始化不会报错，但信号出不去，现象就是"配了没反应"。',
                    evidence=[
                        f"固件：{fw_pin.signal}（{fw_pin.mode or '未注明模式'}）",
                        f"网表：{key} 不在任何网络里",
                    ],
                )
            )

    return issues


def rule_r2_uart_not_started(board: Board, fw: FirmwareModel, src: SourceModel) -> list[Issue]:
    """R2：串口初始化了，但没有任何一处启动接收。"""

    issues: list[Issue] = []

    for instance, where in sorted(src.uart_inits.items()):
        if src.receive_active.get(instance):
            continue

        commented = src.receive_commented.get(instance) or []
        if commented:
            issues.append(
                Issue(
                    rule="R2",
                    severity="high",
                    title=f"{instance} 的接收调用被注释掉了",
                    firmware=instance,
                    message=(
                        "代码里能找到 HAL_UART_Receive_IT 之类，但整行被注释；"
                        "编译后会当成没写，现象就是板上电后串口一直没反应。"
                    ),
                    evidence=[f"{where}", *(str(c) for c in commented[:3])],
                )
            )
        else:
            issues.append(
                Issue(
                    rule="R2",
                    severity="low",
                    title=f"{instance} 已初始化，但没有任何启动接收的调用",
                    firmware=instance,
                    message="如果这个串口只用于发送，可以忽略；否则收不到数据。",
                    evidence=[f"{where}"],
                )
            )
    return issues


def rule_r3_callback_not_rearmed(board: Board, fw: FirmwareModel, src: SourceModel) -> list[Issue]:
    """R3：接收回调里没有重新启动接收，只能收一次。"""

    issues: list[Issue] = []
    for callback in src.callbacks:
        if callback.rearms:
            continue
        issues.append(
            Issue(
                rule="R3",
                severity="high",
                title="接收回调里没有重新启动接收，只能收到一次数据",
                message=(
                    "HAL 的单字节接收是「一次性」的：进一次回调就停了。"
                    "回调末尾没有重新调用 HAL_UART_Receive_IT，第二次发数据就没反应。"
                ),
                evidence=[f"{callback.file}:{callback.line} {callback.name}"],
            )
        )
    return issues


RULES: list[tuple[str, str, Callable[..., list[Issue]]]] = [
    ("R4", "引脚功能冲突", rule_r4_pin_conflict),
    ("R2", "串口未启动接收", rule_r2_uart_not_started),
    ("R3", "回调未重新装载", rule_r3_callback_not_rearmed),
]


def run_all(
    board: Board,
    fw: FirmwareModel,
    src: SourceModel | None = None,
) -> list[Issue]:
    issues: list[Issue] = []
    for rule_id, _name, func in RULES:
        if rule_id in ("R2", "R3"):
            if src is None:
                continue
            issues.extend(func(board, fw, src))
        else:
            issues.extend(func(board, fw))
    issues.sort(key=lambda i: (i.order, i.gpio))
    return issues


def count_by_severity(issues: list[Issue]) -> dict[str, int]:
    out: dict[str, int] = {}
    for issue in issues:
        out[issue.severity] = out.get(issue.severity, 0) + 1
    return out
