"""Baseline Dempster-Shafer engines: Generate-and-Test and Pairwise Set Combination.

Implements:
- GenerateAndTestEngine: n-ary Cartesian enumeration of focal elements (Kaltsounidis & Karali baseline).
- PairwiseSetEngine: sequential pairwise combination using Python frozenset intersections
  (typical pattern in DSha / pyds / dstz / dstpy).
- Exact belief() and plausibility() functions.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Dict, List, Sequence, Tuple

from .types import FocalSet, MassFunction


@dataclass
class CombinationStats:
    """Execution telemetry for combination algorithms."""

    evaluated_combinations: int = 0
    non_empty_intersections: int = 0
    conflict_k: float = 0.0


def belief(mass: MassFunction, target: FocalSet) -> float:
    """Compute Bel(A) = sum_{B subseteq A, B != empty} m(B)."""
    if not target:
        return 0.0
    return sum(v for b, v in mass.items() if b and b.issubset(target))


def plausibility(mass: MassFunction, target: FocalSet) -> float:
    """Compute Pl(A) = sum_{B intersect A != empty} m(B)."""
    if not target:
        return 0.0
    return sum(v for b, v in mass.items() if b and not b.isdisjoint(target))


def _finalize_rule(
    raw_masses: Dict[FocalSet, float],
    conflict_k: float,
    rule: str,
    universe: FocalSet,
) -> MassFunction:
    """Apply Dempster normalization or Yager conflict reassignment."""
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
    """Exact n-ary generate-and-test engine (Kaltsounidis & Karali baseline)."""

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
        """Compute Bel(target) via n-ary generate-and-test assuming known K (e.g., K=0)."""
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
    """Sequential pairwise combination using frozenset intersections (DSha-style baseline)."""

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

        # Note: Yager's rule is NOT associative under pairwise reassignment of K to U.
        # For exact n-ary Yager, we accumulate unnormalized conjunctive masses pairwise
        # and assign total conflict K = 1 - sum(m_conj) to U at the end.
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
