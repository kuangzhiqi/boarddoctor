"""生成人看的 report.md 和机器看的 report.json。

报告是这个项目最终交付物里最重要的部分：评委和用户先看报告，才看代码。
所以格式上刻意做到"每一条都能照着改"。
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .firmware import FirmwareModel
from .model import Board
from .rules import RULES, SEVERITY_ORDER, Issue, count_by_severity
from .source import SourceModel

SEVERITY_LABEL = {
    "fatal": "致命",
    "high": "高",
    "medium": "中",
    "low": "低",
}
SEVERITY_ICON = {"fatal": "🟥", "high": "🟧", "medium": "🟨", "low": "⬜"}


def build_payload(
    board: Board,
    fw: FirmwareModel,
    issues: list[Issue],
    src: SourceModel | None = None,
) -> dict[str, Any]:
    return {
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "board": {
            "name": board.name,
            "parts": len(board.parts),
            "nets": len(board.nets),
            "mcu": board.mcu,
        },
        "firmware": {
            "device": fw.device,
            "source": fw.source,
            "pins": len(fw.pins),
        },
        "source": src.summary() if src else None,
        "summary": count_by_severity(issues),
        "total": len(issues),
        "issues": [i.as_dict() for i in issues],
        "rules": [{"id": rid, "name": name} for rid, name, _ in RULES],
    }


def render_markdown(
    board: Board,
    fw: FirmwareModel,
    issues: list[Issue],
    src: SourceModel | None = None,
) -> str:
    counts = count_by_severity(issues)
    lines: list[str] = []

    lines.append("# boarddoctor 体检报告")
    lines.append("")
    lines.append(f"- 生成时间：{_dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- 板子：**{board.name or '未命名'}**（{len(board.parts)} 个器件 / {len(board.nets)} 个网络）")
    lines.append(f"- 固件：{fw.device or '未知器件'}（{len(fw.pins)} 个引脚配置，来源 {fw.source}）")
    if src:
        lines.append(f"- 源码：{src.root}（{len(src.files)} 个文件）")
    lines.append("")

    lines.append("## 结论")
    lines.append("")
    if not issues:
        lines.append("**未发现问题。**")
    else:
        parts = [
            f"{SEVERITY_LABEL.get(k, k)} {v} 条"
            for k, v in sorted(counts.items(), key=lambda kv: SEVERITY_ORDER.get(kv[0], 9))
        ]
        lines.append(f"共 **{len(issues)}** 条问题：" + "，".join(parts))
    lines.append("")

    if issues:
        lines.append("## 问题清单")
        lines.append("")
        for index, issue in enumerate(issues, 1):
            icon = SEVERITY_ICON.get(issue.severity, "•")
            lines.append(f"### {index}. {icon} {issue.title}")
            lines.append("")
            lines.append(f"- 规则：`{issue.rule}`")
            lines.append(f"- 严重级：**{SEVERITY_LABEL.get(issue.severity, issue.severity)}**")
            if issue.gpio:
                lines.append(f"- 引脚：`{issue.gpio}`" + (f"（{issue.pin}）" if issue.pin else ""))
            if issue.net:
                lines.append(f"- 网络：`{issue.net}`")
            if issue.firmware:
                lines.append(f"- 固件配置：`{issue.firmware}`")
            lines.append("")
            if issue.message:
                lines.append(issue.message)
                lines.append("")
            if issue.evidence:
                lines.append("**证据**")
                lines.append("")
                for item in issue.evidence:
                    lines.append(f"- `{item}`")
                lines.append("")

    lines.append("## 检查范围")
    lines.append("")
    lines.append("| 规则 | 说明 |")
    lines.append("|---|---|")
    for rule_id, name, _ in RULES:
        lines.append(f"| {rule_id} | {name} |")
    lines.append("")
    lines.append("> boarddoctor 只做静态核验：不替代 DRC、不替代示波器、不做仿真。")
    lines.append("")

    return "\n".join(lines)


def write_reports(
    board: Board,
    fw: FirmwareModel,
    issues: list[Issue],
    src: SourceModel | None,
    markdown_path: str | Path,
    json_path: str | Path | None = None,
) -> tuple[Path, Path | None]:
    md_file = Path(markdown_path)
    md_file.parent.mkdir(parents=True, exist_ok=True)
    md_file.write_text(render_markdown(board, fw, issues, src), encoding="utf-8")

    json_file = None
    if json_path:
        json_file = Path(json_path)
        json_file.parent.mkdir(parents=True, exist_ok=True)
        json_file.write_text(
            json.dumps(build_payload(board, fw, issues, src), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return md_file, json_file
