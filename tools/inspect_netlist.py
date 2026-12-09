"""探查 JLCEDA 网表 JSON 的结构，输出成 markdown 方便阅读。"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
raw = json.loads((ROOT / "docs" / "netlist-raw.json").read_text(encoding="utf-8"))
text = raw["netlist"]["JLCEDA"]["text"]
data = json.loads(text)

lines = []
lines.append("# JLCEDA 网表结构探查\n")
lines.append(f"顶层键：{list(data.keys())}\n")

comp = data.get("components") or {}
lines.append(f"components 数量：{len(comp)}")
lines.append(f"components 类型：{type(comp).__name__}\n")

first_id, first = next(iter(comp.items()))
lines.append(f"## 第一个器件 `{first_id}`")
lines.append(f"器件对象的键：{list(first.keys())}")
lines.append("```json")
lines.append(json.dumps(first, ensure_ascii=False, indent=2)[:2500])
lines.append("```\n")

for k in data.keys():
    if k == "components":
        continue
    v = data[k]
    lines.append(f"## 顶层 `{k}`")
    lines.append(f"类型：{type(v).__name__}，长度：{len(v) if hasattr(v, '__len__') else 'n/a'}")
    lines.append("```json")
    lines.append(json.dumps(v, ensure_ascii=False, indent=2)[:2000])
    lines.append("```\n")

(ROOT / "docs" / "netlist-structure.md").write_text("\n".join(lines), encoding="utf-8")
print("written docs/netlist-structure.md", len("\n".join(lines)), "chars")
