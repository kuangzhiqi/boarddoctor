# Windows 环境搭建（照着做，30 分钟）

现在这台机器上三个都没装：Python、Git、嘉立创EDA。按下面顺序装，每步都有验收命令。

---

## 1. Python 3.12

下载：<https://www.python.org/downloads/windows/> → 选 **Windows installer (64-bit)** 3.12.x

安装时**必须勾选**：

- ☑ Add python.exe to PATH
- ☑ Install launcher for all users（可选）

验收（新开一个 cmd 窗口）：

```cmd
python --version
```

要看到 `Python 3.12.x`。如果跳转到微软商店，说明 PATH 没生效：

- 设置 → 应用 → 高级应用设置 → 应用执行别名 → 把 `python.exe` 和 `python3.exe` 关掉
- 或者重新跑安装包，选 Modify → 勾 Add to PATH

---

## 2. Git

两个选择，任选一个：

**A. 命令行 Git**（推荐，评审看的是 commit 记录）

下载：<https://git-scm.com/download/win> → 一路默认下一步

验收：

```cmd
git --version
```

**B. GitHub Desktop**

你桌面上已经有安装包了（`GitHubDesktopSetup-x64.exe`），双击装。装完可以在图形界面里 init 仓库、提交、推送，适合不想背命令。

> 两者不冲突，但**建议装 A**：以后 `git log` 截图放进 README 更直观，而且 CI 那边也用得上。

---

## 3. 嘉立创EDA 专业版

下载：<https://lceda.cn/page/download> → **专业版 桌面客户端**（4.1.70 及以上）

注意：

- **必须是桌面客户端**，网页版没有 CLI
- 装完先手动打开一次，让它初始化
- 建议装完在设置里切到**半离线模式**，工程存本地

验收（cmd）：

```cmd
lceda-pro --version
lceda-pro doctor
```

`doctor` 返回的 JSON 里 `connected` 为 `true` 才算通。如果是 `false`，先打开客户端窗口再跑一次。

> 找不到 `lceda-pro` 命令：把安装目录（一般是 `C:\Program Files\lceda-pro\`）加进系统 PATH，或者直接用完整路径。

---

## 4. 跑起来

```cmd
cd /d D:\kzq33\Documents\deepseek\boarddoctor
python -m unittest discover -s tests -v
python -m boarddoctor doctor
python -m boarddoctor model validate tests\fixtures\case_a\board.json
```

三条命令都成功，W1 的环境部分就完成了。

---

## 5. 建仓库并提交第一版

```cmd
cd /d D:\kzq33\Documents\deepseek\boarddoctor
git init
git add .
git commit -m "chore: 项目骨架、数据契约与踩坑规则库初稿"
```

第一次提交后，再去 GitHub 建一个**公开**仓库 `boarddoctor`，然后：

```cmd
git remote add origin https://github.com/<你的用户名>/boarddoctor.git
git branch -M main
git push -u origin main
```

> 评审要求"从项目启动起保留真实、连续的 commit"，所以**今天就提交**，不要攒到最后。

---

## 6. 装完告诉我

装完把这三条的输出发我：

```cmd
python --version
git --version
lceda-pro doctor
```

我确认没问题后，直接进 W2：打开一个真实工程，跑 `scripts/probe.js`，把网表导出来。
