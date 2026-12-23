#!/usr/bin/env python3
"""
Бенчмарк сценариев, демонстрирующих реальные преимущества BitmaskCPEngine (cp_bitmask)
перед попарным frozenset (our / DSha), наивным Generate & Test и OR-Tools CP-SAT.

Особенности:
  - Замеряется ПОЛНЫЙ цикл (включая кодирование frozenset -> int bitmask и обратно).
  - Проверяется численная точность (max |Δm|) относительно эталона.
  - Включён контрольный плотный кейс (2 источника), чтобы честно показать
    границу применимости, где попарный frozenset остаётся быстрее.

Запуск из корня DS-Benchmark:
    python scripts/benchmark_bitmask_advantages.py
    python scripts/benchmark_bitmask_advantages.py --repeats 5 --save bitmask_results.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import statistics
import sys
import time
from pathlib import Path
from typing import Callable, Dict, FrozenSet, List, Optional, Sequence, Tuple

# Добавляем корень проекта DS-Benchmark в sys.path
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
for candidate in (PROJECT_ROOT, Path.cwd()):
    if (candidate / "src").is_dir() and str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from src.core.dempster_core import DempsterShafer
from src.core.cp_dempster_core import BitmaskCPEngine, OrToolsCPEngine

MassFunction = Dict[FrozenSet[str], float]


def _normalize(raw: MassFunction) -> MassFunction:
    total = sum(raw.values())
    if total <= 0:
        raise ValueError("Сумма масс должна быть положительной")
    return {fs: v / total for fs, v in raw.items() if v > 0.0}


def _max_diff(m1: MassFunction, m2: MassFunction) -> float:
    keys = set(m1.keys()) | set(m2.keys())
    return max((abs(m1.get(k, 0.0) - m2.get(k, 0.0)) for k in keys), default=0.0)


def yager_naive_exact(sources: Sequence[MassFunction], universe: FrozenSet[str]) -> MassFunction:
    """Точное многоисточниковое правило Ягера (Generate & Test).

    Примечание: попарное применение Ягера в DSha неассоциативно и для n >= 3
    даёт математически иной результат; здесь используется строгое определение.
    """
    raw: MassFunction = {}
    conflict_k = 0.0
    items = [list(s.items()) for s in sources]
    for combo in itertools.product(*items):
        inter = combo[0][0]
        prod = combo[0][1]
        for fs, v in combo[1:]:
            inter = inter & fs
            prod *= v
        if inter:
            raw[inter] = raw.get(inter, 0.0) + prod
        else:
            conflict_k += prod
    if conflict_k > 0.0:
        raw[universe] = raw.get(universe, 0.0) + conflict_k
    return raw


# ---------------------------------------------------------------------------
# Генераторы сценариев
# ---------------------------------------------------------------------------

def gen_delayed_full_conflict(
    theta_size: int = 40,
    n_dense: int = 5,
    n_focals: int = 25,
    seed: int = 7,
) -> Tuple[List[str], List[MassFunction]]:
    """Сценарий 1: Отложенный полный конфликт (K = 1).

    Первые n_dense источников плотные и пересекаются внутри theta[:30],
    раздувая промежуточную таблицу попарного DSha. Последний источник лежит
    в theta[30:], что делает глобальную границу пустой (global_bound == 0).
    """
    rng = random.Random(seed)
    theta = [f"H{i:02d}" for i in range(theta_size)]
    sources: List[MassFunction] = []
    for _ in range(n_dense):
        raw: MassFunction = {}
        while len(raw) < n_focals:
            raw[frozenset(rng.sample(theta[:30], 15))] = rng.uniform(0.2, 1.0)
        sources.append(_normalize(raw))
    sources.append({
        frozenset(theta[30:35]): 0.6,
        frozenset(theta[35:40]): 0.4,
    })
    return theta, sources


def gen_delayed_narrow_support(
    theta_size: int = 40,
    n_dense: int = 5,
    n_focals: int = 25,
    seed: int = 11,
) -> Tuple[List[str], List[MassFunction]]:
    """Сценарий 2: Отложенное сужение носителя (неконфликтный, K < 1).

    Первые n_dense источников имеют по 25 плотных элементов в theta[4:] и лишь
    1–2 элемента, задевающих theta[:4]. Последний источник сфокусирован на
    theta[:3]. Попарный DSha перемножает все плотные ветви до последнего шага,
    а cp_bitmask через global_bound и fail-first сразу сужает домены до 1–2 элементов.
    """
    rng = random.Random(seed)
    theta = [f"H{i:02d}" for i in range(theta_size)]
    sources: List[MassFunction] = []
    for _ in range(n_dense):
        raw: MassFunction = {}
        while len(raw) < n_focals:
            raw[frozenset(rng.sample(theta[4:], 14))] = rng.uniform(0.2, 1.0)
        raw[frozenset(theta[:4])] = rng.uniform(0.5, 1.0)
        sources.append(_normalize(raw))
    sources.append({
        frozenset(theta[:2]): 0.7,
        frozenset(theta[1:3]): 0.3,
    })
    return theta, sources


def gen_multisource_yager(
    n_sources: int = 8,
    n_focals: int = 4,
    seed: int = 21,
) -> Tuple[List[str], List[MassFunction]]:
    """Сценарий 3: Точное многоисточниковое правило Ягера (n = 8..11).

    Каждый источник имеет 2 совместимых фокальных элемента на общем ядре и
    (n_focals - 2) непересекающихся «шумовых» ветвей. Наивный перебор
    выполняет q^n операций, cp_sat платит оверхед решателя, а cp_bitmask
    отсекает несовместимые ветви за O(1) через битовые суффикс-границы.
    """
    rng = random.Random(seed)
    theta = [f"H{i:02d}" for i in range(4 + n_sources * 3)]
    sources: List[MassFunction] = []
    for s in range(n_sources):
        raw: MassFunction = {
            frozenset(theta[:3]): rng.uniform(0.30, 0.45),
            frozenset(theta[1:4]): rng.uniform(0.20, 0.35),
        }
        base = 4 + s * 3
        for j in range(n_focals - 2):
            raw[frozenset(theta[base + j : base + j + 2])] = rng.uniform(0.10, 0.25)
        sources.append(_normalize(raw))
    return theta, sources


def gen_control_dense_2src(
    theta_size: int = 30,
    n_focals: int = 40,
    seed: int = 99,
) -> Tuple[List[str], List[MassFunction]]:
    """Контрольный кейс: 2 плотных источника без возможности сужения.

    Честно показывает зону, где попарный frozenset (our) быстрее cp_bitmask.
    """
    rng = random.Random(seed)
    theta = [f"H{i:02d}" for i in range(theta_size)]
    sources: List[MassFunction] = []
    for _ in range(2):
        raw: MassFunction = {}
        while len(raw) < n_focals:
            raw[frozenset(rng.sample(theta, rng.randint(8, 16)))] = rng.uniform(0.1, 1.0)
        sources.append(_normalize(raw))
    return theta, sources


# ---------------------------------------------------------------------------
# Замер и форматирование
# ---------------------------------------------------------------------------

def measure(
    fn: Callable[[], MassFunction],
    repeats: int = 5,
    warmup: int = 1,
    expect_conflict: bool = False,
) -> Tuple[Optional[float], Optional[MassFunction], Optional[str]]:
    def _call() -> Optional[MassFunction]:
        try:
            return fn()
        except ValueError as exc:
            if expect_conflict:
                return None
            raise exc

    try:
        res = None
        for _ in range(warmup):
            res = _call()
        times_ms: List[float] = []
        for _ in range(repeats):
            t0 = time.perf_counter()
            res = _call()
            times_ms.append((time.perf_counter() - t0) * 1000.0)
        return statistics.median(times_ms), res, None
    except Exception as exc:
        return None, None, f"ERR:{type(exc).__name__}"


def _fmt(val: Optional[float], err: Optional[str]) -> str:
    return f"{val:8.2f}" if val is not None else f"{(err or '—'):>8}"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Бенчмарк сценариев преимущества BitmaskCPEngine (cp_bitmask)"
    )
    parser.add_argument("--repeats", type=int, default=5, help="Повторов на каждый кейс")
    parser.add_argument("--no-cpsat", action="store_true", help="Пропустить OR-Tools CP-SAT")
    parser.add_argument("--save", type=str, default="", help="Путь для сохранения JSON")
    args = parser.parse_args()

    use_sat = (not args.no_cpsat) and OrToolsCPEngine.is_available()
    bm = BitmaskCPEngine()
    sat = OrToolsCPEngine() if use_sat else None
    print(f"OR-Tools CP-SAT: {'включён' if use_sat else 'выключен/недоступен'} | repeats={args.repeats}")

    # --- Блок A: Правило Демпстера (сравнение с our / DSha и dsha_cp_hybrid) ---
    dempster_cases = [
        ("1a. Отлож. конфликт (n=6, 25 фок.)", *gen_delayed_full_conflict(40, 5, 25, 7), True),
        ("1b. Отлож. конфликт (n=7, 30 фок.)", *gen_delayed_full_conflict(40, 6, 30, 8), True),
        ("2a. Отлож. сужение (n=6, 26 фок.)", *gen_delayed_narrow_support(40, 5, 25, 11), False),
        ("2b. Отлож. сужение (n=7, 31 фок.)", *gen_delayed_narrow_support(40, 6, 30, 12), False),
        ("К.  Контроль: 2 плотных (40 фок.)", *gen_control_dense_2src(30, 40, 99), False),
    ]

    dempster_rows: List[Dict[str, object]] = []
    print("\n=== Блок A: Правило Демпстера (our vs dsha_cp_hybrid vs cp_bitmask vs cp_sat) ===")
    hdr_a = (
        f"{'Сценарий':<36} | {'our (ms)':>8} | {'hybrid':>8} | {'bitmask':>8} | "
        f"{'cp_sat':>8} | {'our/bm':>8} | {'sat/bm':>8} | {'max|Δm|':>9}"
    )
    print(hdr_a)
    print("-" * len(hdr_a))

    for name, theta, srcs, expect_k1 in dempster_cases:
        ds = DempsterShafer(theta)
        univ = frozenset(theta)

        t_our, r_our, e_our = measure(
            lambda: ds.dempster_combine_multiple(*srcs), args.repeats, 1, expect_k1
        )
        t_hyb, _, e_hyb = (
            measure(lambda: ds.dempster_combine_cp_hybrid(*srcs), args.repeats, 1, expect_k1)
            if hasattr(ds, "dempster_combine_cp_hybrid")
            else (None, None, "N/A")
        )
        t_bm, r_bm, e_bm = measure(
            lambda: bm.combine(srcs, rule="dempster", universe=univ)[0], args.repeats, 1, expect_k1
        )
        t_sat, _, e_sat = (
            measure(
                lambda: sat.combine(srcs, rule="dempster", universe=univ)[0],
                max(1, min(args.repeats, 3)),
                1,
                expect_k1,
            )
            if sat is not None
            else (None, None, "off")
        )

        diff = _max_diff(r_our, r_bm) if (r_our is not None and r_bm is not None) else None
        sp_our = (t_our / t_bm) if (t_our and t_bm) else None
        sp_sat = (t_sat / t_bm) if (t_sat and t_bm) else None

        print(
            f"{name:<36} | {_fmt(t_our, e_our)} | {_fmt(t_hyb, e_hyb)} | "
            f"{_fmt(t_bm, e_bm)} | {_fmt(t_sat, e_sat)} | "
            f"{(f'{sp_our:7.1f}x' if sp_our else '       —'):>8} | "
            f"{(f'{sp_sat:7.1f}x' if sp_sat else '       —'):>8} | "
            f"{('K=1.0' if expect_k1 else (f'{diff:9.2e}' if diff is not None else '        —')):>9}"
        )
        dempster_rows.append({
            "name": name, "our_ms": t_our, "hybrid_ms": t_hyb,
            "bitmask_ms": t_bm, "cpsat_ms": t_sat,
            "speedup_our_vs_bitmask": sp_our, "speedup_sat_vs_bitmask": sp_sat,
            "max_diff": diff,
        })

    # --- Блок B: Точное многоисточниковое правило Ягера ---
    yager_cases = [
        ("3a. Ягер точный (n=7, q=4 -> 16K)", *gen_multisource_yager(7, 4, 21), True),
        ("3b. Ягер точный (n=8, q=4 -> 65K)", *gen_multisource_yager(8, 4, 22), True),
        ("3c. Ягер точный (n=9, q=4 -> 262K)", *gen_multisource_yager(9, 4, 23), True),
        ("3d. Ягер точный (n=10, q=4 -> 1.0M)", *gen_multisource_yager(10, 4, 24), True),
        ("3e. Ягер точный (n=12, q=4 -> 16.7M)", *gen_multisource_yager(12, 4, 25), False),
    ]

    yager_rows: List[Dict[str, object]] = []
    print("\n=== Блок B: Точное многоисточниковое правило Ягера (Generate&Test vs cp_bitmask vs cp_sat) ===")
    hdr_b = (
        f"{'Сценарий':<36} | {'G&T (ms)':>8} | {'bitmask':>8} | {'cp_sat':>8} | "
        f"{'G&T/bm':>9} | {'sat/bm':>8} | {'max|Δm|':>9}"
    )
    print(hdr_b)
    print("-" * len(hdr_b))

    for name, theta, srcs, run_naive in yager_cases:
        univ = frozenset(theta)
        t_gt, r_gt, e_gt = (
            measure(lambda: yager_naive_exact(srcs, univ), max(1, min(args.repeats, 3)), 0)
            if run_naive
            else (None, None, "O(4^12)")
        )
        t_bm, r_bm, e_bm = measure(
            lambda: bm.combine(srcs, rule="yager", universe=univ)[0], args.repeats, 1
        )
        t_sat, r_sat, e_sat = (
            measure(
                lambda: sat.combine(srcs, rule="yager", universe=univ)[0],
                max(1, min(args.repeats, 3)),
                1,
            )
            if sat is not None
            else (None, None, "off")
        )

        ref = r_gt if r_gt is not None else r_sat
        diff = _max_diff(ref, r_bm) if (ref is not None and r_bm is not None) else None
        sp_gt = (t_gt / t_bm) if (t_gt and t_bm) else None
        sp_sat = (t_sat / t_bm) if (t_sat and t_bm) else None

        print(
            f"{name:<36} | {_fmt(t_gt, e_gt)} | {_fmt(t_bm, e_bm)} | {_fmt(t_sat, e_sat)} | "
            f"{(f'{sp_gt:8.1f}x' if sp_gt else '        —'):>9} | "
            f"{(f'{sp_sat:7.1f}x' if sp_sat else '       —'):>8} | "
            f"{(f'{diff:9.2e}' if diff is not None else '        —'):>9}"
        )
        yager_rows.append({
            "name": name, "naive_gt_ms": t_gt, "bitmask_ms": t_bm, "cpsat_ms": t_sat,
            "speedup_gt_vs_bitmask": sp_gt, "speedup_sat_vs_bitmask": sp_sat,
            "max_diff": diff,
        })

    if args.save:
        out = Path(args.save)
        out.write_text(
            json.dumps({"dempster": dempster_rows, "yager": yager_rows}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nСохранено в {out.resolve()}")


if __name__ == "__main__":
    main()