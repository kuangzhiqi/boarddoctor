"""规则引擎。

每条规则是 `(Board, FirmwareModel) -> list[Issue]` 的纯函数，不读写文件、不调外部服务，
所以结果可复现、可测试。

v1 只实现 R4（引脚功能冲突）。其余规则按 W5–W6 的排期逐步加。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from . import electrical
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


_I2C_NET_RE = re.compile(r"(^|_)(SCL|SDA)\d*($|_)", re.IGNORECASE)

# I2C 上拉的合理区间（欧姆）。标准模式常见 1k~10k。
I2C_PULLUP_MIN = 1000.0
I2C_PULLUP_MAX = 10000.0


def rule_r5_i2c_pullup(board: Board, fw: FirmwareModel) -> list[Issue]:
    """R5：I2C 网络必须有上拉，且阻值落在合理区间。"""

    issues: list[Issue] = []
    for net in board.nets:
        if not _I2C_NET_RE.search(net.name):
            continue

        ups = electrical.pullups(board, net.name)
        if not ups:
            issues.append(
                Issue(
                    rule="R5",
                    severity="high",
                    title=f"I2C 网络 {net.name} 没有上拉电阻",
                    net=net.name,
                    message=(
                        "I2C 是开漏总线，没有上拉就永远拉不高，表现为通信超时或完全没反应。"
                        "很多芯片内部上拉很弱，长线或高速下不够用。"
                    ),
                    evidence=[
                        f"网络 {net.name} 共 {len(net.pins)} 个引脚：{', '.join(net.pins[:6])}",
                        "在整板器件里找不到一端接该网络、另一端接电源的电阻",
                    ],
                )
            )
            continue

        best = min(ups, key=lambda item: item[1])
        if best[1] < I2C_PULLUP_MIN or best[1] > I2C_PULLUP_MAX:
            issues.append(
                Issue(
                    rule="R5",
                    severity="medium",
                    title=f"I2C 网络 {net.name} 上拉阻值 {_fmt_ohms(best[1])} 超出 1k–10k",
                    net=net.name,
                    message="阻值过小会增加静态电流并抬高上升沿要求，过大则上升沿变慢、高速下容易出错。",
                    evidence=[f"{best[0]} = {_fmt_ohms(best[1])}"],
                )
            )
    return issues


def _fmt_ohms(ohms: float) -> str:
    if ohms >= 1000:
        return f"{ohms / 1000:g}kΩ"
    return f"{ohms:g}Ω"


def rule_r1_reset_boot(board: Board, fw: FirmwareModel) -> list[Issue]:
    """R1：复位与启动脚必须有确定的电平。"""

    issues: list[Issue] = []

    nrst = board.net("NRST")
    if nrst and len(nrst.pins) >= 2:
        if not electrical.pullups(board, "NRST"):
            issues.append(
                Issue(
                    rule="R1",
                    severity="high",
                    title="复位网络 NRST 没有上拉电阻",
                    net="NRST",
                    message="复位脚悬空时电平不确定，可能随机复位或起不来。",
                    evidence=[f"NRST 连接：{', '.join(nrst.pins)}"],
                )
            )
        if not electrical.caps_to_gnd(board, "NRST"):
            issues.append(
                Issue(
                    rule="R1",
                    severity="low",
                    title="复位网络 NRST 没有对地电容",
                    net="NRST",
                    message="缺 100nF 时按键复位容易抖动，也可能受干扰误复位。",
                    evidence=[f"NRST 连接：{', '.join(nrst.pins)}"],
                )
            )

    boot0 = board.net("BOOT0")
    if boot0 and len(boot0.pins) >= 2:
        ups = electrical.pullups(board, "BOOT0")
        downs = electrical.pulldowns(board, "BOOT0")
        if not ups and not downs:
            issues.append(
                Issue(
                    rule="R1",
                    severity="high",
                    title="启动脚 BOOT0 既没有上拉也没有下拉",
                    net="BOOT0",
                    message="BOOT0 悬空时启动模式不确定，可能进不了 Flash，表现为烧录成功但板子不动。",
                    evidence=[f"BOOT0 连接：{', '.join(boot0.pins)}"],
                )
            )
    return issues


def rule_r6_blocking_in_isr(board: Board, fw: FirmwareModel, src: SourceModel) -> list[Issue]:
    """R6：中断回调里调用阻塞函数。"""

    issues: list[Issue] = []
    for callback in src.callbacks:
        if not callback.uses_delay:
            continue
        issues.append(
            Issue(
                rule="R6",
                severity="high",
                title=f"{callback.name} 里调用了 HAL_Delay",
                message=(
                    "HAL_Delay 依赖 SysTick 中断，在中断上下文里调用且优先级不低于 SysTick 时"
                    "会死锁——现象是收到一次数据后整块板卡住。"
                ),
                evidence=[f"{callback.file}:{callback.line}", "回调体内出现 HAL_Delay"],
            )
        )
    return issues


RULES: list[tuple[str, str, Callable[..., list[Issue]]]] = [
    ("R4", "引脚功能冲突", rule_r4_pin_conflict),
    ("R2", "串口未启动接收", rule_r2_uart_not_started),
    ("R3", "回调未重新装载", rule_r3_callback_not_rearmed),
    ("R5", "I2C 上拉缺失或越界", rule_r5_i2c_pullup),
    ("R1", "复位/启动脚电平不定", rule_r1_reset_boot),
    ("R6", "中断内阻塞调用", rule_r6_blocking_in_isr),
]


def run_all(
    board: Board,
    fw: FirmwareModel,
    src: SourceModel | None = None,
) -> list[Issue]:
    issues: list[Issue] = []
    for rule_id, _name, func in RULES:
        if rule_id in ("R2", "R3", "R6"):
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
