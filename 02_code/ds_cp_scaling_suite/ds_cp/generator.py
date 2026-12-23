"""Воспроизводимый генератор синтетических тестов для бенчмарков теории Демпстера — Шейфера."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Tuple

from .types import FocalSet, MassFunction


@dataclass
class BenchmarkCase:
    """Воспроизводимый синтетический тестовый пример для оценки алгоритмов теории Демпстера — Шейфера."""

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
    """Сгенерировать случайные функции масс на универсуме U = {1..universe_size}.

    Параметры
    ----------
    universe_size : int
        Мощность универсума |U| (по умолчанию в Kaltsounidis & Karali: 20).
    num_masses : int
        Количество независимых источников свидетельств n.
    focal_count : int
        Количество фокальных элементов q в каждой функции масс.
    focal_size_range : tuple[int, int]
        Минимальная и максимальная мощность генерируемых фокальных множеств (задаёт разреженность/плотность).
    ensure_consistent : bool
        Если True, гарантирует наличие хотя бы одного общего элемента во всех источниках, чтобы K < 1.
    include_ignorance : bool
        Если True, включает полный универсум U в качестве одного из фокальных элементов (полезно для тестов с K=0).
    seed : int
        Начальное значение генератора случайных чисел (seed) для воспроизводимости.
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

        # Опционально привязываем первый фокальный элемент к опорному, чтобы гарантировать K < 1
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

        # Генерируем случайные веса (подобно распределению Дирихле), суммирующиеся в 1.0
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
