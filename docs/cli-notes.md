# lceda-pro 命令备忘

官方文档：<https://prodocs.lceda.cn/storage/texts/api/guide/cli-for-ai.md>
（页面可能滞后，**以本机 `lceda-pro --help` 为准**）

## 基本命令

```bash
lceda-pro doctor                                   # 探测端点，看 connected 是否为 true
lceda-pro open --path "D:/proj/xxx.eprj3"          # 返回 sessionId
lceda-pro invoke --session <id> --code-file a.js   # 在编辑器里跑 JS
lceda-pro session list                             # 列出会话
lceda-pro session close --session <id> --destroy   # 关闭并销毁窗口
lceda-pro doc api --search netlist                 # 查 API
lceda-pro doc format --class-name TMSchComponent   # 查格式字段
lceda-pro format validate --file x.esch2           # 校验手写的工程文件
```

## 返回格式

所有命令统一返回 JSON 信封：

```json
{ "ok": true, "value": {}, "logs": [], "durationMs": 12 }
```

只需要判断最外层 `ok`。两个例外：

- `invoke` 的 `ok:true` 只代表"代码跑完了"，业务是否成功要看 `value`
- `format validate` 的 `ok:true` 可能同时带 `value.ok:false`

## 四个坑（按踩到的概率排序）

### 1. PowerShell 抓不到 stdout

官方原文：PowerShell 用 `$x = & lceda-pro --help` 或 `& lceda-pro --help > out.txt` 都拿不到内容。

- 用 `cmd` 或 Git Bash
- 或 `| Out-String` / `Start-Process -Wait -RedirectStandardOutput`
- 我们的 `boarddoctor/eda.py` 用 `subprocess` 捕获，不受影响

### 2. 路径

- 一律用正斜杠 `D:/proj/x.eprj3`
- 工程目录别带中文和空格

### 3. 会话泄漏

每次 `open` 都会开一个窗口。脚本里务必 `session close --destroy`，否则开几十个窗口后内存爆掉。

### 4. `.eprj3` 是双向同步的

编辑器保存会立刻落盘，磁盘改动也会被编辑器重读。**不要一边开着编辑器一边改文件**，会打架。我们只读不写。

## 找可执行文件

```powershell
Get-Command lceda-pro
```

常见位置：

- `C:\Program Files\lceda-pro\lceda-pro.exe`
- `%LOCALAPPDATA%\Programs\lceda-pro\lceda-pro.exe`

## W2 要验证的事

1. `SCH_ManufactureData.getNetlistFile` 的真实签名（几个参数？返回 File 还是 Blob？）
2. 网表是什么格式（Protel / JSON / 自定义文本）
3. `getBomFile` 返回的列名
4. `sch_Drc.check` 的参数含义

验证方式：先跑 `scripts/probe.js`，再用 `lceda-pro doc api --search netlist` 对签名。
