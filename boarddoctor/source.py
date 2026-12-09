"""解析 STM32 HAL 工程源码，提取和"收不到数据"有关的证据。

只做正则 + 括号配对，不建语法树——目标工程是 CubeMX 生成的固定结构，
正则足够，而且出错时容易解释。

**先剥注释再匹配**，否则被注释掉的 `HAL_UART_Receive_IT` 会被当成存在，
这正是 R2 要抓的那类问题。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SKIP_DIRS = {"drivers", "cmsis", "middlewares", "output", "objects", "listing"}

_UART_INIT_RE = re.compile(r"\bMX_(USART|UART)(\d+)_(?:UART|USART)_Init\s*\(")
_READY_RE = re.compile(r"^\s*//\s*", re.MULTILINE)

# 所有"启动接收"的 HAL 接口
_RECEIVE_RE = re.compile(
    r"\bHAL_UART(?:Ex)?_(?:Receive_IT|Receive_DMA|ReceiveToIdle_IT|ReceiveToIdle_DMA)\s*\(\s*&?\s*(\w+)"
)
_CALLBACK_RE = re.compile(r"\bvoid\s+HAL_UART_RxCpltCallback\s*\([^)]*\)\s*\{")
_FPUTC_RE = re.compile(r"\bint\s+fputc\s*\(")
_DELAY_RE = re.compile(r"\bHAL_Delay\s*\(")


@dataclass
class Located:
    """一处代码位置。"""

    file: str
    line: int
    text: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line} {self.text.strip()[:80]}"


@dataclass
class Callback:
    name: str
    file: str
    line: int
    body: str
    rearms: bool
    uses_delay: bool


@dataclass
class SourceModel:
    root: str = ""
    files: list[str] = field(default_factory=list)
    uart_inits: dict[str, Located] = field(default_factory=dict)
    receive_active: dict[str, list[Located]] = field(default_factory=dict)
    receive_commented: dict[str, list[Located]] = field(default_factory=dict)
    callbacks: list[Callback] = field(default_factory=list)
    has_fputc: bool = False

    def summary(self) -> dict[str, object]:
        return {
            "root": self.root,
            "files": len(self.files),
            "uart_inits": sorted(self.uart_inits),
            "receive_active": {k: len(v) for k, v in self.receive_active.items()},
            "receive_commented": {k: len(v) for k, v in self.receive_commented.items()},
            "callbacks": [c.name for c in self.callbacks],
            "rearms": [c.rearms for c in self.callbacks],
            "has_fputc": self.has_fputc,
        }


def strip_comments(text: str) -> str:
    """把 `//` 与 `/* */` 内容替换成空格，保留换行和字符位置。"""

    out: list[str] = []
    i = 0
    n = len(text)
    state = "code"  # code | line | block | string | char
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line"
                out.append("  ")
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block"
                out.append("  ")
                i += 2
                continue
            if ch == '"':
                state = "string"
            elif ch == "'":
                state = "char"
            out.append(ch)
            i += 1
            continue
        if state == "line":
            if ch == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue
        if state == "block":
            if ch == "*" and nxt == "/":
                state = "code"
                out.append("  ")
                i += 2
                continue
            out.append("\n" if ch == "\n" else " ")
            i += 1
            continue
        # string / char
        if ch == "\\":
            out.append(ch)
            if i + 1 < n:
                out.append(text[i + 1])
            i += 2
            continue
        if (state == "string" and ch == '"') or (state == "char" and ch == "'"):
            state = "code"
        out.append(ch)
        i += 1
    return "".join(out)


def _extract_body(text: str, brace_pos: int) -> str:
    """从 `{` 位置开始，按括号配对取出函数体。"""

    depth = 0
    start = brace_pos
    for index in range(brace_pos, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return text[start:]


def _iter_sources(root: Path) -> list[Path]:
    out: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".c", ".h"}:
            continue
        parts = {p.lower() for p in path.relative_to(root).parts[:-1]}
        if parts & SKIP_DIRS:
            continue
        out.append(path)
    return out


def load_source(root: str | Path) -> SourceModel:
    root_path = Path(root)
    model = SourceModel(root=str(root_path))

    for path in _iter_sources(root_path):
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        model.files.append(str(path.relative_to(root_path)))
        code = strip_comments(raw)
        raw_lines = raw.splitlines()
        code_lines = code.splitlines()

        if _FPUTC_RE.search(code):
            model.has_fputc = True

        for line_no, line in enumerate(code_lines, 1):
            for match in _UART_INIT_RE.finditer(line):
                instance = f"{match.group(1)}{match.group(2)}"
                # 头文件里是声明，实现（.c）才是真的初始化，优先记 .c
                existing = model.uart_inits.get(instance)
                if existing is None or (
                    path.suffix.lower() == ".c" and not existing.file.lower().endswith(".c")
                ):
                    model.uart_inits[instance] = Located(
                        str(path.relative_to(root_path)), line_no, line
                    )
            for match in _RECEIVE_RE.finditer(line):
                handle = match.group(1)
                instance = handle.replace("huart", "USART").replace("husart", "USART").upper()
                model.receive_active.setdefault(instance, []).append(
                    Located(str(path.relative_to(root_path)), line_no, line)
                )

        # 注释里的接收调用
        for line_no, line in enumerate(raw_lines, 1):
            if line_no > len(code_lines):
                break
            if "Receive" not in line:
                continue
            if code_lines[line_no - 1].strip() == "" and line.strip().lstrip("/").strip():
                for match in _RECEIVE_RE.finditer(line.replace("//", " ")):
                    handle = match.group(1)
                    instance = handle.replace("huart", "USART").replace("husart", "USART").upper()
                    model.receive_commented.setdefault(instance, []).append(
                        Located(str(path.relative_to(root_path)), line_no, line)
                    )

        for match in _CALLBACK_RE.finditer(code):
            body = _extract_body(code, match.end() - 1)
            line_no = code[: match.start()].count("\n") + 1
            model.callbacks.append(
                Callback(
                    name="HAL_UART_RxCpltCallback",
                    file=str(path.relative_to(root_path)),
                    line=line_no,
                    body=body,
                    rearms=bool(_RECEIVE_RE.search(body)),
                    uses_delay=bool(_DELAY_RE.search(body)),
                )
            )

    return model
