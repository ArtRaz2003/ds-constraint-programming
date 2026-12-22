"""Модульные тесты CP-адаптеров (cp_sat, cp_bitmask) и импорта JSON/CSV для DS-Benchmark.

Проверяют:
1. Корректность мер доверия Bel и правдоподобия Pl на учебном примере example_2.1.
2. Совпадение правил Демпстера, Ягера и дисконтирования с ручным расчётом на reference_template.
3. Импорт эталонного примера из JSON и CSV (examples/cp_demo/) и точную сверку
   с эталонным выходом reference_expected_output.json (допуск 1e-9).
4. Идентичность результатов OrToolsCPEngine (cp_sat) и BitmaskCPEngine (cp_bitmask).
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from demo_cp import compare_with_reference, load_input_file, run_cp_pipeline
from src.adapters.cp_bitmask_adapter import CpBitmaskAdapter
from src.adapters.cp_sat_adapter import CpSatAdapter
from src.core.cp_dempster_core import BitmaskCPEngine, OrToolsCPEngine

# Путь к заготовленным эталонным файлам для проверки.
DEMO_DIR = Path(__file__).resolve().parent.parent / "examples" / "cp_demo"

# Встроенный контрольный пример 2.1 из DS-Benchmark (4 кандидата, 10 экспертов).
EXAMPLE_2_1 = {
    "metadata": {
        "description": "Пример 2.1 из книги: 4 кандидата, 10 экспертов",
        "page": "40",
        "type": "belief_plausibility_calculation",
    },
    "frame_of_discernment": ["1", "2", "3", "4"],
    "bba_sources": [
        {
            "id": "experts",
            "bba": {"{}": 0.0, "{1}": 0.5, "{1,2}": 0.2, "{3}": 0.3},
        }
    ],
    "expected_results": {
        "Belief": {"{1}": 0.5, "{2}": 0.0, "{3}": 0.3, "{4}": 0.0},
        "Plausibility": {"{1}": 0.7, "{2}": 0.2, "{3}": 0.3, "{4}": 0.0},
    },
}

# Эталонный шаблон DASS из репозитория DS-Benchmark (2 источника, 3 гипотезы).
REFERENCE_TEMPLATE = {
    "metadata": {"format": "DASS", "version": "1.0"},
    "frame_of_discernment": ["A", "B", "C"],
    "bba_sources": [
        {"id": "source_1", "bba": {"{}": 0.0, "{A}": 0.4, "{B}": 0.3, "{A,B}": 0.3}},
        {"id": "source_2", "bba": {"{}": 0.1, "{A}": 0.2, "{B}": 0.4, "{A,B}": 0.3}},
    ],
}


class TestDSBenchmarkCPAdapters(unittest.TestCase):
    """Набор проверок для обоих CP-адаптеров и конвейера импорта."""

    def setUp(self) -> None:
        self.adapters = [CpSatAdapter(), CpBitmaskAdapter()]

    def test_example_2_1_belief_plausibility(self) -> None:
        """Проверка расчёта Bel и Pl на примере 2.1 из учебного пособия."""
        for adapter in self.adapters:
            data = adapter.load_from_dass(EXAMPLE_2_1)
            self.assertEqual(adapter.get_frame_of_discernment(data), ["1", "2", "3", "4"])
            self.assertEqual(adapter.get_sources_count(data), 1)
            for event_str, expected_bel in EXAMPLE_2_1["expected_results"]["Belief"].items():
                self.assertAlmostEqual(
                    adapter.calculate_belief(data, event_str), expected_bel, places=9
                )
            for event_str, expected_pl in EXAMPLE_2_1["expected_results"]["Plausibility"].items():
                self.assertAlmostEqual(
                    adapter.calculate_plausibility(data, event_str), expected_pl, places=9
                )

    def test_reference_template_dempster_and_yager(self) -> None:
        """Сверка правил Демпстера и Ягера с аналитическим расчётом на reference_template."""
        # Аналитический расчёт непустых пересечений:
        #   {A}: 0.4*0.2 + 0.4*0.3 + 0.3*0.2 = 0.26
        #   {B}: 0.3*0.4 + 0.3*0.3 + 0.3*0.4 = 0.33
        #   {A,B}: 0.3*0.3 = 0.09
        # Сумма непустых пересечений = 0.68 -> конфликт K = 1 - 0.68 = 0.32.
        dempster_expected = {
            "{A}": round(0.26 / 0.68, 10),
            "{B}": round(0.33 / 0.68, 10),
            "{A,B}": round(0.09 / 0.68, 10),
        }
        yager_expected = {
            "{A}": 0.26,
            "{B}": 0.33,
            "{A,B}": 0.09,
            "{A,B,C}": 0.32,
        }
        for adapter in self.adapters:
            data = adapter.load_from_dass(REFERENCE_TEMPLATE)
            self.assertEqual(adapter.get_sources_count(data), 2)
            d_res = adapter.combine_sources_dempster(data)
            y_res = adapter.combine_sources_yager(data)
            self.assertEqual(set(d_res.keys()), set(dempster_expected.keys()))
            for k, v in dempster_expected.items():
                self.assertAlmostEqual(d_res[k], v, places=9)
            self.assertEqual(set(y_res.keys()), set(yager_expected.keys()))
            for k, v in yager_expected.items():
                self.assertAlmostEqual(y_res[k], v, places=9)

    def test_discounting_matches_contract(self) -> None:
        """Проверка дисконтирования Шейфера с alpha = 0.2."""
        for adapter in self.adapters:
            data = adapter.load_from_dass(REFERENCE_TEMPLATE)
            discounted = adapter.apply_discounting(data, alpha=0.2)
            self.assertEqual(len(discounted), 2)
            # 0.4 * (1 - 0.2) = 0.32; остаток 0.2 переходит на полный фрейм {A,B,C}.
            self.assertAlmostEqual(discounted[0]["{A}"], 0.32, places=9)
            self.assertAlmostEqual(discounted[0]["{A,B,C}"], 0.2, places=9)

    def test_demo_json_and_csv_match_reference_output(self) -> None:
        """Проверка импорта из JSON и CSV и точной сверки с эталонным выходным файлом."""
        expected_path = DEMO_DIR / "reference_expected_output.json"
        with expected_path.open("r", encoding="utf-8") as fh:
            expected = json.load(fh)

        for input_name in ("reference_input.json", "reference_input.csv"):
            dass_data = load_input_file(DEMO_DIR / input_name)
            for engine in (OrToolsCPEngine(), BitmaskCPEngine()):
                actual, _ = run_cp_pipeline(dass_data, engine, alpha=0.2)
                ok, max_diff, diffs = compare_with_reference(actual, expected, tol=1e-9)
                self.assertTrue(ok, f"Расхождения для {input_name}: {diffs} (max_diff={max_diff})")


if __name__ == "__main__":
    unittest.main()
