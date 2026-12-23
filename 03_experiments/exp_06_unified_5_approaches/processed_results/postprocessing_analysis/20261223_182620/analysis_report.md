# Postprocessing analysis of profiling runs
_Постобработка результатов профилирования_

Reference library: `our`
Path filter mode: `library_only`
Support source: `derived_from_test_results:results_5_approaches\our\20261223_171657`

## CPU
_Процессорное время (CPU)_

### Stage timings from CPU profiler metadata (mean per repeat, ms)
_Тайминги этапов из метаданных CPU-профайлера (среднее на повтор, мс)_

| Library | Step1 | Step2 | Step3 | Step4 |
|---|---:|---:|---:|---:|
| cp_bitmask | 240.78 | 144.70 | 379.98 | 203.85 |
| cp_sat | 242.27 | 558.93 | 1122.56 | 710.28 |
| dsha_cp_hybrid | 292.47 | 119.30 | 280.96 | 180.39 |
| dsha_cp_sat | 276.91 | 564.70 | 1066.33 | 718.33 |
| our | 294.40 | 143.00 | 270.60 | 170.08 |

### Mean step repeat count captured from CPU metadata
_Среднее число повторов этапа из метаданных CPU_

| Library | Step1 | Step2 | Step3 | Step4 |
|---|---:|---:|---:|---:|
| cp_bitmask | 3.00 | 3.00 | 3.00 | 3.00 |
| cp_sat | 3.00 | 3.00 | 3.00 | 3.00 |
| dsha_cp_hybrid | 3.00 | 3.00 | 3.00 | 3.00 |
| dsha_cp_sat | 3.00 | 3.00 | 3.00 | 3.00 |
| our | 3.00 | 3.00 | 3.00 | 3.00 |

### Relative speedup vs reference (reference_time / lib_time)
_Относительное ускорение относительно эталона (time_ref / time_lib)_

| Library | Step1 | Step2 | Step3 | Step4 |
|---|---:|---:|---:|---:|
| cp_bitmask | 1.22x | 0.99x | 0.71x | 0.83x |
| cp_sat | 1.22x | 0.26x | 0.24x | 0.24x |
| dsha_cp_hybrid | 1.01x | 1.20x | 0.96x | 0.94x |
| dsha_cp_sat | 1.06x | 0.25x | 0.25x | 0.24x |
| our | 1.00x | 1.00x | 1.00x | 1.00x |

## Memory
_Память_

### Peak memory by stage (MB)
_Пиковое потребление памяти по этапам (МБ)_

| Library | Step1 | Step2 | Step3 | Step4 |
|---|---:|---:|---:|---:|
| cp_bitmask | 0.12 | 0.18 | 0.23 | 0.19 |
| cp_sat | 0.13 | 0.24 | 0.28 | 0.24 |
| dsha_cp_hybrid | 0.13 | 0.14 | 0.21 | 0.15 |
| dsha_cp_sat | 0.13 | 0.24 | 0.29 | 0.26 |
| our | 0.13 | 0.13 | 0.20 | 0.14 |

### Relative memory vs reference (lib_peak / ref_peak)
_Относительная память относительно эталона (peak_lib / peak_ref)_

| Library | Step1 | Step2 | Step3 | Step4 |
|---|---:|---:|---:|---:|
| cp_bitmask | 0.99x | 1.37x | 1.14x | 1.39x |
| cp_sat | 0.99x | 1.77x | 1.44x | 1.78x |
| dsha_cp_hybrid | 1.01x | 1.03x | 1.05x | 1.10x |
| dsha_cp_sat | 1.01x | 1.82x | 1.47x | 1.85x |
| our | 1.00x | 1.00x | 1.00x | 1.00x |

## Line
_Построчный профиль (line profiler)_

### Bottlenecks from line profiler (filtered, supported stages only)
_Узкие места из line profiler (после фильтрации, только поддерживаемые этапы)_

| Library | Stage | File:Line | Total time (s) | Hits | Code |
|---|---|---|---:|---:|---|
| our | step1 | `src/core/dempster_core.py:46` | 4.6631 | 14583 | `return sum(mass for subset, mass in bpa.items() if subset and not subset.isdisjoint(event_fs))` |
| our | step1 | `src/core/dempster_core.py:41` | 4.4491 | 14130 | `return sum(mass for subset, mass in bpa.items() if subset and subset.issubset(event_fs))` |
| our | step1 | `src/core/dempster_core.py:15` | 0.5163 | 3714 | `self.frame = frame_of_discernment` |
| our | step1 | `src/core/dempster_core.py:14` | 0.1533 | 1278 | `def __init__(self, frame_of_discernment: Set[str]):` |
| our | step2 | `src/core/dempster_core.py:46` | 1.3494 | 4254 | `return sum(mass for subset, mass in bpa.items() if subset and not subset.isdisjoint(event_fs))` |
| our | step2 | `src/core/dempster_core.py:41` | 1.3289 | 4188 | `return sum(mass for subset, mass in bpa.items() if subset and subset.issubset(event_fs))` |
| our | step2 | `src/core/dempster_core.py:15` | 0.1402 | 993 | `self.frame = frame_of_discernment` |
| our | step2 | `src/core/dempster_core.py:61` | 0.0852 | 606 | `for s2, m2 in bpa2.items():` |
| our | step2 | `src/core/dempster_core.py:52` | 0.0849 | 606 | `for s2, m2 in bpa2.items():` |
| our | step3 | `src/core/dempster_core.py:46` | 4.1365 | 11121 | `return sum(mass for subset, mass in bpa.items() if subset and not subset.isdisjoint(event_fs))` |
| our | step3 | `src/core/dempster_core.py:41` | 3.6110 | 9900 | `return sum(mass for subset, mass in bpa.items() if subset and subset.issubset(event_fs))` |
| our | step3 | `src/core/dempster_core.py:61` | 0.4094 | 2265 | `for s2, m2 in bpa2.items():` |
| our | step3 | `src/core/dempster_core.py:52` | 0.4034 | 2265 | `for s2, m2 in bpa2.items():` |
| our | step3 | `src/core/dempster_core.py:53` | 0.2851 | 1584 | `if s1.isdisjoint(s2):` |
| our | step4 | `src/core/dempster_core.py:46` | 2.5387 | 6858 | `return sum(mass for subset, mass in bpa.items() if subset and not subset.isdisjoint(event_fs))` |
| our | step4 | `src/core/dempster_core.py:41` | 2.1308 | 5976 | `return sum(mass for subset, mass in bpa.items() if subset and subset.issubset(event_fs))` |
| our | step4 | `src/core/dempster_core.py:15` | 0.1494 | 918 | `self.frame = frame_of_discernment` |
| our | step4 | `src/core/dempster_core.py:107` | 0.1442 | 945 | `for s2, m2 in bpa2.items():` |
| our | step4 | `src/core/dempster_core.py:108` | 0.0791 | 519 | `intersection = s1 & s2` |

## Coverage
_Покрытие и валидность сравнений_

### Stage support matrix
_Матрица поддержки этапов_

| Library | Step1 | Step2 | Step3 | Step4 |
|---|---|---|---|---|
| cp_bitmask | supported | supported | supported | supported |
| cp_sat | supported | supported | supported | supported |
| dsha_cp_hybrid | supported | supported | supported | supported |
| dsha_cp_sat | supported | supported | supported | supported |
| our | supported | supported | supported | supported |

### Profiler duration coverage (profiling overhead)
_Покрытие длительностей профайлеров (накладные расходы профилирования)_

| Library | Profiler | Stage | Support | Samples | Mean duration (ms) | Std (ms) |
|---|---|---|---|---:|---:|---:|
| cp_bitmask | cpu | step1 | supported | 32 | 722.34 | 425.37 |
| cp_bitmask | cpu | step2 | supported | 32 | 434.11 | 332.24 |
| cp_bitmask | cpu | step3 | supported | 32 | 1139.95 | 456.81 |
| cp_bitmask | cpu | step4 | supported | 32 | 611.54 | 284.59 |
| cp_bitmask | line | step1 | supported | 32 | 3840.23 | 623.22 |
| cp_bitmask | line | step2 | supported | 32 | 4800.58 | 1201.42 |
| cp_bitmask | line | step3 | supported | 32 | 6937.85 | 614.53 |
| cp_bitmask | line | step4 | supported | 32 | 5615.76 | 473.12 |
| cp_bitmask | memory | step1 | supported | 32 | 1997.64 | 457.07 |
| cp_bitmask | memory | step2 | supported | 32 | 2042.74 | 584.03 |
| cp_bitmask | memory | step3 | supported | 32 | 3147.71 | 452.86 |
| cp_bitmask | memory | step4 | supported | 32 | 2481.75 | 285.44 |
| cp_bitmask | scalene | step1 | supported | 0 | 0.00 | 0.00 |
| cp_bitmask | scalene | step2 | supported | 0 | 0.00 | 0.00 |
| cp_bitmask | scalene | step3 | supported | 0 | 0.00 | 0.00 |
| cp_bitmask | scalene | step4 | supported | 0 | 0.00 | 0.00 |
| cp_sat | cpu | step1 | supported | 32 | 726.80 | 428.07 |
| cp_sat | cpu | step2 | supported | 32 | 1676.78 | 884.28 |
| cp_sat | cpu | step3 | supported | 32 | 3367.69 | 1047.17 |
| cp_sat | cpu | step4 | supported | 32 | 2130.83 | 712.22 |
| cp_sat | line | step1 | supported | 32 | 3926.87 | 733.56 |
| cp_sat | line | step2 | supported | 32 | 7962.22 | 1923.93 |
| cp_sat | line | step3 | supported | 32 | 11355.58 | 1886.68 |
| cp_sat | line | step4 | supported | 32 | 9100.02 | 1263.81 |
| cp_sat | memory | step1 | supported | 32 | 2016.59 | 464.41 |
| cp_sat | memory | step2 | supported | 32 | 3853.35 | 1214.16 |
| cp_sat | memory | step3 | supported | 32 | 6014.56 | 1194.32 |
| cp_sat | memory | step4 | supported | 32 | 4593.02 | 893.03 |
| cp_sat | scalene | step1 | supported | 0 | 0.00 | 0.00 |
| cp_sat | scalene | step2 | supported | 0 | 0.00 | 0.00 |
| cp_sat | scalene | step3 | supported | 0 | 0.00 | 0.00 |
| cp_sat | scalene | step4 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_hybrid | cpu | step1 | supported | 32 | 877.40 | 506.28 |
| dsha_cp_hybrid | cpu | step2 | supported | 32 | 357.91 | 254.21 |
| dsha_cp_hybrid | cpu | step3 | supported | 32 | 842.88 | 343.83 |
| dsha_cp_hybrid | cpu | step4 | supported | 32 | 541.16 | 231.36 |
| dsha_cp_hybrid | line | step1 | supported | 32 | 4290.66 | 841.31 |
| dsha_cp_hybrid | line | step2 | supported | 32 | 4442.42 | 1239.11 |
| dsha_cp_hybrid | line | step3 | supported | 32 | 6466.68 | 966.80 |
| dsha_cp_hybrid | line | step4 | supported | 32 | 5436.13 | 798.01 |
| dsha_cp_hybrid | memory | step1 | supported | 32 | 2259.29 | 570.63 |
| dsha_cp_hybrid | memory | step2 | supported | 32 | 1908.66 | 555.76 |
| dsha_cp_hybrid | memory | step3 | supported | 32 | 2856.08 | 508.39 |
| dsha_cp_hybrid | memory | step4 | supported | 32 | 2410.26 | 373.87 |
| dsha_cp_hybrid | scalene | step1 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_hybrid | scalene | step2 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_hybrid | scalene | step3 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_hybrid | scalene | step4 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_sat | cpu | step1 | supported | 32 | 830.74 | 480.19 |
| dsha_cp_sat | cpu | step2 | supported | 32 | 1694.09 | 922.60 |
| dsha_cp_sat | cpu | step3 | supported | 32 | 3198.99 | 926.69 |
| dsha_cp_sat | cpu | step4 | supported | 32 | 2154.99 | 699.55 |
| dsha_cp_sat | line | step1 | supported | 32 | 4100.29 | 698.77 |
| dsha_cp_sat | line | step2 | supported | 32 | 8041.49 | 1978.20 |
| dsha_cp_sat | line | step3 | supported | 32 | 11191.93 | 983.74 |
| dsha_cp_sat | line | step4 | supported | 32 | 9173.85 | 1069.97 |
| dsha_cp_sat | memory | step1 | supported | 32 | 2144.27 | 488.95 |
| dsha_cp_sat | memory | step2 | supported | 32 | 3866.90 | 1238.38 |
| dsha_cp_sat | memory | step3 | supported | 32 | 5794.91 | 922.59 |
| dsha_cp_sat | memory | step4 | supported | 32 | 4557.96 | 751.18 |
| dsha_cp_sat | scalene | step1 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_sat | scalene | step2 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_sat | scalene | step3 | supported | 0 | 0.00 | 0.00 |
| dsha_cp_sat | scalene | step4 | supported | 0 | 0.00 | 0.00 |
| our | cpu | step1 | supported | 32 | 883.19 | 547.73 |
| our | cpu | step2 | supported | 32 | 429.00 | 217.73 |
| our | cpu | step3 | supported | 32 | 811.80 | 375.24 |
| our | cpu | step4 | supported | 32 | 510.23 | 259.26 |
| our | line | step1 | supported | 32 | 4243.88 | 845.61 |
| our | line | step2 | supported | 32 | 4208.10 | 420.76 |
| our | line | step3 | supported | 32 | 5696.02 | 839.18 |
| our | line | step4 | supported | 32 | 4697.34 | 689.69 |
| our | memory | step1 | supported | 32 | 2256.97 | 618.27 |
| our | memory | step2 | supported | 32 | 1891.57 | 276.64 |
| our | memory | step3 | supported | 32 | 2580.34 | 517.74 |
| our | memory | step4 | supported | 32 | 2108.93 | 379.83 |
| our | scalene | step1 | supported | 0 | 0.00 | 0.00 |
| our | scalene | step2 | supported | 0 | 0.00 | 0.00 |
| our | scalene | step3 | supported | 0 | 0.00 | 0.00 |
| our | scalene | step4 | supported | 0 | 0.00 | 0.00 |
