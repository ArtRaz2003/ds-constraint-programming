"""Базовые движки теории Демпстера — Шейфера: Generate-and-Test и попарное комбинирование множеств.

Реализует:
- GenerateAndTestEngine: n-арный декартов перебор фокальных элементов.
- PairwiseSetEngine: последовательное попарное комбинирование через пересечения Python frozenset
  (типичный паттерн в DSha / pyds / dstz / dstpy).
- Точные функции belief() и plausibility().
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Dict, List, Sequence, Tuple

from .types import FocalSet, MassFunction


@dataclass
class CombinationStats:
    """Телеметрия выполнения алгоритмов комбинирования."""

    evaluated_combinations: int = 0
    non_empty_intersections: int = 0
    conflict_k: float = 0.0


def belief(mass: MassFunction, target: FocalSet) -> float:
    """Вычислить Bel(A) = sum_{B subseteq A, B != empty} m(B)."""
    if not target:
        return 0.0
    return sum(v for b, v in mass.items() if b and b.issubset(target))


def plausibility(mass: MassFunction, target: FocalSet) -> float:
    """Вычислить Pl(A) = sum_{B intersect A != empty} m(B)."""
    if not target:
        return 0.0
    return sum(v for b, v in mass.items() if b and not b.isdisjoint(target))


def _finalize_rule(
    raw_masses: Dict[FocalSet, float],
    conflict_k: float,
    rule: str,
    universe: FocalSet,
) -> MassFunction:
    """Применить нормализацию Демпстера или перераспределение конфликта по Ягеру."""
    if rule == "dempster":
        denom = 1.0 - conflict_k
        if denom <= 1e-15:
            raise ValueError(
                "Total conflict (K = 1): Dempster's rule of combination is undefined."
            )
        return {fs: val / denom for fs, val in raw_masses.items() if val > 0.0}

    if rule == "yager":
        result = {fs: val for fs, val in raw_masses.items() if val > 0.0}
        if conflict_k > 0.0:
            result[universe] = result.get(universe, 0.0) + conflict_k
        return result

    raise ValueError(f"Unsupported combination rule: {rule!r}. Use 'dempster' or 'yager'.")


class GenerateAndTestEngine:
    """Точный n-арный движок перебора Generate-and-Test (базовый метод Kaltsounidis & Karali)."""

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str = "dempster",
        universe: FocalSet | None = None,
    ) -> Tuple[MassFunction, CombinationStats]:
        if not mass_functions:
            raise ValueError("At least one mass function is required.")
        if len(mass_functions) == 1:
            return dict(mass_functions[0]), CombinationStats(
                evaluated_combinations=len(mass_functions[0]),
                non_empty_intersections=len(mass_functions[0]),
                conflict_k=0.0,
            )

        if universe is None:
            all_elems = set()
            for m in mass_functions:
                for fs in m:
                    all_elems.update(fs)
            universe = frozenset(all_elems)

        items_list: List[List[Tuple[FocalSet, float]]] = [
            [(fs, v) for fs, v in m.items() if fs and v > 0.0]
            for m in mass_functions
        ]

        raw_masses: Dict[FocalSet, float] = {}
        non_empty_sum = 0.0
        evaluated = 0
        non_empty_count = 0

        for combo in product(*items_list):
            evaluated += 1
            inter = combo[0][0]
            prod_mass = combo[0][1]
            for fs, v in combo[1:]:
                inter = inter & fs
                prod_mass *= v
            if inter:
                non_empty_count += 1
                raw_masses[inter] = raw_masses.get(inter, 0.0) + prod_mass
                non_empty_sum += prod_mass

        conflict_k = max(0.0, 1.0 - non_empty_sum)
        result = _finalize_rule(raw_masses, conflict_k, rule=rule, universe=universe)
        return result, CombinationStats(
            evaluated_combinations=evaluated,
            non_empty_intersections=non_empty_count,
            conflict_k=conflict_k,
        )

    def direct_belief(
        self,
        mass_functions: Sequence[MassFunction],
        target: FocalSet,
        conflict_k: float = 0.0,
    ) -> Tuple[float, CombinationStats]:
        """Вычислить Bel(target) с помощью n-арного перебора Generate-and-Test при известном K (например, K=0)."""
        items_list = [
            [(fs, v) for fs, v in m.items() if fs and v > 0.0]
            for m in mass_functions
        ]
        bel_sum = 0.0
        evaluated = 0
        matched = 0
        for combo in product(*items_list):
            evaluated += 1
            inter = combo[0][0]
            prod_mass = combo[0][1]
            for fs, v in combo[1:]:
                inter = inter & fs
                prod_mass *= v
            if inter and inter.issubset(target):
                matched += 1
                bel_sum += prod_mass

        denom = 1.0 - conflict_k
        if denom <= 1e-15:
            raise ValueError("Total conflict (K = 1): belief is undefined.")
        return bel_sum / denom, CombinationStats(
            evaluated_combinations=evaluated,
            non_empty_intersections=matched,
            conflict_k=conflict_k,
        )


class PairwiseSetEngine:
    """Последовательное попарное комбинирование с использованием пересечений frozenset (базовый метод в стиле DSha)."""

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str = "dempster",
        universe: FocalSet | None = None,
    ) -> Tuple[MassFunction, CombinationStats]:
        if not mass_functions:
            raise ValueError("At least one mass function is required.")
        if len(mass_functions) == 1:
            return dict(mass_functions[0]), CombinationStats(
                evaluated_combinations=len(mass_functions[0]),
                non_empty_intersections=len(mass_functions[0]),
                conflict_k=0.0,
            )

        if universe is None:
            all_elems = set()
            for m in mass_functions:
                for fs in m:
                    all_elems.update(fs)
            universe = frozenset(all_elems)

        
        current: Dict[FocalSet, float] = {
            fs: v for fs, v in mass_functions[0].items() if fs and v > 0.0
        }
        evaluated = 0
        non_empty_steps = 0

        for m in mass_functions[1:]:
            next_raw: Dict[FocalSet, float] = {}
            m_items = [(fs, v) for fs, v in m.items() if fs and v > 0.0]
            for fs1, v1 in current.items():
                for fs2, v2 in m_items:
                    evaluated += 1
                    inter = fs1 & fs2
                    if inter:
                        non_empty_steps += 1
                        next_raw[inter] = next_raw.get(inter, 0.0) + v1 * v2
            current = next_raw
            if not current:
                break

        non_empty_sum = sum(current.values())
        conflict_k = max(0.0, 1.0 - non_empty_sum)
        result = _finalize_rule(current, conflict_k, rule=rule, universe=universe)
        return result, CombinationStats(
            evaluated_combinations=evaluated,
            non_empty_intersections=non_empty_steps,
            conflict_k=conflict_k,
        )
