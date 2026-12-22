# src/adapters/cp_sat_adapter.py
"""Адаптер теории Демпстера — Шейфера на базе Google OR-Tools CP-SAT.

Реализует единый контракт BaseDempsterShaferAdapter из репозитория DS-Benchmark
и поддерживает входные данные в формате DASS (JSON).
"""

from typing import Any, Dict, List, Set, Union

from .base_adapter import BaseDempsterShaferAdapter
from ..core.cp_dempster_core import (
    OrToolsCPEngine,
    belief,
    discount_mass,
    plausibility,
)


class CpSatAdapter(BaseDempsterShaferAdapter):
    """Stateless-адаптер DS-Benchmark на базе решателя Google OR-Tools CP-SAT."""

    @property
    def benchmark_name(self) -> str:
        """Возвращает идентификатор реализации в отчётах профилирования DS-Benchmark."""
        return "cp_sat"

    def __init__(self) -> None:
        # Проверяем наличие библиотеки ortools сразу при создании адаптера.
        self._ensure_backend()
        self._engine = OrToolsCPEngine()

    def _ensure_backend(self) -> None:
        """Проверяет доступность бэкенда CP-SAT."""
        if not OrToolsCPEngine.is_available():  # pragma: no cover
            raise ImportError(
                "Для работы CpSatAdapter требуется библиотека ortools: pip install ortools"
            )

    def load_from_dass(self, dass_data: Dict[str, Any]) -> Dict[str, Any]:
        """Преобразует входной словарь формата DASS во внутреннее представление адаптера.

        Строковые ключи подмножеств вида '{A,B}' преобразуются в frozenset({'A', 'B'}).
        """
        frame_elements = list(dass_data["frame_of_discernment"])
        frame = frozenset(frame_elements)

        bpas = []
        for source in dass_data["bba_sources"]:
            bpa_dict = {}
            for subset_str, mass in source["bba"].items():
                subset = self._parse_subset_str(subset_str)
                bpa_dict[subset] = float(mass)
            bpas.append(bpa_dict)

        return {
            "frame": frame,
            "frame_elements": frame_elements,
            "bpas": bpas,
            "original_dass": dass_data,
        }

    def get_frame_of_discernment(self, data: Any) -> List[str]:
        """Возвращает список элементарных гипотез фрейма различения."""
        if isinstance(data, dict) and "frame_elements" in data:
            return data["frame_elements"]
        return []

    def get_sources_count(self, data: Any) -> int:
        """Возвращает количество источников свидетельств в загруженных данных."""
        if isinstance(data, dict) and "bpas" in data:
            return len(data["bpas"])
        return 0

    def calculate_belief(self, data: Any, event: Union[str, List[str]]) -> float:
        """Вычисляет меру доверия Bel(event) для переданной функции масс."""
        bpa = self._extract_bpa_from_data(data)
        event_set = self._parse_event(event)
        return belief(bpa, event_set)

    def calculate_plausibility(self, data: Any, event: Union[str, List[str]]) -> float:
        """Вычисляет меру правдоподобия Pl(event) для переданной функции масс."""
        bpa = self._extract_bpa_from_data(data)
        event_set = self._parse_event(event)
        return plausibility(bpa, event_set)

    def combine_sources_dempster(self, data: Any) -> Dict[str, float]:
        """Объединяет все источники по правилу Демпстера через CP-движок."""
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        result, _ = self._engine.combine(bpas, rule="dempster", universe=frame)
        return self._format_bpa(result)

    def apply_discounting(self, data: Any, alpha: float) -> List[Dict[str, float]]:
        """Применяет дисконтирование Шейфера с коэффициентом alpha к каждому источнику."""
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        return [self._format_bpa(discount_mass(bpa, alpha, frame)) for bpa in bpas]

    def combine_sources_yager(self, data: Any) -> Dict[str, float]:
        """Объединяет все источники по n-арному правилу Ягера через CP-движок."""
        frame = self._extract_frame_from_data(data)
        bpas = self._extract_bpas_from_data(data)
        if not bpas:
            return {}
        result, _ = self._engine.combine(bpas, rule="yager", universe=frame)
        return self._format_bpa(result)

    # ==================== ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ====================

    def _extract_frame_from_data(self, data: Any) -> frozenset:
        """Извлекает множество гипотез фрейма различения из структуры data."""
        if isinstance(data, dict) and "frame" in data:
            return frozenset(data["frame"])
        if isinstance(data, dict):
            elements: Set[Any] = set()
            for subset in data.keys():
                if isinstance(subset, frozenset):
                    elements.update(subset)
            return frozenset(elements)
        return frozenset()

    def _extract_bpa_from_data(self, data: Any) -> Dict[frozenset, float]:
        """Извлекает одну функцию масс (первый источник или переданный словарь BPA)."""
        if isinstance(data, dict):
            if data and isinstance(next(iter(data.keys())), frozenset):
                return data
            if "bpa" in data:
                return data["bpa"]
            if "bpas" in data and data["bpas"]:
                return data["bpas"][0]
        return {}

    def _extract_bpas_from_data(self, data: Any) -> List[Dict[frozenset, float]]:
        """Извлекает список функций масс всех источников."""
        if isinstance(data, dict) and "bpas" in data:
            return data["bpas"]
        return []

    def _parse_event(self, event: Union[str, List[str]]) -> frozenset:
        """Приводит описание целевого события (строка DASS или список) к frozenset."""
        if isinstance(event, str):
            return self._parse_subset_str(event)
        if isinstance(event, list):
            return frozenset(event)
        raise TypeError(f"Неподдерживаемый тип события: {type(event)}")

    def _parse_subset_str(self, subset_str: str) -> frozenset:
        """Парсит строковую запись подмножества вида '{A,B}' или '{}' в frozenset."""
        if subset_str == "{}":
            return frozenset()
        elements = [e.strip() for e in subset_str.strip("{}").split(",")]
        if elements == [""]:
            return frozenset()
        return frozenset(elements)

    def _format_subset(self, subset: frozenset) -> str:
        """Форматирует frozenset в каноническую DASS-строку с отсортированными элементами."""
        if not subset:
            return "{}"
        return "{" + ",".join(sorted(str(x) for x in subset)) + "}"

    def _format_bpa(self, bpa: Dict[frozenset, float]) -> Dict[str, float]:
        """Форматирует итоговую функцию масс в словарь DASS с округлением до 10 знаков."""
        return {self._format_subset(subset): round(mass, 10) for subset, mass in bpa.items()}
