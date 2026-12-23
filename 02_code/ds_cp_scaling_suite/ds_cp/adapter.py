"""Единый интерфейс адаптеров DS-Benchmark для воспроизводимого 4-шагового профилирования."""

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
    """Результат выполнения 4-шагового конвейера теории Демпстера — Шейфера."""

    adapter_name: str
    dempster_mass: MassFunction
    yager_mass: MassFunction
    beliefs: Dict[FocalSet, float]
    plausibilities: Dict[FocalSet, float]
    dempster_stats: CombinationStats
    yager_stats: CombinationStats


class DSAdapter(ABC):
    """Единый интерфейс адаптера, совместимый с рабочим процессом DS-Benchmark."""

    name: str

    @abstractmethod
    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str,
        universe: FocalSet,
    ) -> Tuple[MassFunction, CombinationStats]:
        """Комбинировать n функций масс по заданному правилу ('dempster' или 'yager')."""

    def run_4step_pipeline(
        self,
        mass_functions: Sequence[MassFunction],
        reliabilities: Sequence[float],
        universe: FocalSet,
        query_targets: Sequence[FocalSet],
    ) -> PipelineResult:
        """Выполнить полный 4-шаговый конвейер теории Демпстера — Шейфера."""
        # Шаг 1: Дисконтирование
        discounted = [
            discount_mass(m, alpha, universe)
            for m, alpha in zip(mass_functions, reliabilities)
        ]

        # Шаг 2: Правило комбинирования Демпстера
        dempster_mass, d_stats = self.combine(discounted, rule="dempster", universe=universe)

        # Шаг 3: Правило комбинирования Ягера
        yager_mass, y_stats = self.combine(discounted, rule="yager", universe=universe)

        # Шаг 4: Вычисление доверия (Bel) и правдоподобия (Pl) для целевых множеств (по объединённой массе Демпстера)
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
