"""Unified DS-Benchmark adapter interface for reproducible 4-step profiling.

Mirrors the 4-step evaluation pipeline from Parkhomenko, Novikov, Plekhanov (2026):
1. Discounting (Shafer discounting of evidence sources)
2. Dempster's rule of combination
3. Yager's rule of combination
4. Belief & Plausibility computation on target hypotheses
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Sequence, Tuple

from .baseline import (
    CombinationStats,
    GenerateAndTestEngine,
    PairwiseSetEngine,
    belief,
    plausibility,
)
from .cp_engine import BitmaskCPEngine, OrToolsCPEngine
from .types import FocalSet, MassFunction, discount_mass


@dataclass
class PipelineResult:
    """Output of the 4-step Dempster-Shafer pipeline."""

    adapter_name: str
    dempster_mass: MassFunction
    yager_mass: MassFunction
    beliefs: Dict[FocalSet, float]
    plausibilities: Dict[FocalSet, float]
    dempster_stats: CombinationStats
    yager_stats: CombinationStats


class DSAdapter(ABC):
    """Unified adapter interface compatible with DS-Benchmark workflow."""

    name: str

    @abstractmethod
    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str,
        universe: FocalSet,
    ) -> Tuple[MassFunction, CombinationStats]:
        """Combine n mass functions using the specified rule ('dempster' or 'yager')."""

    def run_4step_pipeline(
        self,
        mass_functions: Sequence[MassFunction],
        reliabilities: Sequence[float],
        universe: FocalSet,
        query_targets: Sequence[FocalSet],
    ) -> PipelineResult:
        """Execute the complete 4-step Dempster-Shafer workflow."""
        # Step 1: Discounting
        discounted = [
            discount_mass(m, alpha, universe)
            for m, alpha in zip(mass_functions, reliabilities)
        ]

        # Step 2: Dempster's rule of combination
        dempster_mass, d_stats = self.combine(discounted, rule="dempster", universe=universe)

        # Step 3: Yager's rule of combination
        yager_mass, y_stats = self.combine(discounted, rule="yager", universe=universe)

        # Step 4: Belief and Plausibility on query targets (over Dempster joint mass)
        beliefs = {t: belief(dempster_mass, t) for t in query_targets}
        plausibilities = {t: plausibility(dempster_mass, t) for t in query_targets}

        return PipelineResult(
            adapter_name=self.name,
            dempster_mass=dempster_mass,
            yager_mass=yager_mass,
            beliefs=beliefs,
            plausibilities=plausibilities,
            dempster_stats=d_stats,
            yager_stats=y_stats,
        )


class GenerateAndTestAdapter(DSAdapter):
    name = "Generate-and-Test (baseline)"

    def __init__(self) -> None:
        self._engine = GenerateAndTestEngine()

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str,
        universe: FocalSet,
    ) -> Tuple[MassFunction, CombinationStats]:
        return self._engine.combine(mass_functions, rule=rule, universe=universe)


class PairwiseSetAdapter(DSAdapter):
    name = "Pairwise frozenset (DSha-style)"

    def __init__(self) -> None:
        self._engine = PairwiseSetEngine()

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str,
        universe: FocalSet,
    ) -> Tuple[MassFunction, CombinationStats]:
        return self._engine.combine(mass_functions, rule=rule, universe=universe)


class OrToolsCPAdapter(DSAdapter):
    name = "CP-SAT (OR-Tools)"

    def __init__(self) -> None:
        self._engine = OrToolsCPEngine()

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str,
        universe: FocalSet,
    ) -> Tuple[MassFunction, CombinationStats]:
        return self._engine.combine(mass_functions, rule=rule, universe=universe)


class BitmaskCPAdapter(DSAdapter):
    name = "Bitmask CP (Propagation)"

    def __init__(self) -> None:
        self._engine = BitmaskCPEngine()

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str,
        universe: FocalSet,
    ) -> Tuple[MassFunction, CombinationStats]:
        return self._engine.combine(mass_functions, rule=rule, universe=universe)
