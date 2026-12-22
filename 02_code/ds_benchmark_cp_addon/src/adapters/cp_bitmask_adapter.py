# src/adapters/cp_bitmask_adapter.py
"""Адаптер теории Демпстера — Шейфера на базе битового распространения ограничений.

Наследует логику разбора и форматирования DASS от CpSatAdapter, но подменяет
вычислительное ядро на BitmaskCPEngine (чистый Python, без OR-Tools).
"""

from typing import Any, Dict

from .cp_sat_adapter import CpSatAdapter
from ..core.cp_dempster_core import BitmaskCPEngine


class CpBitmaskAdapter(CpSatAdapter):
    """Stateless-адаптер DS-Benchmark на базе Bitmask Constraint Propagation."""

    @property
    def benchmark_name(self) -> str:
        """Возвращает идентификатор реализации в отчётах профилирования DS-Benchmark."""
        return "cp_bitmask"

    def __init__(self) -> None:
        self._ensure_backend()
        # Используем специализированный битовый CP-движок вместо OR-Tools CP-SAT.
        self._engine = BitmaskCPEngine()  # type: ignore[assignment]

    def _ensure_backend(self) -> None:
        """Бэкенд работает на чистом Python без внешних зависимостей — доступен всегда."""
        pass

    def combine_sources_dempster(self, data: Any) -> Dict[str, float]:
        """Объединяет все источники по правилу Демпстера через BitmaskCPEngine."""
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        result, _ = self._engine.combine(bpas, rule="dempster", universe=frame)
        return self._format_bpa(result)

    def combine_sources_yager(self, data: Any) -> Dict[str, float]:
        """Объединяет все источники по n-арному правилу Ягера через BitmaskCPEngine."""
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        result, _ = self._engine.combine(bpas, rule="yager", universe=frame)
        return self._format_bpa(result)
