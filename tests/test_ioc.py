"""CubeMX .ioc 解析测试（用真实工程做样本）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from boarddoctor.ioc import canonical_pin, load_ioc, parse_ioc  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "case_c" / "oled_ds18b20.ioc"


class TestCanonicalPin(unittest.TestCase):
    def test_strips_suffix(self):
        self.assertEqual(canonical_pin("PC13-TAMPER-RTC"), "PC13")
        self.assertEqual(canonical_pin("PD0-OSC_IN"), "PD0")
        self.assertEqual(canonical_pin("PA0-WKUP"), "PA0")

    def test_plain(self):
        self.assertEqual(canonical_pin("PB10"), "PB10")

    def test_virtual_returns_empty(self):
        self.assertEqual(canonical_pin("VP_SYS_VS_Systick"), "")


class TestRealProject(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = load_ioc(FIXTURE)

    def test_mcu_and_package(self):
        self.assertIn("STM32F103", self.project.mcu)
        self.assertEqual(self.project.package, "LQFP64")

    def test_pin_count(self):
        self.assertEqual(len(self.project.pins), 10)

    def test_i2c_pins(self):
        scl = self.project.pin("PB10")
        sda = self.project.pin("PB11")
        self.assertEqual(scl.signal, "I2C2_SCL")
        self.assertEqual(scl.peripheral, "I2C2")
        self.assertEqual(sda.signal, "I2C2_SDA")

    def test_swd_pins(self):
        self.assertEqual(self.project.pin("PA13").signal, "SYS_JTMS-SWDIO")
        self.assertEqual(self.project.pin("PA14").signal, "SYS_JTCK-SWCLK")

    def test_hse_pins(self):
        self.assertEqual(self.project.pin("PD0").signal, "RCC_OSC_IN")

    def test_gpio_outputs(self):
        names = {p.name for p in self.project.gpio_pins()}
        self.assertEqual(names, {"PC13", "PA0", "PA8", "PD2"})

    def test_pin_state(self):
        self.assertEqual(self.project.pin("PA8").pin_state, "GPIO_PIN_SET")
        self.assertEqual(self.project.pin("PC13").pin_state, "")

    def test_peripherals(self):
        self.assertIn("I2C2", self.project.peripherals)

    def test_priority_group(self):
        self.assertEqual(self.project.priority_group, "NVIC_PRIORITYGROUP_4")


class TestEscapes(unittest.TestCase):
    def test_unescape_colon(self):
        text = "NVIC.SysTick_IRQn=true\\:15\\:0\\:false\n"
        project = parse_ioc(text)
        self.assertEqual(project.nvic["SysTick_IRQn"], "true:15:0:false")


if __name__ == "__main__":
    unittest.main()
