"""驱动 lceda-pro：打开工程 → 执行探测脚本 → 关闭会话 → 结果落盘。

用法（在 boarddoctor 目录下）：

    python tools\\probe_cli.py "D:\\...\\xxx.eprj3"

产物：docs/probe-output.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import eda  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("project", help=".eprj3 工程路径")
    parser.add_argument("--script", default=str(ROOT / "scripts" / "probe.js"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "probe-output.json"))
    args = parser.parse_args()

    print("[1/4] doctor ...")
    state = eda.doctor()
    print("      connected =", state.get("connected"))
    if not state.get("connected"):
        print("      客户端没连上：先把嘉立创EDA 打开，再跑一次")
        return 2

    print("[2/4] open ...", args.project)
    session = eda.open_project(args.project)
    print("      session =", session)

    value = None
    try:
        print("[3/4] invoke", args.script)
        value = eda.invoke(session, args.script)
    finally:
        print("[4/4] close session")
        eda.close(session)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    print("结果已写入:", out)
    print(json.dumps(value, ensure_ascii=False, indent=2)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
