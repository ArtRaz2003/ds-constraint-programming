"""Constraint Programming extensions for Dempster-Shafer Theory frameworks.

Based on:
1. A. Kaltsounidis, I. Karali, "Dempster-Shafer Theory: How Constraint Programming Can Help",
   IPMU 2020, pp. 354-367 (doi:10.1007/978-3-030-50143-3_27).
2. V. A. Parkhomenko, F. A. Novikov, E. S. Plekhanov, "Теория Демпстера — Шейфера:
   разработка новой программной реализации и создание бенчмарка",
   Computer Tools in Education, No. 2, 2026, pp. 57-73 (doi:10.32603/2071-2340-2026-2-57-73).
"""

from .types import FocalSet, MassFunction, discount_mass, validate_mass_function
from .baseline import GenerateAndTestEngine, PairwiseSetEngine, belief, plausibility
from .cp_engine import BitmaskCPEngine, OrToolsCPEngine
from .adapter import (
    BitmaskCPAdapter,
    DSAdapter,
    GenerateAndTestAdapter,
    OrToolsCPAdapter,
    PairwiseSetAdapter,
    PipelineResult,
)
from .generator import BenchmarkCase, generate_benchmark_case

__all__ = [
    "FocalSet",
    "MassFunction",
    "validate_mass_function",
    "discount_mass",
    "GenerateAndTestEngine",
    "PairwiseSetEngine",
    "belief",
    "plausibility",
    "OrToolsCPEngine",
    "BitmaskCPEngine",
    "DSAdapter",
    "PipelineResult",
    "GenerateAndTestAdapter",
    "PairwiseSetAdapter",
    "OrToolsCPAdapter",
    "BitmaskCPAdapter",
    "BenchmarkCase",
    "generate_benchmark_case",
]
