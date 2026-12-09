"""一次性导出 lceda-pro 的 API 参考，供后续写导出脚本时对照。

用法（boarddoctor 目录下）：

    python tools\\dump_api.py

产物：docs/api-dump.json

说明：doc api 命令不需要打开编辑器，直接读客户端内置的接口定义，
比猜方法名可靠得多。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import eda  # noqa: E402

KEYWORDS = ["netlist", "bom", "drc", "manufacture", "schematic", "project", "pin"]

CLASSES = [
    "SCH_ManufactureData",
    "SCH_Drc",
    "DMT_Schematic",
    "DMT_Project",
    "PCB_ManufactureData",
]


def main() -> int:
    out: dict[str, object] = {}

    for kw in KEYWORDS:
        key = f"search:{kw}"
        try:
            out[key] = eda._run(["doc", "api", "--search", kw], timeout=120)
        except Exception as exc:  # noqa: BLE001
            out[key] = {"error": str(exc)}

    for cls in CLASSES:
        key = f"class:{cls}"
        try:
            out[key] = eda._run(["doc", "api", "--class-name", cls], timeout=120)
        except Exception as exc:  # noqa: BLE001
            out[key] = {"error": str(exc)}

    path = ROOT / "docs" / "api-dump.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    ok = sum(1 for v in out.values() if isinstance(v, dict) and "error" not in v)
    print(f"完成：{ok}/{len(out)} 项成功，写入 {path}")
    for k, v in out.items():
        if isinstance(v, dict) and "error" in v:
            print(f"  失败 {k}: {v['error'][:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
