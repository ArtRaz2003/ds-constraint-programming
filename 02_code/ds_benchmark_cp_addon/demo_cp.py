#!/usr/bin/env python3
"""Иллюстративный и проверочный скрипт CP-адаптеров для code review (DS-Benchmark).

Назначение:
  1. Импорт входных данных переменного размера в форматах JSON (DASS) или CSV.
  2. Быстрый прогон 4-шагового пайплайна теории Демпстера — Шейфера на обоих
     CP-движках: OrToolsCPEngine (cp_sat) и BitmaskCPEngine (cp_bitmask).
  3. Вычисление коэффициента конфликта K, мер доверия Bel(A) и правдоподобия Pl(A).
  4. Автоматическое сравнение вычисленного результата с заготовленным эталонным
     выходным файлом (допуск 1e-9).

Примеры запуска:
  # 1. Быстрая проверка на встроенном иллюстративном примере + сверка с эталоном:
  python demo_cp.py

  # 2. Импорт тех же данных из CSV и сверка с тем же эталоном:
  python demo_cp.py --input examples/cp_demo/reference_input.csv

  # 3. Запуск на произвольном файле JSON/CSV без эталонной сверки:
  python demo_cp.py --input path/to/any_file.json --no-reference
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Tuple

# Добавляем корень репозитория в sys.path для запуска из любой директории.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.cp_dempster_core import (  # noqa: E402
    BitmaskCPEngine,
    MassFunction,
    OrToolsCPEngine,
    belief,
    discount_mass,
    plausibility,
)

# Пути к встроенному иллюстративному примеру и эталонному выходу.
DEFAULT_INPUT_PATH = PROJECT_ROOT / "examples" / "cp_demo" / "reference_input.json"
DEFAULT_REFERENCE_PATH = PROJECT_ROOT / "examples" / "cp_demo" / "reference_expected_output.json"


def parse_subset_str(subset_str: str) -> frozenset:
    """Преобразует строковую запись подмножества '{A,B}' или 'A;B' в frozenset."""
    cleaned = subset_str.strip()
    if cleaned in ("", "{}", "empty", "∅"):
        return frozenset()
    inner = cleaned.strip("{}")
    # Поддерживаем разделители ',' и ';' (удобно для CSV).
    sep = ";" if ";" in inner and "," not in inner else ","
    elements = [item.strip() for item in inner.split(sep) if item.strip()]
    return frozenset(elements)


def format_subset(subset: frozenset) -> str:
    """Форматирует frozenset в каноническую DASS-строку вида '{A,B}'."""
    if not subset:
        return "{}"
    return "{" + ",".join(sorted(str(x) for x in subset)) + "}"


def format_bpa(bpa: MassFunction) -> Dict[str, float]:
    """Сериализует функцию масс в отсортированный словарь с округлением до 10 знаков."""
    return {
        format_subset(fs): round(float(val), 10)
        for fs, val in sorted(bpa.items(), key=lambda kv: (len(kv[0]), sorted(str(x) for x in kv[0])))
        if val > 0.0
    }


def load_input_json(path: Path) -> Dict[str, Any]:
    """Загружает входные данные в формате DASS JSON произвольного объёма."""
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if "frame_of_discernment" not in data or "bba_sources" not in data:
        raise ValueError(
            f"JSON-файл {path} не соответствует формату DASS "
            "(требуются ключи 'frame_of_discernment' и 'bba_sources')."
        )
    return data


def load_input_csv(path: Path) -> Dict[str, Any]:
    """Загружает входные данные из CSV-файла произвольного объёма и приводит их к формату DASS.

    Ожидаемые колонки CSV:
        source_id,focal_element,mass
    """
    sources_map: "OrderedDict[str, Dict[str, float]]" = OrderedDict()
    frame_elements: set[str] = set()

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"source_id", "focal_element", "mass"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"CSV-файл {path} должен содержать колонки: source_id, focal_element, mass."
            )
        for row_num, row in enumerate(reader, start=2):
            src_id = (row["source_id"] or "").strip()
            subset_raw = (row["focal_element"] or "").strip()
            mass_raw = (row["mass"] or "").strip()
            if not src_id or not mass_raw:
                raise ValueError(f"Пустое обязательное поле в строке {row_num} файла {path}.")
            subset = parse_subset_str(subset_raw)
            mass_val = float(mass_raw)
            frame_elements.update(str(e) for e in subset)
            key_str = format_subset(subset)
            src_bba = sources_map.setdefault(src_id, {})
            src_bba[key_str] = src_bba.get(key_str, 0.0) + mass_val

    if not sources_map:
        raise ValueError(f"CSV-файл {path} не содержит данных об источниках.")

    return {
        "metadata": {
            "format": "DASS",
            "version": "1.0",
            "source_file": str(path.name),
            "imported_from": "csv",
        },
        "frame_of_discernment": sorted(frame_elements),
        "bba_sources": [
            {"id": src_id, "bba": bba} for src_id, bba in sources_map.items()
        ],
    }


def load_input_file(path: Path) -> Dict[str, Any]:
    """Автоматически определяет формат входного файла по расширению (.json или .csv)."""
    suffix = path.suffix.lower()
    if suffix == ".json":
        return load_input_json(path)
    if suffix == ".csv":
        return load_input_csv(path)
    raise ValueError(f"Неподдерживаемый формат файла '{suffix}'. Используйте .json или .csv.")


def run_cp_pipeline(
    dass_data: Dict[str, Any],
    engine: Any,
    alpha: float,
) -> Tuple[Dict[str, Any], float]:
    """Выполняет 4-шаговый конвейер DS-Benchmark на выбранном CP-движке.

    Возвращает кортеж (структурированный результат, общее время выполнения в мс).
    """
    frame_elements = list(dass_data["frame_of_discernment"])
    frame = frozenset(frame_elements)
    bpas: List[MassFunction] = []
    for source in dass_data["bba_sources"]:
        bpa: MassFunction = {}
        for subset_str, mass in source["bba"].items():
            bpa[parse_subset_str(subset_str)] = float(mass)
        bpas.append(bpa)

    t0 = time.perf_counter()

    # Шаг 1: расчёт Bel и Pl по первому источнику для всех элементарных гипотез.
    step1_bel = {
        format_subset(frozenset([h])): round(belief(bpas[0], frozenset([h])), 10)
        for h in frame_elements
    }
    step1_pl = {
        format_subset(frozenset([h])): round(plausibility(bpas[0], frozenset([h])), 10)
        for h in frame_elements
    }

    # Шаг 2: комбинирование по правилу Демпстера.
    dempster_bpa, dempster_stats = engine.combine(bpas, rule="dempster", universe=frame)
    step2_bel = {
        format_subset(frozenset([h])): round(belief(dempster_bpa, frozenset([h])), 10)
        for h in frame_elements
    }
    step2_pl = {
        format_subset(frozenset([h])): round(plausibility(dempster_bpa, frozenset([h])), 10)
        for h in frame_elements
    }

    # Шаг 3: дисконтирование Шейфера (alpha) + комбинирование по правилу Демпстера.
    discounted_bpas = [discount_mass(bpa, alpha, frame) for bpa in bpas]
    disc_dempster_bpa, disc_stats = engine.combine(discounted_bpas, rule="dempster", universe=frame)

    # Шаг 4: комбинирование по n-арному правилу Ягера.
    yager_bpa, yager_stats = engine.combine(bpas, rule="yager", universe=frame)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    result = {
        "frame_of_discernment": frame_elements,
        "sources_count": len(bpas),
        "discount_alpha": alpha,
        "step1_original_source0": {
            "belief": step1_bel,
            "plausibility": step1_pl,
        },
        "step2_dempster": {
            "conflict_k": round(dempster_stats.conflict_k, 10),
            "masses": format_bpa(dempster_bpa),
            "belief": step2_bel,
            "plausibility": step2_pl,
        },
        "step3_discount_dempster": {
            "conflict_k": round(disc_stats.conflict_k, 10),
            "masses": format_bpa(disc_dempster_bpa),
        },
        "step4_yager": {
            "conflict_k": round(yager_stats.conflict_k, 10),
            "masses": format_bpa(yager_bpa),
        },
    }
    return result, elapsed_ms


def compare_with_reference(
    actual: Dict[str, Any],
    expected: Dict[str, Any],
    tol: float = 1e-9,
) -> Tuple[bool, float, List[str]]:
    """Рекурсивно сравнивает вычисленный результат с эталонным JSON-выходом.

    Возвращает кортеж (успешно_ли, максимальное_отклонение, список_расхождений).
    """
    diffs: List[str] = []
    max_diff = 0.0

    def _walk(a: Any, e: Any, path: str) -> None:
        nonlocal max_diff
        if isinstance(e, dict) and isinstance(a, dict):
            all_keys = sorted(set(e.keys()) | set(a.keys()))
            for k in all_keys:
                if k not in a:
                    diffs.append(f"{path}.{k}: отсутствует в вычисленном результате")
                elif k not in e:
                    diffs.append(f"{path}.{k}: лишний ключ в вычисленном результате")
                else:
                    _walk(a[k], e[k], f"{path}.{k}")
        elif isinstance(e, (int, float)) and isinstance(a, (int, float)):
            delta = abs(float(a) - float(e))
            if delta > max_diff:
                max_diff = delta
            if delta > tol:
                diffs.append(f"{path}: получено {a}, ожидалось {e} (|diff|={delta:.2e})")
        else:
            if a != e:
                diffs.append(f"{path}: получено {a!r}, ожидалось {e!r}")

    _walk(actual, expected, "root")
    return len(diffs) == 0, max_diff, diffs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Иллюстративный запуск и эталонная проверка CP-адаптеров DS-Benchmark."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Путь к входному файлу (.json в формате DASS или .csv).",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        default=DEFAULT_REFERENCE_PATH,
        help="Путь к эталонному выходному JSON-файлу для автоматической сверки.",
    )
    parser.add_argument(
        "--no-reference",
        action="store_true",
        help="Отключить сравнение с эталонным файлом (для произвольных пользовательских данных).",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=None,
        help="Коэффициент дисконтирования alpha в [0, 1] (по умолчанию берётся из метаданных или 0.2).",
    )
    parser.add_argument(
        "--export",
        type=Path,
        default=None,
        help="Необязательный путь для сохранения вычисленного результата в JSON.",
    )
    args = parser.parse_args()

    # 1. Импорт входных данных (JSON или CSV произвольного размера).
    dass_data = load_input_file(args.input)
    alpha = (
        args.alpha
        if args.alpha is not None
        else float(dass_data.get("metadata", {}).get("discount_alpha", 0.2))
    )

    print("=== ВХОДНЫЕ ДАННЫЕ ===")
    print(f"Файл: {args.input}")
    print(f"Фрейм различения Theta: {dass_data['frame_of_discernment']}")
    print(f"Число источников: {len(dass_data['bba_sources'])}, дисконтирование alpha = {alpha}")
    for src in dass_data["bba_sources"]:
        print(f"  - {src['id']}: {src['bba']}")

    # 2. Прогон на доступных CP-движках.
    engines: List[Tuple[str, Any]] = [("cp_bitmask", BitmaskCPEngine())]
    if OrToolsCPEngine.is_available():
        engines.insert(0, ("cp_sat", OrToolsCPEngine()))
    else:
        print("\n[Внимание] OR-Tools не установлен — пропускаем cp_sat, выполняем cp_bitmask.")

    results_by_engine: Dict[str, Dict[str, Any]] = {}
    print("\n=== РЕЗУЛЬТАТЫ РАСЧЁТА ===")
    for name, engine in engines:
        res, elapsed_ms = run_cp_pipeline(dass_data, engine, alpha=alpha)
        results_by_engine[name] = res
        print(f"\nДвижок: {name} (время 4 шагов: {elapsed_ms:.3f} мс)")
        print(f"  Шаг 2 (Демпстер, K = {res['step2_dempster']['conflict_k']}):")
        print(f"    Массы: {res['step2_dempster']['masses']}")
        print(f"    Bel:   {res['step2_dempster']['belief']}")
        print(f"    Pl:    {res['step2_dempster']['plausibility']}")
        print(f"  Шаг 3 (Дисконтирование alpha={alpha} + Демпстер, K = {res['step3_discount_dempster']['conflict_k']}):")
        print(f"    Массы: {res['step3_discount_dempster']['masses']}")
        print(f"  Шаг 4 (Ягер, K = {res['step4_yager']['conflict_k']}):")
        print(f"    Массы: {res['step4_yager']['masses']}")

    # 3. Кросс-проверка между cp_sat и cp_bitmask.
    all_ok = True
    if "cp_sat" in results_by_engine and "cp_bitmask" in results_by_engine:
        ok_cross, max_cross, diffs_cross = compare_with_reference(
            results_by_engine["cp_sat"], results_by_engine["cp_bitmask"]
        )
        print(f"\n=== СВЕРКА cp_sat vs cp_bitmask ===")
        print(f"Статус: {'[OK]' if ok_cross else '[FAIL]'} (max_abs_diff = {max_cross:.2e})")
        if not ok_cross:
            all_ok = False
            for d in diffs_cross:
                print(f"  ! {d}")

    # 4. Сверка с эталонным выходным файлом (если не отключена).
    if not args.no_reference and args.reference.exists():
        with args.reference.open("r", encoding="utf-8") as fh:
            expected = json.load(fh)
        print(f"\n=== СВЕРКА С ЭТАЛОННЫМ ВЫХОДОМ ({args.reference.name}) ===")
        for name, res in results_by_engine.items():
            ok_ref, max_ref, diffs_ref = compare_with_reference(res, expected)
            status = "[OK]" if ok_ref else "[FAIL]"
            print(f"  {name:10s}: {status} (max_abs_diff = {max_ref:.2e})")
            if not ok_ref:
                all_ok = False
                for d in diffs_ref:
                    print(f"    ! {d}")

    # 5. Опциональный экспорт результата в JSON.
    if args.export is not None:
        primary_key = "cp_bitmask" if "cp_bitmask" in results_by_engine else next(iter(results_by_engine))
        args.export.parent.mkdir(parents=True, exist_ok=True)
        with args.export.open("w", encoding="utf-8") as fh:
            json.dump(results_by_engine[primary_key], fh, ensure_ascii=False, indent=2)
        print(f"\nРезультат сохранён в: {args.export}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
