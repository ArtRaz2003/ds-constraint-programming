"""Воспроизводимый набор бенчмарков, объединяющий методику Constraint Programming и DS-Benchmark.

Запускает 4 эксперимента:
1. Масштабирование по числу функций масс n (|U|=20, q=3, разреженные пересечения).
2. Сравнение разреженного и плотного режимов (демонстрация преимуществ CP и накладных расходов решателя).
3. Прямой расчёт Bel(A) для различных размеров целевого множества (таблица 4 из Kaltsounidis-Karali).
4. Полный 4-шаговый конвейер DS-Benchmark (дисконтирование -> Демпстер -> Ягер -> Bel/Pl)
   с профилированием процессорного времени и пикового потребления памяти (tracemalloc).
"""

from __future__ import annotations

import csv
import os
import time
import tracemalloc
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from ds_cp import (
    BitmaskCPAdapter,
    BitmaskCPEngine,
    GenerateAndTestAdapter,
    GenerateAndTestEngine,
    OrToolsCPAdapter,
    OrToolsCPEngine,
    PairwiseSetAdapter,
    generate_benchmark_case,
)

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _measure(fn) -> Tuple[float, float, object]:
    """Возвращает кортеж (время_мс, пиковая_память_КБ, результат)."""
    tracemalloc.start()
    t0 = time.perf_counter()
    res = fn()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return elapsed_ms, peak_bytes / 1024.0, res


def run_exp1_scaling_n() -> List[Dict[str, object]]:
    """Эксперимент 1: масштабирование по числу функций масс n (|U|=20, q=3, разреженный режим)."""
    rows: List[Dict[str, object]] = []
    adapters = [
        GenerateAndTestAdapter(),
        PairwiseSetAdapter(),
        OrToolsCPAdapter(),
        BitmaskCPAdapter(),
    ]
    for n in (6, 8, 10, 12, 13, 14):
        case = generate_benchmark_case(
            universe_size=20,
            num_masses=n,
            focal_count=3,
            focal_size_range=(3, 5),
            ensure_consistent=True,
            seed=100 + n,
        )
        for adapter in adapters:
            # Пропускаем Generate-and-Test при n > 12 (3^13 = 1,59 млн комбинаций)
            if isinstance(adapter, GenerateAndTestAdapter) and n > 12:
                continue
            ms, peak_kb, (_, stats) = _measure(
                lambda a=adapter: a.combine(case.mass_functions, rule="dempster", universe=case.universe)
            )
            rows.append(
                {
                    "experiment": "exp1_scaling_n",
                    "n_masses": n,
                    "q_focals": 3,
                    "universe_size": 20,
                    "total_combinations": case.total_combinations,
                    "adapter": adapter.name,
                    "time_ms": round(ms, 3),
                    "peak_kb": round(peak_kb, 2),
                    "evaluated": stats.evaluated_combinations,
                    "non_empty": stats.non_empty_intersections,
                    "conflict_k": round(stats.conflict_k, 6),
                }
            )
    return rows


def run_exp2_density() -> List[Dict[str, object]]:
    """Эксперимент 2: сравнение разреженных и плотных пересечений (|U|=20, n=8, q=3)."""
    rows: List[Dict[str, object]] = []
    adapters = [
        GenerateAndTestAdapter(),
        PairwiseSetAdapter(),
        OrToolsCPAdapter(),
        BitmaskCPAdapter(),
    ]
    regimes = [
        ("Very Sparse (|F|=2..4)", (2, 4)),
        ("Sparse (|F|=4..6)", (4, 6)),
        ("Medium (|F|=7..10)", (7, 10)),
        ("Dense (|F|=12..16)", (12, 16)),
    ]
    for label, sz_range in regimes:
        case = generate_benchmark_case(
            universe_size=20,
            num_masses=8,
            focal_count=3,
            focal_size_range=sz_range,
            ensure_consistent=True,
            seed=2026,
        )
        for adapter in adapters:
            ms, peak_kb, (_, stats) = _measure(
                lambda a=adapter: a.combine(case.mass_functions, rule="dempster", universe=case.universe)
            )
            rows.append(
                {
                    "experiment": "exp2_density",
                    "regime": label,
                    "n_masses": 8,
                    "q_focals": 3,
                    "universe_size": 20,
                    "total_combinations": case.total_combinations,
                    "adapter": adapter.name,
                    "time_ms": round(ms, 3),
                    "peak_kb": round(peak_kb, 2),
                    "evaluated": stats.evaluated_combinations,
                    "non_empty": stats.non_empty_intersections,
                    "conflict_k": round(stats.conflict_k, 6),
                }
            )
    return rows


def run_exp3_direct_belief() -> List[Dict[str, object]]:
    """Эксперимент 3: прямой расчёт Bel(A) для подмножеств A разного размера (|U|=20, n=10, q=3)."""
    rows: List[Dict[str, object]] = []
    gt = GenerateAndTestEngine()
    cp = OrToolsCPEngine()
    bm = BitmaskCPEngine()

    case = generate_benchmark_case(
        universe_size=20,
        num_masses=10,
        focal_count=3,
        focal_size_range=(4, 7),
        ensure_consistent=True,
        seed=303,
    )
    _, st_ref = bm.combine(case.mass_functions, rule="dempster", universe=case.universe)
    k = st_ref.conflict_k
    elems = sorted(case.universe)

    for target_size in (2, 5, 10, 15, 20):
        target = frozenset(elems[:target_size])
        for name, fn in (
            ("Generate-and-Test", lambda t=target: gt.direct_belief(case.mass_functions, t, conflict_k=k)),
            ("CP-SAT (OR-Tools)", lambda t=target: cp.direct_belief(case.mass_functions, t, conflict_k=k, universe=case.universe)),
            ("Bitmask CP", lambda t=target: bm.direct_belief(case.mass_functions, t, conflict_k=k, universe=case.universe)),
        ):
            ms, peak_kb, (bel_val, stats) = _measure(fn)
            rows.append(
                {
                    "experiment": "exp3_direct_belief",
                    "target_size": target_size,
                    "adapter": name,
                    "time_ms": round(ms, 3),
                    "peak_kb": round(peak_kb, 2),
                    "evaluated": stats.evaluated_combinations,
                    "matched": stats.non_empty_intersections,
                    "bel_value": round(bel_val, 6),
                }
            )
    return rows


def run_exp4_4step_pipeline() -> List[Dict[str, object]]:
    """Эксперимент 4: полный 4-шаговый конвейер DS-Benchmark (дисконтирование + Демпстер + Ягер + Bel/Pl)."""
    rows: List[Dict[str, object]] = []
    adapters = [
        GenerateAndTestAdapter(),
        PairwiseSetAdapter(),
        OrToolsCPAdapter(),
        BitmaskCPAdapter(),
    ]
    case = generate_benchmark_case(
        universe_size=20,
        num_masses=8,
        focal_count=3,
        focal_size_range=(4, 7),
        ensure_consistent=True,
        seed=404,
    )
    for adapter in adapters:
        ms, peak_kb, res = _measure(
            lambda a=adapter: a.run_4step_pipeline(
                case.mass_functions,
                case.reliabilities,
                case.universe,
                case.query_targets,
            )
        )
        rows.append(
            {
                "experiment": "exp4_4step_pipeline",
                "n_masses": 8,
                "q_focals": 3,
                "adapter": adapter.name,
                "time_ms": round(ms, 3),
                "peak_kb": round(peak_kb, 2),
                "non_empty": res.dempster_stats.non_empty_intersections,
                "conflict_k": round(res.dempster_stats.conflict_k, 6),
            }
        )
    return rows


def save_csv(rows: List[Dict[str, object]], path: Path) -> None:
    if not rows:
        return
    fieldnames: List[str] = []
    for r in rows:
        for k in r:
            if k not in fieldnames:
                fieldnames.append(k)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def plot_results(
    exp1: List[Dict[str, object]],
    exp2: List[Dict[str, object]],
    exp3: List[Dict[str, object]],
    exp4: List[Dict[str, object]],
    out_path: Path,
) -> None:
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.grid": True,
            "grid.alpha": 0.3,
        }
    )
    fig, axes = plt.subplots(2, 2, figsize=(14, 10), dpi=150)
    colors = {
        "Generate-and-Test (baseline)": "#d62728",
        "Generate-and-Test": "#d62728",
        "Pairwise frozenset (DSha-style)": "#ff7f0e",
        "CP-SAT (OR-Tools)": "#1f77b4",
        "Bitmask CP (Propagation)": "#2ca02c",
        "Bitmask CP": "#2ca02c",
    }

    # Панель 1: эксперимент 1 — масштабирование по n (логарифмическая шкала)
    ax = axes[0, 0]
    for adapter in (
        "Generate-and-Test (baseline)",
        "Pairwise frozenset (DSha-style)",
        "CP-SAT (OR-Tools)",
        "Bitmask CP (Propagation)",
    ):
        sub = [r for r in exp1 if r["adapter"] == adapter]
        xs = [r["n_masses"] for r in sub]
        ys = [max(float(r["time_ms"]), 0.01) for r in sub]
        ax.plot(xs, ys, marker="o", linewidth=2, label=adapter, color=colors[adapter])
    ax.set_yscale("log")
    ax.set_title("1. Масштабирование по числу источников n (|U|=20, q=3)")
    ax.set_xlabel("Число функций масс n")
    ax.set_ylabel("Время (мс, лог. шкала)")
    ax.legend(fontsize=8)

    # Панель 2: эксперимент 2 — разреженный и плотный режимы
    ax = axes[0, 1]
    regimes = list(dict.fromkeys(r["regime"] for r in exp2))
    adapters_order = [
        "Generate-and-Test (baseline)",
        "Pairwise frozenset (DSha-style)",
        "CP-SAT (OR-Tools)",
        "Bitmask CP (Propagation)",
    ]
    x = np.arange(len(regimes))
    width = 0.2
    for idx, adapter in enumerate(adapters_order):
        ys = [
            float(next(r["time_ms"] for r in exp2 if r["regime"] == reg and r["adapter"] == adapter))
            for reg in regimes
        ]
        ax.bar(x + (idx - 1.5) * width, ys, width, label=adapter, color=colors[adapter])
    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels([r.split(" (")[0] for r in regimes], fontsize=9)
    ax.set_title("2. Влияние плотности пересечений (|U|=20, n=8, q=3)")
    ax.set_ylabel("Время (мс, лог. шкала)")
    ax.legend(fontsize=8)

    # Панель 3: эксперимент 3 — прямой расчёт меры доверия Bel(A)
    ax = axes[1, 0]
    for name in ("Generate-and-Test", "CP-SAT (OR-Tools)", "Bitmask CP"):
        sub = [r for r in exp3 if r["adapter"] == name]
        xs = [r["target_size"] for r in sub]
        ys = [max(float(r["time_ms"]), 0.01) for r in sub]
        ax.plot(xs, ys, marker="s", linewidth=2, label=name, color=colors[name])
    ax.set_yscale("log")
    ax.set_title("3. Прямой расчёт Bel(A) от размера цели |A| (|U|=20, n=10, q=3)")
    ax.set_xlabel("Размер целевого множества |A|")
    ax.set_ylabel("Время (мс, лог. шкала)")
    ax.legend(fontsize=8)

    # Панель 4: эксперимент 4 — полный 4-шаговый конвейер (время + память)
    ax = axes[1, 1]
    names = [str(r["adapter"]) for r in exp4]
    short_names = ["Gen & Test", "Pairwise\nfrozenset", "CP-SAT\n(OR-Tools)", "Bitmask CP"]
    times = [float(r["time_ms"]) for r in exp4]
    mems = [float(r["peak_kb"]) for r in exp4]
    x4 = np.arange(len(names))
    bars = ax.bar(x4, times, width=0.5, color=[colors[n] for n in names], alpha=0.85)
    ax.set_yscale("log")
    ax.set_xticks(x4)
    ax.set_xticklabels(short_names, fontsize=9)
    ax.set_title("4. Полный 4-шаговый пайплайн DS-Benchmark (n=8, q=3)")
    ax.set_ylabel("Время (мс, лог. шкала)")
    ax.set_ylim(bottom=min(times) * 0.5, top=max(times) * 5.0)
    for bar, t_val, m_val in zip(bars, times, mems):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            t_val * 1.15,
            f"{t_val:.1f} ms\n({m_val:.0f} KB)",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    fig.suptitle(
        "Constraint Programming в фреймворках Демпстера–Шеффера (Kaltsounidis–Karali & DS-Benchmark)",
        fontsize=13,
        fontweight="bold",
        y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    print("Running Experiment 1: Scaling with n...")
    exp1 = run_exp1_scaling_n()
    print("Running Experiment 2: Sparse vs Dense...")
    exp2 = run_exp2_density()
    print("Running Experiment 3: Direct Bel(A)...")
    exp3 = run_exp3_direct_belief()
    print("Running Experiment 4: Full 4-step DS-Benchmark pipeline...")
    exp4 = run_exp4_4step_pipeline()

    all_rows = exp1 + exp2 + exp3 + exp4
    csv_path = RESULTS_DIR / "benchmark_results.csv"
    plot_path = RESULTS_DIR / "benchmark_charts.png"
    save_csv(all_rows, csv_path)
    plot_results(exp1, exp2, exp3, exp4, plot_path)

    print(f"\nSaved CSV:   {csv_path}")
    print(f"Saved Chart: {plot_path}\n")

    print("=== Experiment 1: Scaling n (|U|=20, q=3, sparse) ===")
    for r in exp1:
        print(
            f"n={r['n_masses']:2d} | {r['adapter']:32s} | {r['time_ms']:8.2f} ms | "
            f"mem={r['peak_kb']:7.1f} KB | eval={r['evaluated']:7d} | non_empty={r['non_empty']:5d}"
        )

    print("\n=== Experiment 2: Density (|U|=20, n=8, q=3) ===")
    for r in exp2:
        print(
            f"{r['regime']:24s} | {r['adapter']:32s} | {r['time_ms']:8.2f} ms | "
            f"non_empty={r['non_empty']:5d}"
        )

    print("\n=== Experiment 3: Direct Bel(A) (|U|=20, n=10, q=3) ===")
    for r in exp3:
        print(
            f"|A|={r['target_size']:2d} | {r['adapter']:20s} | {r['time_ms']:8.2f} ms | "
            f"matched={r['matched']:5d} | Bel={r['bel_value']:.4f}"
        )

    print("\n=== Experiment 4: 4-step DS-Benchmark Pipeline (n=8, q=3) ===")
    for r in exp4:
        print(
            f"{r['adapter']:32s} | {r['time_ms']:8.2f} ms | mem={r['peak_kb']:7.1f} KB | "
            f"K={r['conflict_k']:.4f}"
        )


if __name__ == "__main__":
    main()
