"""驱动 lceda-pro：打开工程 → 等加载完 → 执行脚本 → 关闭会话 → 结果落盘。

用法（在 boarddoctor 目录下）：

    python tools\\probe_cli.py "D:\\...\\xxx.eprj3"
    python tools\\probe_cli.py "D:\\...\\xxx.eprj3" --script scripts\\export_netlist.js --out docs\\netlist-raw.json

为什么要轮询：open --path 只保证窗口建好，不保证工程加载完。
294 个器件、7.6MB 的工程要几十秒，早调用只会拿到一堆 null。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import eda  # noqa: E402


def wait_until_loaded(session: str, timeout_s: int = 180) -> bool:
    """轮询到工程就绪（或至少有原理图）。"""

    ready_js = str(ROOT / "scripts" / "ready.js")
    deadline = time.time() + timeout_s
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        try:
            state = eda.invoke(session, ready_js)
        except eda.EdaError as exc:
            print(f"      轮询 {attempt}: 调用失败 {exc}")
            time.sleep(2)
            continue

        state = state or {}
        ready = state.get("ready")
        schematics = state.get("schematics")
        print(
            f"      轮询 {attempt}: state={state.get('state')} "
            f"ready={ready} 原理图={schematics} 图页={state.get('pages')}"
        )
        if ready or (schematics or 0) > 0:
            return True
        time.sleep(2)
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project", help=".eprj3 工程路径")
    parser.add_argument("--script", default=str(ROOT / "scripts" / "probe.js"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "probe-output.json"))
    parser.add_argument("--wait", type=int, default=180, help="最长等待加载秒数")
    args = parser.parse_args()

    print("[1/5] doctor ...")
    state = eda.doctor()
    print("      connected =", state.get("connected"))
    if not state.get("connected"):
        print("      客户端没连上：先把嘉立创EDA 打开，再跑一次")
        return 2

    print("[2/5] open ...", args.project)
    session = eda.open_project(args.project)
    print("      session =", session)

    value = None
    try:
        print("[3/5] 等待工程加载 ...")
        loaded = wait_until_loaded(session, args.wait)
        if not loaded:
            print("      超时：工程没在预期时间内加载完")

        print("[4/5] invoke", args.script)
        value = eda.invoke(session, args.script)
    finally:
        print("[5/5] close session")
        eda.close(session)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    print("结果已写入:", out, f"({out.stat().st_size / 1024:.0f} KB)")

    if isinstance(value, dict):
        print("--- 摘要 ---")
        for key in ("projectReady", "pickedSchematic", "pageUuid", "docReady"):
            if key in value:
                print(f"  {key}: {value[key]}")
        if value.get("schematics"):
            names = [s.get("name") for s in value["schematics"]]
            pages = sum(len(s.get("pages") or []) for s in value["schematics"])
            print(f"  原理图: {names}（共 {pages} 个图页）")
        for fmt, item in (value.get("netlist") or {}).items():
            if item:
                print(
                    f"  网表[{fmt}]: {item.get('name')} {item.get('chars')} 字符"
                    f"{'（已截断）' if item.get('truncated') else ''}"
                )
            else:
                print(f"  网表[{fmt}]: 空")
        if value.get("bom"):
            print(f"  BOM: {value['bom'].get('name')} {value['bom'].get('chars')} 字符")
        if isinstance(value.get("drc"), list):
            print(f"  DRC 违规项: {len(value['drc'])}")
        for err in value.get("errors") or []:
            print(f"  [!] {err.get('where')}: {str(err.get('message'))[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
