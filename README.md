# boarddoctor

把嘉立创EDA 的 `.eprj3` 工程重建成一张可推理的电气模型，再和 STM32 固件交叉核验——告诉你这块板子为什么不动。

> 参赛作品 · #嘉立创EDA AI生态热身赛 · 工具生态赛道

---

## 它解决什么问题

工程编译通过、程序烧录成功，板子却不工作：串口发数据没返回、LED 常亮不闪、一进中断就卡死。

根因常常不是语法错误，而是**固件里的配置**和**原理图上的实际连接**对不上：

- PA9/PA10 在板上接的是 USB 转串口，CubeMX 却把它们配成普通 GPIO
- 开漏输出挂在没有上拉的网络上
- 复位脚只有电容没有上拉
- 配了 USART1，却没调 `HAL_UART_Receive_IT`

EDA 的 ERC/DRC 只查电路自身，编译器只看语法，串口助手只看现象。**没有人把两者放进同一个模型里核对。**

boarddoctor 就是干这个的：先把 `.eprj3` 变成"器件—网络—引脚"的图，推导每个网络的电气属性（上拉、串联电阻、电源域），再和 `.ioc` 与固件源码对齐，输出人话报告和可直接应用的 `.ioc` 补丁。

---

## 当前状态

**v0.2.0 · 已打通「.eprj3 → 网表 → 电气模型」。** 规则引擎尚未实现，请勿当成可用工具。

| 能力 | 状态 |
|---|---|
| `boarddoctor doctor` 环境自检 | ✅ 可用 |
| `boarddoctor model validate X.json` 校验电气模型 | ✅ 可用 |
| `.eprj3` → 网表（经 lceda-pro CLI） | ✅ 可用 |
| 网表 → `board.json` 电气模型 | ✅ 可用 |
| CubeMX `.ioc` 解析 | ✅ 可用 |
| R4 引脚功能冲突检查 | ✅ 可用 |
| R2 串口未启动接收（含被注释掉的调用） | ✅ 可用 |
| R3 回调未重新装载（只收一次） | ✅ 可用 |
| R5 I2C 上拉缺失/越界（电气推导） | ✅ 可用 |
| R1 复位/启动脚电平不定 | ✅ 可用 |
| R6 中断内阻塞调用 | ✅ 可用 |
| `report.md` / `report.json` 输出 | ✅ 可用 |
| MCP 服务（5 个工具） | ✅ 可用 |
| `.ioc` 补丁生成 | ⬜ W7 |

---

## 快速开始

### 环境要求

- Python 3.10+（无第三方依赖，不需要 `pip install`）
- 嘉立创EDA 专业版桌面客户端 4.1.70+（内置 `lceda-pro` 命令行）

### 运行

```bash
python -m boarddoctor --version
python -m boarddoctor doctor
python -m boarddoctor model validate tests/fixtures/case_a/board.json
```

### 测试

```bash
python -m unittest discover -s tests -v
```

Windows 下没有 `make` 时：

```bat
make.bat test
```

---

## 数据契约

`board.json` 是网表解析与规则引擎之间的唯一接口，带 `schema` 版本号，字段变更必须升版本。

```json
{
  "schema": "boarddoctor/board@1",
  "name": "stm32f103-mini",
  "mcu": "U1",
  "parts": [
    { "designator": "U1", "value": "STM32F103RCT6", "device": "STM32F103RCT6",
      "footprint": "LQFP-64", "lcsc": "C8323" }
  ],
  "nets": [
    { "name": "I2C_SCL", "pins": ["U1.58", "R4.1", "J1.2"], "power": false }
  ]
}
```

引脚一律写成 `位号.引脚号`（如 `U1.58`），方便做集合运算与定位。

---

## 目录结构

```
boarddoctor/
├─ boarddoctor/
│  ├─ model.py        电气模型与 JSON 契约（已可用）
│  ├─ eda.py          lceda-pro 调用封装
│  └─ cli.py          命令行入口
├─ scripts/
│  ├─ probe.js        在编辑器里探测可用的 API
│  └─ export_netlist.js  导出网表与 BOM（W2 待验证）
├─ tests/
│  ├─ fixtures/case_a/board.json   示例板
│  └─ test_model.py
├─ docs/
│  ├─ acceptance.md   验收表
│  ├─ pitfalls.md     踩坑规则库（规则引擎的原料）
│  ├─ cli-notes.md    lceda-pro 命令备忘与踩坑
│  └─ devlog/         开发日志
└─ Makefile / make.bat
```

---

## 开发路线

| 周 | 内容 |
|---|---|
| W1 | 骨架、数据契约、踩坑库 |
| W2 | 打通 `lceda-pro`，导出网表（最大风险） |
| W3 | 网表 → `board.json` 图模型 |
| W4 | 电气属性推导 + `.ioc` 解析 |
| W5–W6 | 六条规则 + 三个案例 |
| W7 | MCP 服务 + `.ioc` 补丁 |
| W8 | 测试固化、CI |
| W9 | 视频、提交 |

---

## 边界

只覆盖 **STM32F103 + HAL + 嘉立创EDA 专业版工程**。不做 PCB 几何检查，不做仿真，不替代人工评审。

---

## 许可

MIT，见 [LICENSE](LICENSE)。
