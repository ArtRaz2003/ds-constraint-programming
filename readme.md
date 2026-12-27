# Внедрение Constraint Programming в фреймворки теории Демпстера — Шейфера

## Статус

Исследовательский прототип / программное сопровождение научной публикации.

## О проекте

Проект посвящён ускорению точного комбинирования свидетельств в теории Демпстера — Шейфера (правило Демпстера, точное $n$-арное правило Ягера, дисконтирование Шейфера, расчёт мер доверия $\mathrm{Bel}$ и правдоподобия $\mathrm{Pl}$) за счёт переформулировки поиска непустых пересечений фокальных элементов в виде задачи удовлетворения ограничений (Constraint Satisfaction Problem, CSP).

В рамках работы реализованы:
- два независимых движка — универсальный решатель на базе **Google OR-Tools CP-SAT** (`cp_sat`) и специализированный движок **распространения ограничений на битовых масках** (`cp_bitmask`);
- прямая интеграция CP-механизмов в ядро библиотеки **DSha** (`dsha_cp_sat` и адаптивная гибридная схема `dsha_cp_hybrid`);
- интеграция в официальный фреймворк [DS-Benchmark](https://github.com/DM-groups/DS-Benchmark), единое сравнение всех 5 подходов (`DSha`, `dsha_cp_hybrid`, `cp_bitmask`, `cp_sat`, `dsha_cp_sat`) на 4-шаговом конвейере, тестах масштабирования и плотности, а также целевые стресс-тесты.

## Что внутри

- **Четыре CP-адаптера для `DS-Benchmark`**:
  - `cp_sat` (`OrToolsCPEngine`) — декларативная CP-SAT модель на Google OR-Tools с перечислением только неконфликтных комбинаций;
  - `cp_bitmask` (`BitmaskCPEngine`) — целочисленное битовое представление гипотез, глобальная граница пересечения, проекция и сужение доменов, эвристика выбора переменной fail-first, суффиксные границы и побитовое отсечение ветвей за $O(1)$;
  - `dsha_cp_sat` — непосредственный вызов решателя OR-Tools CP-SAT внутри ядра `DempsterShafer` (`frozenset`);
  - `dsha_cp_hybrid` — адаптивная гибридная схема в ядре `DempsterShafer`: для ассоциативного правила Демпстера применяет глобальную CP-фильтрацию доменов ($G = \bigcap_i S_i$) и раннее обнаружение полного конфликта ($K = 1$) напрямую поверх `frozenset`, а для точного $n$-арного правила Ягера при $n \ge 6$ автоматически переключается на `BitmaskCPEngine`.
- **Единый бенчмарк масштабирования и плотности (`scripts/run_scaling_5_approaches.py`)**: сравнение всех 5 подходов (`DSha`, `dsha_cp_hybrid`, `cp_bitmask`, `cp_sat`, `dsha_cp_sat`) при $n = 6\dots14$ ($|\Theta| = 20, q = 3$) и в четырёх режимах плотности пересечений ($n = 8$, медиана 5 прогонов без накладных расходов профилировщика памяти).
- **Целевые стресс-тесты (`scripts/benchmark_bitmask_advantages.py`)**: сравнение `DSha`, `dsha_cp_hybrid`, `cp_bitmask` и `cp_sat` на задачах с отложенным конфликтом, отложенным сужением, на плотном контрольном тесте и на точном многоисточниковом правиле Ягера ($n = 8\text{–}12$, до $16{,}7$ млн комбинаций).
- **Демонстрационная CLI-утилита `demo_cp.py`**: загрузка входных данных в форматах DASS JSON и CSV, расчёт 4-шагового конвейера и автоматическая сверка с аналитическим эталоном (погрешность $< 10^{-16}$).
- **Модульные тесты**: проверка дисконтирования, правил Демпстера и Ягера, граничных случаев (включая полный конфликт $K = 1$) и численной эквивалентности движков.
- **Автономный пакет масштабирования (`ds_cp_scaling_suite`)**: автономный прототип движков и воспроизведение базовых экспериментов с сохранением CSV-таблиц и графиков.
- **Материалы исследования**: отчёт (LaTeX и PDF), презентация и результаты экспериментов (`exp_00`–`exp_06`, включая итоговые данные и графики для 5 подходов).

## Структура проекта

```text
.
├── 02_code/                          # Программный код и зависимости
│   ├── requirements.txt              # Базовые зависимости (Python 3.10+)
│   ├── ds_benchmark_cp_addon/        # Модуль интеграции в DS-Benchmark
│   │   ├── src/
│   │   │   ├── core/
│   │   │   │   ├── cp_dempster_core.py           # Ядро OrToolsCPEngine и BitmaskCPEngine
│   │   │   │   └── dempster_core.py              # Класс DempsterShafer с прямой интеграцией CP
│   │   │   └── adapters/
│   │   │       ├── cp_sat_adapter.py             # Адаптер cp_sat
│   │   │       ├── cp_bitmask_adapter.py         # Адаптер cp_bitmask
│   │   │       ├── dsha_cp_adapter.py            # Адаптеры dsha_cp_sat и dsha_cp_hybrid
│   │   │       └── factory.py                    # Реестр адаптеров DS-Benchmark
│   │   ├── scripts/
│   │   │   ├── benchmark_bitmask_advantages.py   # Целевые стресс-тесты (Демпстер + точный Ягер)
│   │   │   └── run_scaling_5_approaches.py       # Единый бенчмарк масштабирования и плотности (5 подходов)
│   │   ├── examples/cp_demo/                     # Иллюстративный пример (JSON, CSV, эталон)
│   │   ├── tests/test_cp_adapters_dass.py        # Юнит-тесты адаптеров
│   │   └── demo_cp.py                            # CLI-демо с автосверкой
│   └── ds_cp_scaling_suite/          # Автономный пакет движков и базовых экспериментов
│       ├── ds_cp/                                # Движки, baseline, генератор, типы
│       ├── tests/test_ds_cp.py                   # Юнит-тесты пакета
│       ├── results/                              # CSV-метрики и итоговый график
│       └── benchmark.py                          # Скрипт запуска автономных экспериментов
├── 03_experiments/                   # Входные и выходные данные экспериментов (exp_00–exp_06)
│   └── exp_06_unified_5_approaches/  # Итоговые замеры и графики для всех 5 подходов
│       ├── processed_results/                    # Агрегированные метрики 4-шагового профилирования (32 теста)
│       ├── scaling_5_approaches.csv              # Результаты масштабирования (n=6..14) и плотности (n=8)
│       ├── fig_4_1_5approaches.png               # График времени выполнения 4-шагового конвейера (рис. 4.1)
│       └── fig_4_2_5approaches.png               # График масштабирования и плотности (рис. 4.2)
├── LICENSE.md                        # Лицензия MIT
└── readme.md                         # Описание проекта
```

## Быстрое развёртывание (Python 3.10+)

```bash
# Клонирование репозитория работы
git clone https://github.com/ArtRaz2003/ds-constraint-programming.git
cd ds-constraint-programming

# 1. Интеграция аддона в чистый DS-Benchmark
git clone https://github.com/DM-groups/DS-Benchmark.git
cd DS-Benchmark
pip install -r requirements.txt
pip install -r ../02_code/requirements.txt pytest

# Скопировать содержимое 02_code/ds_benchmark_cp_addon/ поверх корня DS-Benchmark
xcopy ..\02_code\ds_benchmark_cp_addon\* . /E /I /Y

# Юнит-тесты, иллюстративное демо (JSON + CSV) и целевые стресс-тесты
python -m pytest tests/test_cp_adapters_dass.py
python demo_cp.py
python demo_cp.py --input examples/cp_demo/reference_input.csv
python scripts/benchmark_bitmask_advantages.py

# Единый замер масштабирования (n=6..14) и плотности (n=8) для всех 5 подходов
python scripts/run_scaling_5_approaches.py

# Генерация 32 тестовых наборов DS-Benchmark и профилирование всех 5 подходов
python scripts/generate_test_data.py
python scripts/run_profiling_pipeline.py --libraries our,cp_bitmask,cp_sat,dsha_cp_hybrid,dsha_cp_sat

# Повторная постобработка результатов (при необходимости отдельно от пайплайна)
python scripts/processing/compare_profiling_results.py --reference our --libraries cp_bitmask,cp_sat,dsha_cp_hybrid,dsha_cp_sat
python scripts/processing/analyze_profiling_postprocessing.py --libraries our,cp_bitmask,cp_sat,dsha_cp_hybrid,dsha_cp_sat

# 2. Автономный пакет (ds_cp_scaling_suite)
cd ../02_code/ds_cp_scaling_suite
pip install -r requirements.txt pytest
python -m pytest tests/test_ds_cp.py
python benchmark.py
```

## Авторы и роли

- **Основной разработчик:** Артём Вадимович Разбежкин, студент магистратуры (гр. 5140903/50401).
- **Вторичный разработчик и научный руководитель:** Владимир Андреевич Пархоменко, старший преподаватель.
- **Аффилиация:** Федеральное государственное автономное образовательное учреждение высшего образования «Санкт-Петербургский политехнический университет Петра Великого», Институт компьютерных наук и кибербезопасности, Санкт-Петербург, Россия.

## Отказ от ответственности

Репозиторий содержит исследовательский прототип. Программное обеспечение предоставляется «как есть» ("as is") без каких-либо явных или подразумеваемых гарантий, включая, но не ограничиваясь, гарантиями коммерческой пригодности, пригодности для конкретной цели и отсутствия нарушений прав. Авторы не несут ответственности за любые претензии, ущерб или иные последствия, возникшие при использовании программного обеспечения.

## Лицензия

Проект распространяется под лицензией MIT. Полный текст лицензии находится в файле [LICENSE.md](https://www.google.com/search?q=LICENSE.md).
