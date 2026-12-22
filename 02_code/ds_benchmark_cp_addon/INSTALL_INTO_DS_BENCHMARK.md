# Интеграция CP-адаптеров в `DS-Benchmark` и запуск для Code Review

Этот пакет добавляет в официальный репозиторий `DM-groups/DS-Benchmark` два адаптера на базе Constraint Programming (`cp_sat` и `cp_bitmask`), а также иллюстративный скрипт быстрой проверки с импортом JSON/CSV и автоматическим сравнением с эталонным выходом.

## Состав пакета

- `src/core/cp_dempster_core.py` — ядро Constraint Programming (`OrToolsCPEngine` на Google OR-Tools CP-SAT и `BitmaskCPEngine` на битовом распространении ограничений) с подробными комментариями.
- `src/adapters/cp_sat_adapter.py` — адаптер `cp_sat` (контракт `BaseDempsterShaferAdapter`).
- `src/adapters/cp_bitmask_adapter.py` — адаптер `cp_bitmask` (контракт `BaseDempsterShaferAdapter`).
- `src/adapters/factory.py` — обновлённый реестр адаптеров (зарегистрированы `cp_sat` и `cp_bitmask`).
- `demo_cp.py` — иллюстративный CLI-скрипт: импорт JSON (DASS) и CSV произвольного размера, расчёт 4 шагов, сравнение с эталонным выходом.
- `examples/cp_demo/reference_input.json` — заготовленный эталонный входной файл (формат DASS JSON).
- `examples/cp_demo/reference_input.csv` — тот же эталонный вход в формате CSV (`source_id,focal_element,mass`).
- `examples/cp_demo/reference_expected_output.json` — эталонный выходной файл для автоматической сверки.
- `tests/test_cp_adapters_dass.py` — модульные тесты адаптеров, импорта JSON/CSV и сверки с эталоном.

## Быстрое разворачивание (Code Review)

1. Скопируйте содержимое этого архива в корень клонированного репозитория `DS-Benchmark` (с заменой `src/adapters/factory.py`).
2. Установите зависимости (если ещё не установлены):
   ```bash
   pip install -r requirements.txt
   pip install ortools
   ```
3. **Иллюстративный пример + автосверка с эталоном (JSON, < 1 сек):**
   ```bash
   python demo_cp.py
   ```
4. **Проверка импорта того же примера из CSV + автосверка с эталоном:**
   ```bash
   python demo_cp.py --input examples/cp_demo/reference_input.csv
   ```
5. **Запуск на произвольном входном файле переменного размера (JSON или CSV):**
   ```bash
   python demo_cp.py --input path/to/your_data.csv --no-reference
   ```
6. **Запуск модульных тестов:**
   ```bash
   python -m unittest tests/test_cp_adapters_dass.py -v
   ```
7. **Запуск в основном бенчмарке `DS-Benchmark`:**
   ```bash
   python scripts/run_benchmark.py --adapters our cp_sat cp_bitmask
   ```
