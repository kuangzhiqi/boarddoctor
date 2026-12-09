"""命令行入口。

当前可用：
    boarddoctor --version
    boarddoctor doctor                 # 检查环境（Python / lceda-pro / 工程路径）
    boarddoctor model validate X.json  # 校验一份 board.json 是否符合契约

尚未实现（W3–W7）：
    boarddoctor model build <工程>     # 从 .eprj3 生成 board.json
    boarddoctor check <工程>           # 跑六条规则
    boarddoctor mcp                    # 起 MCP 服务
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import (
    SCHEMA,
    __version__,
    eda,
    firmware,
    ioc as ioc_mod,
    mcp_server,
    netlist,
    report,
    rules,
    source,
)
from .model import Board, validate

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2


def _configure_stdio() -> None:
    """被重定向到管道时强制 UTF-8，否则中文在 Windows 上会变成乱码。

    直接跑在控制台里时不改（Python 走 WriteConsoleW，本来就不会乱）。
    """

    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _cmd_doctor(args: argparse.Namespace) -> int:
    print(f"boarddoctor {__version__}")
    print(f"python      : {sys.version.split()[0]}")
    print(f"schema      : {SCHEMA}")

    exe = eda.find_exe()
    if exe is None:
        print("lceda-pro   : 未找到（请安装嘉立创EDA 专业版并加入 PATH）")
    else:
        print(f"lceda-pro   : {exe}")
        try:
            state = eda.doctor()
            connected = state.get("connected")
            print(f"connected   : {connected}")
            print(f"endpoint    : {state.get('endpoint')}")
            if not connected:
                print("              → 先打开嘉立创EDA 客户端窗口再试")
        except eda.EdaError as exc:
            print(f"              → 探测失败：{exc}")

    if args.project:
        project = Path(args.project)
        if not project.exists():
            print(f"工程路径    : 不存在 {project}")
        else:
            files = list(project.glob("*.eprj3"))
            print(f"工程路径    : {project}")
            print(f"eprj3 文件  : {[f.name for f in files] or '未找到'}")

    return EXIT_OK


def _cmd_model_validate(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.file).read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        print(f"发现 {len(problems)} 个问题：")
        for p in problems:
            print(f"  - {p}")
        return EXIT_FINDINGS

    board = Board.from_dict(data)
    summary = board.summary()
    print("校验通过")
    print(f"  板子   : {summary['name']}")
    print(f"  MCU    : {summary['mcu']}")
    print(f"  器件   : {summary['parts']}")
    print(f"  网络   : {summary['nets']}")
    print(f"  电源网 : {summary['power_nets']}")
    if summary["unconnected_parts"]:
        print(f"  悬空器件: {summary['unconnected_parts']}")
    return EXIT_OK


def _cmd_model_build(args: argparse.Namespace) -> int:
    data = netlist.load_netlist_json(args.file)
    name = args.name or Path(args.file).stem
    board = netlist.from_jlc_netlist(
        data,
        name=name,
        source={"from": str(args.file)},
    )

    problems = validate(board.to_dict())
    if problems:
        print(f"生成的模型有 {len(problems)} 个问题：")
        for item in problems[:20]:
            print(f"  - {item}")
        return EXIT_FINDINGS

    board.save(args.output)
    info = netlist.stats(board)
    print(f"已生成 {args.output}")
    print(f"  板子   : {board.name}")
    print(f"  器件   : {info['parts']}")
    print(f"  网络   : {info['nets']}")
    print(f"  引脚   : {info['pins']}")
    print(f"  MCU    : {info['mcu']} {info['mcu_device']}".rstrip())
    print(f"  电源网 : {info['power_nets']}")
    return EXIT_OK


def _cmd_firmware_ioc(args: argparse.Namespace) -> int:
    project = ioc_mod.load_ioc(args.file)
    info = ioc_mod.summary(project)
    print(f"工程     : {info['project']}")
    print(f"MCU      : {info['mcu']}  ({info['package']})")
    print(f"工具链   : {info['toolchain']}")
    print(f"引脚数   : {info['pins']}")
    print(f"外设     : {info['peripherals']}")
    print(f"优先级组 : {info['priority_group']}")
    print(f"纯 GPIO  : {info['gpio']}")
    print("复用引脚 :")
    for item in info["peripheral_pins"]:
        print(f"  {item}")
    return EXIT_OK


def _cmd_check(args: argparse.Namespace) -> int:
    board = Board.load(args.board)
    fw = firmware.load_firmware(args.firmware)
    src = source.load_source(args.source) if args.source else None
    issues = rules.run_all(board, fw, src)

    print(f"板子  : {board.name}（{len(board.parts)} 器件 / {len(board.nets)} 网络）")
    print(f"固件  : {fw.device or '未知器件'}（{len(fw.pins)} 个引脚配置，来源 {fw.source}）")
    if src is not None:
        print(f"源码  : {src.root}（{len(src.files)} 个文件）")
    print()

    if not issues:
        print("未发现问题 ✅")
        return EXIT_OK

    for index, issue in enumerate(issues, 1):
        print(f"[{index}] {issue.severity.upper():6} {issue.rule}  {issue.title}")
        if issue.message:
            print(f"      {issue.message}")
        for line in issue.evidence:
            print(f"      · {line}")
        print()

    counts = rules.count_by_severity(issues)
    summary = "，".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: rules.SEVERITY_ORDER.get(kv[0], 9)))
    print(f"共 {len(issues)} 条：{summary}")

    if args.report or args.json:
        md_path = args.report or "report.md"
        md_file, json_file = report.write_reports(
            board, fw, issues, src, md_path, args.json
        )
        print(f"报告已写入：{md_file}" + (f"，{json_file}" if json_file else ""))
    return EXIT_FINDINGS


def _not_implemented(command: str, milestone: str) -> int:
    print(f"'{command}' 还没实现（计划 {milestone}）。")
    print("当前可用命令：doctor / model validate")
    return EXIT_USAGE


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="boarddoctor",
        description="把嘉立创EDA .eprj3 工程重建为可推理的电气模型，并与 STM32 固件交叉核验",
    )
    parser.add_argument("--version", action="version", version=f"boarddoctor {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_doctor = sub.add_parser("doctor", help="检查本机环境")
    p_doctor.add_argument("--project", help="顺带检查一个工程目录")
    p_doctor.set_defaults(func=_cmd_doctor)

    p_model = sub.add_parser("model", help="电气模型相关操作")
    model_sub = p_model.add_subparsers(dest="model_command", required=True)

    p_validate = model_sub.add_parser("validate", help="校验 board.json 是否符合契约")
    p_validate.add_argument("file")
    p_validate.set_defaults(func=_cmd_model_validate)

    p_build = model_sub.add_parser("build", help="从 JLCEDA 网表生成 board.json")
    p_build.add_argument("file", help="probe_cli 导出文件或 JLCEDA 网表 JSON")
    p_build.add_argument("-o", "--output", default="board.json")
    p_build.add_argument("--name", default="")
    p_build.set_defaults(func=_cmd_model_build)

    p_fw = sub.add_parser("firmware", help="固件工程相关操作")
    fw_sub = p_fw.add_subparsers(dest="firmware_command", required=True)
    p_ioc = fw_sub.add_parser("ioc", help="解析 CubeMX .ioc 并打印引脚配置")
    p_ioc.add_argument("file")
    p_ioc.set_defaults(func=_cmd_firmware_ioc)

    p_check = sub.add_parser("check", help="跑规则检查（板子 + 固件）")
    p_check.add_argument("board", help="board.json")
    p_check.add_argument("--firmware", required=True, help=".ioc 或 firmware.json")
    p_check.add_argument("--source", help="固件源码目录（可选，启用 R2/R3）")
    p_check.add_argument("--report", nargs="?", const="report.md", help="同时输出 markdown 报告")
    p_check.add_argument("--json", nargs="?", const="report.json", help="同时输出 JSON 报告")
    p_check.set_defaults(func=_cmd_check)

    p_mcp = sub.add_parser("mcp", help="启动 MCP 服务（stdio）")
    p_mcp.set_defaults(func=lambda _a: mcp_server.serve())

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
