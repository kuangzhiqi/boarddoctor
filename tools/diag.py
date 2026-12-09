"""诊断工程加载流程，并顺带查 openProject 的签名。

用法：

    python tools\\diag.py "D:\\...\\xxx.eprj3"

产物：docs/diag.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor import eda  # noqa: E402

DOC_TARGETS = [
    ("DMT_Project", "openProject"),
    ("DMT_Project", "getAllProjectsUuid"),
    ("DMT_Project", "getProjectInfo"),
    ("DMT_Producer", "x"),
]


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python tools\\diag.py <工程路径>")
        return 2
    project = sys.argv[1]

    print("[1/4] 查 openProject 签名 ...")
    docs = {}
    for cls, method in DOC_TARGETS[:3]:
        try:
            docs[f"{cls}.{method}"] = eda._run(
                ["doc", "api", "--class-name", cls, "--method-name", method], timeout=120
            )
        except Exception as exc:  # noqa: BLE001
            docs[f"{cls}.{method}"] = {"error": str(exc)}

    print("[2/4] doctor ...")
    state = eda.doctor()
    print("      connected =", state.get("connected"))
    if not state.get("connected"):
        print("      客户端没连上")
        return 2

    print("[3/4] open + 诊断 ...")
    session = eda.open_project(project)
    print("      session =", session)
    result = None
    try:
        result = eda.invoke(
            session,
            str(ROOT / "scripts" / "diag_project.js"),
            args={"path": project.replace("\\", "/")},
        )
    finally:
        eda.close(session)

    print("[4/4] 写文件 ...")
    path = ROOT / "docs" / "diag.json"
    path.write_text(
        json.dumps({"docs": docs, "run": result}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("写入:", path)

    for step in (result or {}).get("steps", []):
        flag = "OK " if step.get("ok") else "ERR"
        detail = ""
        if step.get("ok"):
            value = step.get("value")
            detail = json.dumps(value, ensure_ascii=False)[:200]
        else:
            detail = f"{step.get('error')}"
            if step.get("code"):
                detail += f" [code={step['code']}]"
        print(f"  [{flag}] {step.get('name')}: {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
