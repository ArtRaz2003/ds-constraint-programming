# src/adapters/dsha_cp_adapter.py
"""Адаптеры DS-Benchmark для DSha (frozenset) со встроенным Constraint Programming.

Предоставляет две реализации поверх класса DempsterShafer из src/core/dempster_core.py:
- DShaCpSatAdapter ('dsha_cp_sat'): прямое внедрение OR-Tools CP-SAT внутрь DSha.
- DShaCpHybridAdapter ('dsha_cp_hybrid'): CP-фильтрация доменов на frozenset + fail-first
  + однопроходное пересечение / битовый CP-движок для многоисточниковых задач.
"""

from typing import Any, Dict

from ..core.cp_dempster_core import OrToolsCPEngine
from ..core.dempster_core import DempsterShafer
from .our_adapter import OurImplementationAdapter


class DShaCpSatAdapter(OurImplementationAdapter):
    """Адаптер DSha (frozenset) со встроенным решателем OR-Tools CP-SAT."""

    @property
    def benchmark_name(self) -> str:
        return "dsha_cp_sat"

    def _ensure_backend(self) -> None:
        super()._ensure_backend()
        if not OrToolsCPEngine.is_available():
            raise ImportError("Библиотека ortools не установлена. Выполните: pip install ortools")

    def combine_sources_dempster(self, data: Any) -> Dict[str, float]:
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        ds = DempsterShafer(frame)
        result = ds.dempster_combine_cp_sat(*bpas)
        return self._format_bpa(result)

    def combine_sources_yager(self, data: Any) -> Dict[str, float]:
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        ds = DempsterShafer(frame)
        result = ds.yager_combine_cp_sat(*bpas)
        return self._format_bpa(result)


class DShaCpHybridAdapter(OurImplementationAdapter):
    """Гибридный адаптер DSha (frozenset) с CP-префильтрацией доменов и адаптивным движком."""

    @property
    def benchmark_name(self) -> str:
        return "dsha_cp_hybrid"

    def combine_sources_dempster(self, data: Any) -> Dict[str, float]:
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        ds = DempsterShafer(frame)
        result = ds.dempster_combine_cp_hybrid(*bpas)
        return self._format_bpa(result)

    def combine_sources_yager(self, data: Any) -> Dict[str, float]:
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        ds = DempsterShafer(frame)
        result = ds.yager_combine_cp_hybrid(*bpas)
        return self._format_bpa(result)
