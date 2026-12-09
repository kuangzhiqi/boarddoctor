# boarddoctor

把嘉立创EDA 的 `.eprj3` 工程重建成一张可推理的电气模型，再和 STM32 固件交叉核验——
告诉你这块板子为什么不动。

> 参赛作品 · `#嘉立创EDA AI生态热身赛` · 工具生态赛道

---

## 它解决什么问题

工程编译通过、程序烧录成功，板子却不工作：串口发数据没返回、LED 常亮不闪、一进中断就卡死。

根因常常不是语法错误，而是**固件里的配置**和**原理图上的实际连接**对不上：

- PA13/PA14 在板上是 SWD 调试口，固件却把它们配成普通 GPIO —— 于是再也烧不进去
- I2C 网络少了一颗上拉电阻 —— 开漏总线永远拉不高，通信超时
- BOOT0 悬空 —— 启动模式不确定，烧录成功但板子不动
- 配了 USART1，却没调用 `HAL_UART_Receive_IT`

EDA 的 ERC/DRC 只查电路自身，编译器只看语法，串口助手只看现象。
**没有人把两者放进同一个模型里核对。**

boarddoctor 干的就是这件事：先把 `.eprj3` 变成"器件—网络—引脚"的图，
推导每个网络的电气属性（上拉、串阻、电源域），再和 `.ioc` 与固件源码对齐，
输出人话报告和可应用的补丁。

### 一个真实数据点

官方的 294 器件示例板 `prompt-badge-4layer`，原理图 DRC 只有 **2 条 warning、0 个 error**。
DRC 全绿，但它照样可能存在软硬件不一致——因为 DRC 从来不看固件。

---

## 现在能做什么

| 能力 | 状态 |
|---|---|
| `.eprj3` → 网表（经 `lceda-pro` CLI） | ✅ |
| 网表 → `board.json` 电气模型 | ✅ |
| CubeMX `.ioc` 解析 | ✅ |
| HAL 源码解析（含剥注释） | ✅ |
| 六条规则（R1–R6） | ✅ |
| `report.md` / `report.json` | ✅ |
| MCP 服务（5 个工具） | ✅ |
| `.ioc` 补丁生成 | ⬜ 计划中 |

---

## 快速开始

### 环境

- Python 3.10+（**零第三方依赖**，不需要 `pip install`）
- 可选：嘉立创EDA 专业版 4.1.70+（只有从 `.eprj3` 导网表时才需要）

### 跑测试

```bash
python -m unittest discover -s tests -v
```

### 体检一个工程

```bash
python -m boarddoctor check docs/board.json \
  --firmware tests/fixtures/case_c/prompt-badge-fw-faulty.json \
  --source tests/fixtures/case_e_src \
  --report report.md --json report.json
```

### 从零跑通一条真实链路

```bash
# 1. 打开工程（返回 sessionId）
lceda-pro open --path "D:/proj/xxx.eprj3"

# 2. 导出网表 + BOM + DRC
python tools/probe_cli.py "D:/proj/xxx.eprj3" --script scripts/export_netlist.js --out docs/netlist-raw.json

# 3. 生成电气模型
python -m boarddoctor model build docs/netlist-raw.json -o docs/board.json --name my-board

# 4. 体检
python -m boarddoctor check docs/board.json --firmware path/to/project.ioc
```

---

## 架构

```
.eprj3 工程
   │  lceda-pro open / invoke
   ├─ getNetlistFile        ──┐
   ├─ getBomFile            ──┤
   └─ sch_Drc.check         ──┤
                              ▼
                  网表解析 → 电气模型 board.json
                  （器件 ↔ 网络 ↔ 引脚 二分图）
                              │
                  电气推导：上拉 / 下拉 / 串阻 / 对地电容
                              │
固件工程                       │
   ├─ .ioc（引脚功能）         │
   ├─ firmware.json（非 CubeMX）│
   └─ 源码（外设 / 回调）      │
                              ▼
                       规则引擎 R1–R6
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
   report.md            终端输出              MCP server
   report.json                          （5 个工具给 AI 用）
```

---

## 六条规则

| ID | 抓什么 | 判据 |
|---|---|---|
| R1 | 复位/启动脚电平不定 | NRST 无上拉→high；无对地电容→low；BOOT0 无上拉也无下拉→high |
| R2 | 串口配了没开接收 | 初始化了但无启动接收调用；调用被注释掉→high |
| R3 | 只能收一次 | `HAL_UART_RxCpltCallback` 里没有重新装载接收 |
| R4 | 引脚功能冲突 | 固件当 GPIO，板上却是 USB/SWD/I2C/SPI/UART/OSC 总线 |
| R5 | I2C 上拉缺失/越界 | 网络上找不到到电源的电阻；阻值不在 1k–10k |
| R6 | 中断内阻塞 | 回调里出现 `HAL_Delay` |

R1/R5 的判定基于**拓扑推导**：把网络上的器件和它们的另一端找出来，看有没有电阻连到电源。
把器件删掉、网络名不动，规则照样能发现——见 [案例 G](docs/cases.md)。

---

## 六个可复现的案例

全部在 [docs/cases.md](docs/cases.md)，不依赖 EDA 客户端。

| 案例 | 内容 | 预期 |
|---|---|---|
| A | 正确板 + 正确固件 | 0 误报 |
| B | USB 串口两脚当 LED | 2 条 fatal |
| C | 294 器件真实板 + 4 处故障 | 4/4 检出 |
| D | 接收调用被注释 | R2 |
| E | 回调没重新装载 | R3 |
| F | 中断里 `HAL_Delay` | R6 |
| G | 删掉上拉/电容 | R1 + R5 |

---

## 接给 AI 用（MCP）

```bash
python -m boarddoctor mcp
```

五个工具：`board_summary`、`find_net`、`pin_report`、`run_checks`、`write_report`。
接进 Claude Code：

```bash
claude mcp add boarddoctor -- python -m boarddoctor mcp
```

之后可以直接问"PA13 在板上接的是什么"，Agent 自己调工具、自己答。
详见 [docs/mcp.md](docs/mcp.md)。

---

## 数据契约

`board.json` 是解析层与规则层之间唯一的接口，带版本号，字段变更必须升版本。

```json
{
  "schema": "boarddoctor/board@2",
  "name": "stm32f103-mini",
  "mcu": "U1",
  "pin_names": { "U1.42": "PA9" },
  "parts": [
    { "designator": "R4", "value": "4.7kΩ", "device": "RES", "footprint": "0603", "lcsc": "C23162" }
  ],
  "nets": [
    { "name": "I2C_SCL", "pins": ["U1.58", "R4.1", "J1.2"], "power": false }
  ]
}
```

`pin_names` 是关键：网表里本来就有 `PB6`、`PA13/SWDIO` 这样的引脚名，
所以固件和原理图能直接按 `U1 + PA13` 对齐，**不需要为每颗芯片维护引脚表**。

---

## 三个设计决定

**1. 网表用 JSON 不用文本格式**

`getNetlistFile` 支持 `Protel2`（文本）和 `JLCEDA`（JSON）。JSON 里
`components[uuid].pinInfoMap[pin].net` 直接给出引脚到网络，不用写文本解析器。
Protel2 那份 407 KB 的文本可以用来交叉校验，但不是主路径。

**2. 剥注释后再匹配源码**

被注释掉的 `HAL_UART_Receive_IT` 如果被正则当成存在，R2 就永远报不出来。
`source.py` 用状态机把 `//` 与 `/* */` 换成空格，**保留换行和字符位置**，行号不会错，
字符串里的 `http://` 也不会被误伤。

**3. MCP 不用官方 SDK**

手写 JSON-RPC 约 150 行，好处是零依赖——评委 clone 下来直接能跑，
不用先 `pip install` 一堆东西。

---

## 边界

- 只覆盖 **STM32F103 + HAL + CubeMX**；Arduino / ESP-IDF 等未适配
- 只做静态核验：**不替代 DRC、不替代示波器、不做仿真**
- R3 只覆盖"回调未重新装载"，**不覆盖环形缓冲内部实现的满判断**
- 器件值来自 BOM 的 `Value` 字段，写法异常（如 `4K7`）可能解析不出阻值

写清边界比吹功能更能得分。

---

## 目录结构

```
boarddoctor/
├─ boarddoctor/
│  ├─ model.py        电气模型与 JSON 契约
│  ├─ netlist.py      JLCEDA 网表 → 模型
│  ├─ electrical.py   上拉/下拉/电容推导
│  ├─ ioc.py          CubeMX .ioc 解析
│  ├─ firmware.py     固件模型（.ioc / firmware.json 归一）
│  ├─ source.py       HAL 源码解析（剥注释）
│  ├─ rules.py        R1–R6
│  ├─ report.py       报告生成
│  └─ mcp_server.py   MCP 服务
├─ scripts/           lceda-pro 探测与导出脚本
├─ tools/             驱动 CLI 的小工具
├─ tests/             75 个测试 + 六个案例的 fixtures
└─ docs/
   ├─ cases.md        复现步骤
   ├─ acceptance.md   验收表
   ├─ pitfalls.md     踩坑规则库
   ├─ setup.md        Windows 环境搭建
   └─ devlog/         每日开发日志
```

---

## 开发记录

| 阶段 | 内容 | 日志 |
|---|---|---|
| W1 | 环境、骨架、数据契约 | [W1](docs/devlog/W1.md) |
| W2–W3 | 打通网表导出、电气模型 | [W2](docs/devlog/W2.md) |
| W4 | `.ioc` 解析 | [W4](docs/devlog/W4.md) |
| W5 | R4 规则 | [W5](docs/devlog/W5.md) |
| W6 | R2/R3 源码规则 | [W6](docs/devlog/W6.md) |
| W7 | 电气推导 + R1/R5/R6 | [W7](docs/devlog/W7.md) |

---

## 许可

MIT，见 [LICENSE](LICENSE)。
