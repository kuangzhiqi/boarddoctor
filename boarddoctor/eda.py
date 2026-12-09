"""嘉立创EDA 命令行客户端（lceda-pro）的封装。

命令行客户端内置于嘉立创EDA 专业版桌面客户端，本体就是编辑器程序。
所有命令返回统一 JSON 信封：{"ok": bool, "value": ..., "error": {...}}。

注意（官方文档明确写了）：
- PowerShell 直接捕获该程序的 stdout 会得到空字符串，脚本里必须用
  subprocess 捕获（本模块就是这么做的），不要在 PowerShell 里用管道取值。
- 路径用正斜杠。
- 每次 open 出来的会话用完要 close --destroy，否则窗口会越堆越多。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any

EXE_NAMES = ("lceda-pro", "easyeda-pro")

ENV_OVERRIDE = "BOARDDOC_LCEDA_EXE"

CANDIDATE_PATHS = (
    r"C:\Program Files\lceda-pro\lceda-pro.exe",
    r"C:\Program Files (x86)\lceda-pro\lceda-pro.exe",
    r"C:\Program Files\easyeda-pro\easyeda-pro.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\lceda-pro\lceda-pro.exe"),
    r"D:\stm32Cube\lceda-pro\lceda-pro.exe",
)


class EdaError(RuntimeError):
    """调用 lceda-pro 失败。"""


def find_exe() -> str | None:
    override = os.environ.get(ENV_OVERRIDE)
    if override and os.path.isfile(override):
        return override
    for name in EXE_NAMES:
        found = shutil.which(name)
        if found:
            return found
    for path in CANDIDATE_PATHS:
        if os.path.isfile(path):
            return path
    return None


def _run(args: list[str], timeout: int = 120) -> dict[str, Any]:
    exe = find_exe()
    if exe is None:
        raise EdaError(
            "找不到 lceda-pro。请安装嘉立创EDA 专业版桌面客户端（4.1.70 及以上），"
            "并确认安装目录已加入 PATH。"
        )

    try:
        proc = subprocess.run(
            [exe, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise EdaError(f"命令超时：{' '.join(args)}") from exc

    raw = (proc.stdout or "").strip()
    if not raw:
        raise EdaError(
            f"lceda-pro 没有输出（退出码 {proc.returncode}）。\n"
            f"stderr: {(proc.stderr or '').strip()[:500]}"
        )

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise EdaError(f"返回内容不是 JSON：{raw[:300]}") from exc


def doctor() -> dict[str, Any]:
    """探测端点状态。返回 {"connected": bool, ...}。"""

    return _run(["doctor"], timeout=30).get("value", {})


def open_project(path: str) -> str:
    """打开一个 .eprj3 工程，返回 sessionId。"""

    envelope = _run(["open", "--path", path.replace("\\", "/")], timeout=300)
    if not envelope.get("ok"):
        raise EdaError(f"打开工程失败：{envelope.get('error')}")
    return envelope["value"]["sessionId"]


def invoke(session: str, code_file: str, args: dict[str, Any] | None = None) -> Any:
    """在会话里执行一段 JavaScript（从文件读，避开 32KB 命令行限制）。"""

    cmd = ["invoke", "--session", session, "--code-file", code_file.replace("\\", "/")]
    if args is not None:
        cmd += ["--args", json.dumps(args, ensure_ascii=False)]
    envelope = _run(cmd, timeout=600)
    if not envelope.get("ok"):
        raise EdaError(f"invoke 失败：{envelope.get('error')}")
    return envelope.get("value")


def close(session: str) -> None:
    """关闭会话并销毁窗口。"""

    try:
        _run(["session", "close", "--session", session, "--destroy"], timeout=30)
    except EdaError:
        # 关闭失败不该影响主流程
        pass
