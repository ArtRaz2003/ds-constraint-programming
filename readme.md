# Практическая работа № 1.6 — Внедрение Constraint Programming в фреймворки теории Демпстера — Шейфера

**Выполнил:** Разбежкин Артём Вадимович, группа 5140903/50401 (СПбПУ, ИКНК, ВШПИ)  
**Руководитель:** старший преподаватель В. А. Пархоменко

## Структура архива

1. `01_report/` — отчёт и исходный код LaTeX.
2. `02_code/` — программный код с пререквизитами (`requirements.txt`):
   - `ds_benchmark_cp_addon/` — адаптеры `cp_sat` (OR-Tools CP-SAT) и `cp_bitmask` (битовые маски), CLI `demo_cp.py` (JSON/CSV + сверка с эталоном), юнит-тесты;
   - `ds_cp_scaling_suite/` — автономный пакет для воспроизведения экспериментов масштабирования (`exp_01`–`exp_04`).
3. `03_experiments/` — входные и выходные файлы, сгруппированные по номерам экспериментов (`exp_00`–`exp_05`).

## Быстрое развёртывание на ПК СПбПУ (Python 3.10+)

```bash
pip install -r 02_code/requirements.txt

# 1. Интеграция в DS-Benchmark и проверка иллюстративного примера (JSON + CSV)
git clone https://github.com/DM-groups/DS-Benchmark.git
cd DS-Benchmark
pip install -r requirements.txt
# скопировать содержимое 02_code/ds_benchmark_cp_addon/ в корень DS-Benchmark
python demo_cp.py
python demo_cp.py --input examples/cp_demo/reference_input.csv
python -m unittest tests/test_cp_adapters_dass.py -v
python scripts/run_benchmark.py --adapters our cp_sat cp_bitmask

# 2. Воспроизведение экспериментов масштабирования (exp_01–exp_04)
cd ../02_code/ds_cp_scaling_suite
python -m unittest tests/test_ds_cp.py -v
python benchmark.py
```
