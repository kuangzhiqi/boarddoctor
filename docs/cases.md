# 复现步骤：六个案例

所有命令都在仓库根目录执行。用到的数据全部在仓库里，**不需要装嘉立创EDA**。

> 需要先有 Python 3.10+。项目零第三方依赖，不用 `pip install`。

---

## 案例 A：正确的板 + 正确的固件 → 0 误报

```bash
python -m boarddoctor check tests/fixtures/case_a/board.json \
  --firmware tests/fixtures/case_a/fw-ok.json
```

预期：

```
板子  : stm32f103-mini（19 器件 / 13 网络）
固件  : STM32F103RCT6（7 个引脚配置，来源 json）

未发现问题 ✅
```

**这条是验收表第 4 项：误报必须为 0。** 误报比漏报伤害大得多，所以每条规则都先过这一关。

---

## 案例 B：把 USB 串口两脚当 LED 用 → 2 条致命

```bash
python -m boarddoctor check tests/fixtures/case_a/board.json \
  --firmware tests/fixtures/case_a/fw-bad.json
```

预期：

```
[1] FATAL  R4  PA10 被配成普通 GPIO，但板上接的是 USB_TXD
[2] FATAL  R4  PA9 被配成普通 GPIO，但板上接的是 USB_RXD

共 2 条：fatal 2
```

---

## 案例 C：294 器件真实板 + 注入 4 处故障 → 4/4

板子数据来自官方示例工程 `prompt-badge-4layer`（经 `lceda-pro` 导出），已存成 `docs/board.json`。

```bash
python -m boarddoctor check docs/board.json \
  --firmware tests/fixtures/case_c/prompt-badge-fw-faulty.json
```

预期：

```
[1] FATAL  R4  PA11 被配成普通 GPIO，但板上接的是 USB_DM
[2] FATAL  R4  PA13 被配成普通 GPIO，但板上接的是 SWDIO
[3] FATAL  R4  PB13 被配成普通 GPIO，但板上接的是 IMU_SCK
[4] FATAL  R4  PB6  被配成普通 GPIO，但板上接的是 SCL1

共 4 条：fatal 4
```

同一块板换正确固件（`tests/fixtures/case_c/prompt-badge-fw.json`）应输出 `未发现问题`。

---

## 案例 D：接收调用被注释掉 → R2

```bash
python -m boarddoctor check tests/fixtures/case_a/board.json \
  --firmware tests/fixtures/case_a/fw-ok.json \
  --source tests/fixtures/case_d_src
```

预期：

```
[1] HIGH  R2  USART1 的接收调用被注释掉了
      · Core\Src\main.c:11 void MX_USART1_UART_Init(void)
      · Core\Src\main.c:22 // HAL_UART_Receive_IT(&huart1, &rx_byte, 1);   // 被注释掉了
```

---

## 案例 E：回调里没有重新装载 → R3

```bash
python -m boarddoctor check tests/fixtures/case_a/board.json \
  --firmware tests/fixtures/case_a/fw-ok.json \
  --source tests/fixtures/case_e_src
```

预期：

```
[1] HIGH  R3  接收回调里没有重新启动接收，只能收到一次数据
      · Core\Src\main.c:16 HAL_UART_RxCpltCallback
```

---

## 案例 F：中断里调用 HAL_Delay → R6

```bash
python -m boarddoctor check tests/fixtures/case_a/board.json \
  --firmware tests/fixtures/case_a/fw-ok.json \
  --source tests/fixtures/case_f_src
```

预期：

```
[1] HIGH  R6  HAL_UART_RxCpltCallback 里调用了 HAL_Delay
```

---

## 案例 G：把上拉/电容删掉 → R1 + R5

`tests/fixtures/case_g/board.json` 是把 case_a 的 R2（BOOT0 下拉）、R3（NRST 上拉）、
R4（I2C 上拉）、C1（NRST 电容）删掉后的版本，**网络名一个没改**。

```bash
python -m boarddoctor check tests/fixtures/case_g/board.json \
  --firmware tests/fixtures/case_a/fw-ok.json
```

预期：

```
[1] HIGH  R5  I2C 网络 I2C_SCL 没有上拉电阻
[2] HIGH  R1  复位网络 NRST 没有上拉电阻
[3] LOW   R1  复位网络 NRST 没有对地电容
[4] HIGH  R1  启动脚 BOOT0 既没有上拉也没有下拉

共 4 条：high 3，low 1
```

**这个案例最能说明问题**：名字都没动，只是把器件删了，规则就报了。
说明判定走的是拓扑，不是字符串匹配。

---

## 一次跑完全部

```bash
python -m unittest discover -s tests -v
```

75 个测试，覆盖：电气模型契约、网表解析、`.ioc` 解析、源码解析（含剥注释）、
六条规则、报告生成、MCP 协议。
