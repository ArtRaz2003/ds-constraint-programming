import csv
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.cp_dempster_core import BitmaskCPEngine, OrToolsCPEngine
from src.core.dempster_core import DempsterShafer


def generate_case(universe_size, num_masses, focal_count, size_range, seed):
    rng = random.Random(seed)
    universe = [f"h{i}" for i in range(universe_size)]
    frame = set(universe)
    core_elem = universe[0]
    bpas = []
    for _ in range(num_masses):
        focals = set()
        # 1 гарантированно совместимый фокальный элемент, чтобы K < 1
        k0 = rng.randint(*size_range)
        others = rng.sample(universe[1:], min(k0 - 1, universe_size - 1))
        focals.add(frozenset([core_elem] + others))
        while len(focals) < focal_count:
            k = rng.randint(*size_range)
            focals.add(frozenset(rng.sample(universe, min(k, universe_size))))
        weights = [rng.uniform(0.1, 1.0) for _ in range(len(focals))]
        s = sum(weights)
        bpas.append({f: w / s for f, w in zip(focals, weights)})
    return frame, bpas


def bench_ms(fn, repeats=5):
    times = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return round(statistics.median(times), 4)


def run_all():
    bm = BitmaskCPEngine()
    sat = OrToolsCPEngine()
    rows = []

    def evaluate_case(exp_name, label, n, frame, bpas):
        ds = DempsterShafer(frame)
        engines = [
            ("DSha", lambda: ds.dempster_combine_multiple(*bpas)),
            ("dsha_cp_hybrid", lambda: ds.dempster_combine_cp_hybrid(*bpas)),
            ("cp_bitmask", lambda: bm.combine(bpas, rule="dempster", universe=frame)),
            ("cp_sat", lambda: sat.combine(bpas, rule="dempster", universe=frame)),
            ("dsha_cp_sat", lambda: ds.dempster_combine_cp_sat(*bpas)),
        ]
        for name, fn in engines:
            ms = bench_ms(fn, repeats=5)
            rows.append({
                "experiment": exp_name,
                "label": label,
                "n": n,
                "adapter": name,
                "median_ms": ms,
            })
            print(f"{exp_name:14s} | {label:22s} | {name:14s} | {ms:8.4f} ms")

    print("=== EXP 1: Масштабирование по n (разреженный режим, |U|=20, q=3) ===")
    for n in (6, 8, 10, 12, 13, 14):
        frame, bpas = generate_case(20, n, 3, (3, 5), seed=100 + n)
        evaluate_case("exp1_scaling", f"n={n}", n, frame, bpas)

    print("\n=== EXP 2: Влияние плотности пересечений (|U|=20, n=8, q=3) ===")
    regimes = [
        ("Very Sparse (|F|=2..4)", (2, 4)),
        ("Sparse (|F|=4..6)", (4, 6)),
        ("Medium (|F|=7..10)", (7, 10)),
        ("Dense (|F|=12..16)", (12, 16)),
    ]
    for label, sz_range in regimes:
        frame, bpas = generate_case(20, 8, 3, sz_range, seed=2026)
        evaluate_case("exp2_density", label, 8, frame, bpas)

    out_path = ROOT / "scaling_5_approaches.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["experiment", "label", "n", "adapter", "median_ms"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nСохранено в: {out_path}")


if __name__ == "__main__":
    run_all()