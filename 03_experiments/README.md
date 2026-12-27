# Наборы входных и выходных файлов по номерам экспериментов

- `exp_00_illustrative_reference/` — иллюстративный контрольный пример (Θ = {A, B, C}, α = 0.2, 3 датчика): входы в JSON и CSV, эталонный выход и результаты живого запуска `demo_cp.py`.
- `exp_01_scaling_n/` — эксперимент 1 (масштабирование по числу источников n = 6, 8, 10, 12, 13, 14, |Θ| = 20, q = 3): сгенерированные входные JSON (`exp1_n06.json`..`exp1_n14.json`), таблица метрик `exp1_metrics.csv` и вычисленные массы `exp1_combined_masses.json`.
- `exp_02_density/` — эксперимент 2 (плотность пересечений при n = 8, |Θ| = 20, q = 3: Very Sparse, Sparse, Medium, Dense): 4 входных JSON, метрики `exp2_metrics.csv` и выходные массы `exp2_combined_masses.json`.
- `exp_03_direct_belief/` — эксперимент 3 (прямой расчёт Bel(A) для |A| ∈ {2, 5, 10, 15, 20} при n = 10): входной JSON с целевыми множествами и метрики `exp3_metrics.csv`.
- `exp_04_4step_pipeline/` — эксперимент 4 (полный 4-шаговый конвейер при n = 8): входной JSON, метрики `exp4_metrics.csv` и выход конвейера `exp4_pipeline_output.json`.
- `exp_05_ds_benchmark_32_tests/` — эксперимент 5 (официальный `DS-Benchmark`, 32 теста): образцы входных DASS-файлов, инструкция генерации, сводная таблица `ds_benchmark_32_summary.csv` и графики отчёта.
- `exp_06_unified_5_approaches/` — эксперимент 6 (единая финальная серия для всех 5 подходов — DSha, dsha_cp_hybrid, cp_bitmask, cp_sat, dsha_cp_sat): таблица масштабирования и плотности scaling_5_approaches.csv, отчёты постобработки 32 тестов DS-Benchmark в `processed_results/` (comparison_report, postprocessing_analysis) и итоговые графики отчёта (fig_4_1_5approaches.png.png, fig_4_2_5approaches.png.png).
