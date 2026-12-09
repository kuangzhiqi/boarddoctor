"""查具体方法的签名（参数、返回值、备注）。

用法（boarddoctor 目录下）：

    python tools\\dump_methods.py

产物：docs/api-methods.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import eda  # noqa: E402

TARGETS = [
    ("SCH_ManufactureData", "getNetlistFile"),
    ("SCH_ManufactureData", "getBomFile"),
    ("SCH_Netlist", "getNetlist"),
    ("SCH_Drc", "check"),
    ("DMT_Schematic", "getAllSchematicsInfo"),
    ("DMT_Project", "getCurrentProjectInfo"),
    ("DMT_Project", "waitForReady"),
    ("SCH_Document", "waitForAllDocsConsistent"),
]


def main() -> int:
    out: dict[str, object] = {}
    for cls, method in TARGETS:
        key = f"{cls}.{method}"
        try:
            out[key] = eda._run(
                ["doc", "api", "--class-name", cls, "--method-name", method],
                timeout=120,
            )
        except Exception as exc:  # noqa: BLE001
            out[key] = {"error": str(exc)}

    path = ROOT / "docs" / "api-methods.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    ok = sum(1 for v in out.values() if isinstance(v, dict) and "error" not in v)
    print(f"完成：{ok}/{len(out)} 项成功，写入 {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
