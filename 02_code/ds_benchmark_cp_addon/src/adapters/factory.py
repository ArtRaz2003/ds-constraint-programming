# src/adapters/factory.py
"""Реестр и фабрика адаптеров DS-Benchmark (расширенная CP-адаптерами и DSha+CP)."""

from typing import Dict, List, Type

from .base_adapter import BaseDempsterShaferAdapter
from .cp_bitmask_adapter import CpBitmaskAdapter
from .cp_sat_adapter import CpSatAdapter
from .dsha_cp_adapter import DShaCpHybridAdapter, DShaCpSatAdapter
from .dstpy_adapter import DstPyAdapter
from .dstz_adapter import DstzAdapter
from .our_adapter import OurImplementationAdapter
from .pyds_adapter import PyDempsterShaferAdapter


# Основной реестр реализаций, доступных в бенчмарке по каноническому имени.
ADAPTER_REGISTRY: Dict[str, Type[BaseDempsterShaferAdapter]] = {
    "our": OurImplementationAdapter,
    "dst_py": DstPyAdapter,
    "dstz": DstzAdapter,
    "pyds": PyDempsterShaferAdapter,
    "cp_sat": CpSatAdapter,                  # Constraint Programming на Google OR-Tools CP-SAT
    "cp_bitmask": CpBitmaskAdapter,          # Constraint Propagation на битовых масках
    "dsha_cp_sat": DShaCpSatAdapter,         # DSha (frozenset) со встроенным CP-SAT
    "dsha_cp_hybrid": DShaCpHybridAdapter,   # DSha (frozenset) с CP-префильтрацией и адаптивным движком
}

# Удобные псевдонимы для запуска из командной строки.
ALIASES: Dict[str, str] = {
    "ourimplementation": "our",
    "pydempstershafer": "pyds",
    "py_dempster_shafer": "pyds",
    "dstpy": "dst_py",
    "ortools": "cp_sat",
    "cpsat": "cp_sat",
    "bitmask": "cp_bitmask",
    "cpbitmask": "cp_bitmask",
    "dshacpsat": "dsha_cp_sat",
    "dshacphybrid": "dsha_cp_hybrid",
    "dsha_cp": "dsha_cp_hybrid",
}


def create_adapter(name: str) -> BaseDempsterShaferAdapter:
    """Создаёт экземпляр адаптера по имени или псевдониму."""
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    if key not in ADAPTER_REGISTRY:
        supported = ", ".join(sorted(ADAPTER_REGISTRY))
        raise ValueError(f"Неподдерживаемый адаптер: {name}. Доступны: {supported}")
    return ADAPTER_REGISTRY[key]()


def list_adapters() -> List[str]:
    """Возвращает отсортированный список всех поддерживаемых имён и псевдонимов адаптеров."""
    return sorted(set(ADAPTER_REGISTRY.keys()) | set(ALIASES.keys()))
