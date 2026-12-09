# 用 MCP 接入 AI Agent

`boarddoctor` 自带一个 MCP 服务，任何支持 MCP 的宿主（Claude Code、DeepSeek Harness、
Cursor 等）都能直接调用它。

## 启动

```bash
cd boarddoctor
python -m boarddoctor mcp
```

它走 stdio：读标准输入、写标准输出，每行一条 JSON-RPC 消息。日志一律不打印到 stdout，
避免污染协议。

## 宿主配置

不同宿主的写法不一样，核心只有三件事：

| 项 | 值 |
|---|---|
| 命令 | `python` |
| 参数 | `-m boarddoctor mcp` |
| 工作目录 | 本仓库根目录 |

Claude Code 的例子：

```bash
claude mcp add boarddoctor -- python -m boarddoctor mcp
```

DeepSeek Harness、Cursor 等在图形界面里添加"本地 stdio MCP 服务"，命令和参数填上面那两行。

## 五个工具

| 工具 | 作用 | 典型问法 |
|---|---|---|
| `board_summary` | 板子概览 | "这块板有几路电源？" |
| `find_net` | 查网络 | "I2C_SCL 上挂了什么？" |
| `pin_report` | 查引脚 | "PA13 在板上接的是什么？" |
| `run_checks` | 跑规则 | "帮我体检这个工程" |
| `write_report` | 出报告 | "生成一份报告" |

## 一次真实的调用

请求：

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call",
 "params":{"name":"pin_report",
           "arguments":{"board":"docs/board.json","gpio":"PA13",
                        "firmware":"tests/fixtures/case_c/prompt-badge-fw.json"}}}
```

返回：

```json
{
  "found": true,
  "gpio": "PA13",
  "pin": "U1.34",
  "net": "SWDIO",
  "net_pins": ["U1.34", "..."],
  "power": false,
  "firmware_signal": "SYS_JTMS-SWDIO"
}
```

Agent 拿到这段，就能自己判断"固件把 SWDIO 当成普通输出用会不会导致烧不进去"，
而不需要人去翻原理图。

## 为什么不用官方 SDK

本机装不了包（没有 pip 网络），而且协议本身就三件事：`initialize`、`tools/list`、
`tools/call`。手写 150 行反而少一层依赖，评测环境 clone 下来直接能跑。
