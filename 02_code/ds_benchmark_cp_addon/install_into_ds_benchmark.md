# Интеграция CP-адаптеров в `DS-Benchmark` и запуск для Code Review

Этот пакет добавляет в официальный репозиторий `DM-groups/DS-Benchmark` четыре адаптера на базе Constraint Programming (`cp_sat`, `cp_bitmask`, `dsha_cp_sat` и `dsha_cp_hybrid`), целевые стресс-тесты и иллюстративный скрипт быстрой проверки всех четырёх алгоритмов с импортом JSON/CSV и автоматическим сравнением с эталонным выходом.

## Состав пакета

- `src/core/cp_dempster_core.py` — ядро Constraint Programming (`OrToolsCPEngine` на Google OR-Tools CP-SAT и `BitmaskCPEngine` на битовом распространении ограничений) с подробными комментариями.
- `src/core/dempster_core.py` — обновлённый класс `DempsterShafer` (`DSha`) с прямой интеграцией CP (`dempster_combine_cp_sat`, `yager_combine_cp_sat`, `_cp_prune_and_order`, `dempster_combine_cp_hybrid`, `yager_combine_cp_hybrid`).
- `src/adapters/cp_sat_adapter.py` — внешний адаптер `cp_sat` (контракт `BaseDempsterShaferAdapter`).
- `src/adapters/cp_bitmask_adapter.py` — внешний адаптер `cp_bitmask` (контракт `BaseDempsterShaferAdapter`).
- `src/adapters/dsha_cp_adapter.py` — адаптеры прямой интеграции `dsha_cp_sat` и `dsha_cp_hybrid` (контракт `BaseDempsterShaferAdapter`).
- `src/adapters/factory.py` — обновлённый реестр адаптеров (зарегистрированы `cp_sat`, `cp_bitmask`, `dsha_cp_sat` и `dsha_cp_hybrid`).
- `demo_cp.py` — иллюстративный CLI-скрипт для всех 4 алгоритмов: импорт JSON (DASS) и CSV произвольного размера, расчёт 4 шагов, кросс-сверка алгоритмов между собой и автоматическое сравнение с эталонным выходом.
- `examples/cp_demo/reference_input.json` — заготовленный эталонный входной файл (формат DASS JSON).
- `examples/cp_demo/reference_input.csv` — тот же эталонный вход в формате CSV (`source_id,focal_element,mass`).
- `examples/cp_demo/reference_expected_output.json` — эталонный выходной файл для автоматической сверки.
- `scripts/benchmark_bitmask_advantages.py` — целевые стресс-тесты (отложенный конфликт, отложенное сужение, плотный контрольный тест, точное $n$-арное правило Ягера).
- `scripts/run_scaling_5_approaches.py` — единый прогон экспериментов по масштабированию и плотности для всех пяти подходов (`DSha`, `dsha_cp_hybrid`, `cp_bitmask`, `cp_sat`, `dsha_cp_sat`).
- `tests/test_cp_adapters_dass.py` — модульные тесты адаптеров, импорта JSON/CSV и сверки с эталоном.

## Быстрое разворачивание (Code Review)

1. Клонируйте официальный репозиторий `DS-Benchmark` и скопируйте содержимое `02_code/ds_benchmark_cp_addon/` в его корень (с заменой `src/core/dempster_core.py` и `src/adapters/factory.py`):
   ```bash
   git clone https://github.com/DM-groups/DS-Benchmark.git
   cd DS-Benchmark
   ```
2. Установите зависимости (если ещё не установлены):
   ```bash
   pip install -r requirements.txt
   pip install ortools pytest
   ```
3. **Иллюстративный пример для всех 4 алгоритмов + автосверка с эталоном (JSON, < 1 сек):**
   ```bash
   python demo_cp.py
   ```
4. **Проверка импорта того же примера из CSV + автосверка с эталоном:**
   ```bash
   python demo_cp.py --input examples/cp_demo/reference_input.csv
   ```
5. **Запуск на произвольном входном файле переменного размера (JSON или CSV) с опциональным сохранением в JSON:**
   ```bash
   python demo_cp.py --input path/to/your_data.csv --no-reference --export demo_output.json
   ```
6. **Запуск модульных тестов и целевых стресс-тестов:**
   ```bash
   python -m pytest tests/test_cp_adapters_dass.py
   python scripts/benchmark_bitmask_advantages.py
   ```
7. **Воспроизведение единых замеров всех пяти подходов (масштабирование, плотность и 32 теста `DS-Benchmark`):**
   ```bash
   python scripts/run_scaling_5_approaches.py
   python scripts/generate_test_data.py
   python scripts/run_profiling_pipeline.py --libraries our,cp_bitmask,cp_sat,dsha_cp_hybrid,dsha_cp_sat
   python scripts/processing/compare_profiling_results.py --reference our --libraries cp_bitmask,cp_sat,dsha_cp_hybrid,dsha_cp_sat
   python scripts/processing/analyze_profiling_postprocessing.py --libraries our,cp_bitmask,cp_sat,dsha_cp_hybrid,dsha_cp_sat
   ```
