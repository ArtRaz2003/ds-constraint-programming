"""Reproducible synthetic test generator for Dempster-Shafer benchmarks."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Tuple

from .types import FocalSet, MassFunction


@dataclass
class BenchmarkCase:
    """A reproducible synthetic test case for Dempster-Shafer evaluation."""

    universe: FocalSet
    mass_functions: List[MassFunction]
    reliabilities: List[float]
    query_targets: List[FocalSet]
    total_combinations: int


def generate_benchmark_case(
    universe_size: int = 20,
    num_masses: int = 10,
    focal_count: int = 3,
    focal_size_range: Tuple[int, int] = (4, 8),
    ensure_consistent: bool = True,
    include_ignorance: bool = False,
    seed: int = 42,
) -> BenchmarkCase:
    """Generate random mass functions over U = {1..universe_size}.

    Parameters
    ----------
    universe_size : int
        Cardinality |U| (Kaltsounidis & Karali default: 20).
    num_masses : int
        Number of independent evidence sources n.
    focal_count : int
        Number of focal elements q per mass function.
    focal_size_range : tuple[int, int]
        Min and max cardinality of generated focal sets (controls sparsity vs density).
    ensure_consistent : bool
        If True, guarantees at least one shared element across sources so K < 1.
    include_ignorance : bool
        If True, includes the full universe U as one focal element (useful for K=0 tests).
    seed : int
        Random seed for reproducibility.
    """
    rng = random.Random(seed)
    elements = list(range(1, universe_size + 1))
    universe = frozenset(elements)
    min_sz, max_sz = focal_size_range
    min_sz = max(1, min(min_sz, universe_size))
    max_sz = max(min_sz, min(max_sz, universe_size))

    anchor = rng.choice(elements) if ensure_consistent else None
    mass_functions: List[MassFunction] = []

    for _ in range(num_masses):
        focal_sets: List[FocalSet] = []
        seen = set()

        if include_ignorance:
            focal_sets.append(universe)
            seen.add(universe)

        # Optionally anchor the first focal set so K < 1 is guaranteed
        if anchor is not None and len(focal_sets) < focal_count:
            sz = rng.randint(min_sz, max_sz)
            others = rng.sample([e for e in elements if e != anchor], sz - 1)
            fs = frozenset([anchor] + others)
            focal_sets.append(fs)
            seen.add(fs)

        attempts = 0
        while len(focal_sets) < focal_count and attempts < 500:
            attempts += 1
            sz = rng.randint(min_sz, max_sz)
            fs = frozenset(rng.sample(elements, sz))
            if fs not in seen:
                focal_sets.append(fs)
                seen.add(fs)

        # Generate Dirichlet-like random weights summing to 1.0
        raw_weights = [rng.random() + 0.05 for _ in focal_sets]
        w_sum = sum(raw_weights)
        mass: MassFunction = {fs: w / w_sum for fs, w in zip(focal_sets, raw_weights)}
        mass_functions.append(mass)

    reliabilities = [round(rng.uniform(0.75, 0.98), 2) for _ in range(num_masses)]
    query_targets = [
        frozenset(rng.sample(elements, k))
        for k in (3, 5, 8, min(12, universe_size))
    ]
    total_combos = focal_count ** num_masses

    return BenchmarkCase(
        universe=universe,
        mass_functions=mass_functions,
        reliabilities=reliabilities,
        query_targets=query_targets,
        total_combinations=total_combos,
    )
