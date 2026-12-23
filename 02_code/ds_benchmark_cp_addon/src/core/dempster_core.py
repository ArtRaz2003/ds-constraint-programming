"""
Ядро теории Демпстера-Шейфера - реализация основных функций из главы 2
с интегрированными методами Constraint Programming (CP-SAT и CP-Hybrid на frozenset).
"""
import itertools
from typing import Set, Dict, List, FrozenSet, Sequence, Tuple

from .cp_dempster_core import BitmaskCPEngine, OrToolsCPEngine


class DempsterShafer:
    """Реализация основных функций теории Демпстера-Шейфера (frozenset + CP)."""

    def __init__(self, frame_of_discernment: Set[str]):
        self.frame = frame_of_discernment

    @staticmethod
    def _generate_all_subsets(elements: List[str]) -> List[FrozenSet]:
        """Генерирует все подмножества фрейма."""
        subsets = []
        for r in range(len(elements) + 1):
            for combo in itertools.combinations(elements, r):
                subsets.append(frozenset(combo))
        return subsets

    def calculate_bpa(self, data: Dict[str, int]) -> Dict[FrozenSet, float]:
        """Вычисляет BPA по формуле (2.1) из книги."""
        total = sum(data.values())
        bpa = {}

        for subset_str, count in data.items():
            elements = subset_str.strip("{}").split(",")
            subset = frozenset() if elements == [''] else frozenset(elements)
            bpa[subset] = count / total

        return bpa

    def belief(self, event: Set[str], bpa: Dict[FrozenSet, float]) -> float:
        """Функция доверия Bel(A) - формула (2.2)."""
        event_fs = frozenset(event)
        return sum(mass for subset, mass in bpa.items() if subset and subset.issubset(event_fs))

    def plausibility(self, event: Set[str], bpa: Dict[FrozenSet, float]) -> float:
        """Функция правдоподобия Pl(A) - формула (2.2)."""
        event_fs = frozenset(event)
        return sum(mass for subset, mass in bpa.items() if subset and not subset.isdisjoint(event_fs))

    def dempster_combine(self, bpa1: Dict[FrozenSet, float], bpa2: Dict[FrozenSet, float]) -> Dict[FrozenSet, float]:
        """Правило комбинирования Демпстера - раздел 2.6.1 (оригинальная реализация DSha)."""
        conflict = 0.0
        for s1, m1 in bpa1.items():
            for s2, m2 in bpa2.items():
                if s1.isdisjoint(s2):
                    conflict += m1 * m2

        if conflict == 1:
            raise ValueError("Полный конфликт между источниками!")

        combined = {}
        for s1, m1 in bpa1.items():
            for s2, m2 in bpa2.items():
                intersection = s1 & s2
                if not intersection:
                    continue
                if intersection not in combined:
                    combined[intersection] = 0.0
                combined[intersection] += m1 * m2

        z = 1 - conflict
        for key in combined:
            combined[key] /= z

        return combined

    def dempster_combine_multiple(self, *bpas: Dict[FrozenSet, float]) -> Dict[FrozenSet, float]:
        """
        Правило комбинирования Демпстера для произвольного числа источников (оригинальный DSha).
        Использует ассоциативное свойство: m12...n = ((m1 ⊕ m2) ⊕ m3) ⊕ ... ⊕ mn
        """
        if len(bpas) == 0:
            return {}
        elif len(bpas) == 1:
            return bpas[0]

        result = bpas[0]
        for bpa in bpas[1:]:
            result = self.dempster_combine(result, bpa)

        return result

    def discount(self, bpa: Dict[FrozenSet, float], alpha: float) -> Dict[FrozenSet, float]:
        """Правило дисконтирования - раздел 2.6.2."""
        discounted = {}
        for subset, mass in bpa.items():
            discounted[subset] = (1 - alpha) * mass

        omega = frozenset(self.frame)
        discounted[omega] = discounted.get(omega, 0.0) + alpha
        return discounted

    def yager_combine(self, bpa1: Dict[FrozenSet, float], bpa2: Dict[FrozenSet, float]) -> Dict[FrozenSet, float]:
        """Правило комбинирования Ягера - раздел 2.6.3 (оригинальная реализация DSha)."""
        combined = {}
        conflict = 0.0

        for s1, m1 in bpa1.items():
            for s2, m2 in bpa2.items():
                intersection = s1 & s2
                if not intersection:
                    conflict += m1 * m2
                    continue
                if intersection not in combined:
                    combined[intersection] = 0.0
                combined[intersection] += m1 * m2

        omega = frozenset(self.frame)
        combined[omega] = combined.get(omega, 0.0) + conflict
        return combined

    def yager_combine_multiple(self, *bpas: Dict[FrozenSet, float]) -> Dict[FrozenSet, float]:
        """Правило комбинирования Ягера для произвольного числа источников (оригинальный DSha)."""
        if len(bpas) == 0:
            return {}
        elif len(bpas) == 1:
            return bpas[0]

        result = bpas[0]
        for bpa in bpas[1:]:
            result = self.yager_combine(result, bpa)

        return result

    # ==================== ИНТЕГРАЦИЯ CONSTRAINT PROGRAMMING В DSha (frozenset) ====================

    @staticmethod
    def _cp_prune_and_order(
        bpas: Sequence[Dict[FrozenSet, float]],
    ) -> Tuple[FrozenSet, List[List[Tuple[FrozenSet, float]]]]:
        """Распространение ограничений (bound consistency) и сортировка fail-first прямо на frozenset.

        1. Вычисляет глобальную верхнюю границу G = ⋂_i (⋃_{A in F_i} A) за O(∑ q_i).
        2. Удаляет фокальные элементы, не пересекающиеся с G, и проецирует оставшиеся на G.
           Исходные массы сохраняются без ренормировки, поэтому итоговый конфликт
           K = 1 - sum(m_raw) остаётся математически точным.
        3. Сортирует источники по эвристике fail-first: сначала домены с меньшим числом
           фокальных элементов и меньшей средней мощностью подмножеств.
        """
        global_bound: Set = set()
        for idx, bpa in enumerate(bpas):
            src_union: Set = set()
            for fs, mass in bpa.items():
                if fs and mass > 0.0:
                    src_union.update(fs)
            if not src_union:
                return frozenset(), []
            if idx == 0:
                global_bound = src_union
            else:
                global_bound.intersection_update(src_union)
                if not global_bound:
                    return frozenset(), []

        g_fs = frozenset(global_bound)

        pruned_sources: List[List[Tuple[FrozenSet, float]]] = []
        for bpa in bpas:
            projected: Dict[FrozenSet, float] = {}
            for fs, mass in bpa.items():
                if not fs or mass <= 0.0:
                    continue
                p_fs = fs & g_fs
                if p_fs:
                    projected[p_fs] = projected.get(p_fs, 0.0) + mass
            if not projected:
                return frozenset(), []
            pruned_sources.append(list(projected.items()))

        pruned_sources.sort(key=lambda items: (len(items), sum(len(fs) for fs, _ in items) / len(items)))
        return g_fs, pruned_sources

    def dempster_combine_cp_sat(self, *bpas: Dict[FrozenSet, float]) -> Dict[FrozenSet, float]:
        """Прямое внедрение Google OR-Tools CP-SAT внутрь DSha (работает с frozenset BPA)."""
        if len(bpas) == 0:
            return {}
        if len(bpas) == 1:
            return {fs: m for fs, m in bpas[0].items() if fs and m > 0.0}

        engine = OrToolsCPEngine()
        result, _ = engine.combine(bpas, rule="dempster", universe=frozenset(self.frame))
        return result

    def yager_combine_cp_sat(self, *bpas: Dict[FrozenSet, float]) -> Dict[FrozenSet, float]:
        """Прямое внедрение Google OR-Tools CP-SAT для n-арного правила Ягера внутрь DSha."""
        if len(bpas) == 0:
            return {}
        if len(bpas) == 1:
            return {fs: m for fs, m in bpas[0].items() if fs and m > 0.0}

        engine = OrToolsCPEngine()
        result, _ = engine.combine(bpas, rule="yager", universe=frozenset(self.frame))
        return result

    def dempster_combine_cp_hybrid(
        self,
        *bpas: Dict[FrozenSet, float],
    ) -> Dict[FrozenSet, float]:
        """Гибридный DSha + CP прямо на frozenset:
        1. Глобальное распространение ограничений (bound consistency) и проекция доменов на G.
        2. Сортировка источников по эвристике fail-first (самые узкие домены первыми).
        3. Однопроходное пересечение frozenset (без двойного цикла оригинального DSha)
           с промежуточной защитой от потери точности (underflow) и финальной нормировкой.
        """
        if len(bpas) == 0:
            return {}
        if len(bpas) == 1:
            return {fs: m for fs, m in bpas[0].items() if fs and m > 0.0}

        g_fs, pruned_sources = self._cp_prune_and_order(bpas)
        if not g_fs or not pruned_sources:
            raise ValueError("Полный конфликт между источниками!")

        acc: Dict[FrozenSet, float] = dict(pruned_sources[0])
        for src_items in pruned_sources[1:]:
            nxt: Dict[FrozenSet, float] = {}
            for s1, m1 in acc.items():
                for s2, m2 in src_items:
                    inter = s1 & s2
                    if inter:
                        nxt[inter] = nxt.get(inter, 0.0) + m1 * m2
            if not nxt:
                raise ValueError("Полный конфликт между источниками!")
            # Промежуточная перенормировка при сильном затухании масс (защита от underflow)
            step_sum = sum(nxt.values())
            if step_sum < 1e-6:
                inv = 1.0 / step_sum
                nxt = {fs: val * inv for fs, val in nxt.items()}
            acc = nxt

        z = sum(acc.values())
        if z <= 1e-15:
            raise ValueError("Полный конфликт между источниками!")
        inv_z = 1.0 / z
        return {fs: val * inv_z for fs, val in acc.items()}

    def yager_combine_cp_hybrid(
        self,
        *bpas: Dict[FrozenSet, float],
        bitmask_source_threshold: int = 6,
    ) -> Dict[FrozenSet, float]:
        """Гибридный DSha + CP для n-арного правила Ягера на frozenset."""
        if len(bpas) == 0:
            return {}
        if len(bpas) == 1:
            return {fs: m for fs, m in bpas[0].items() if fs and m > 0.0}

        omega = frozenset(self.frame)
        g_fs, pruned_sources = self._cp_prune_and_order(bpas)
        if not g_fs or not pruned_sources:
            return {omega: 1.0}

        if len(pruned_sources) >= bitmask_source_threshold:
            pruned_dicts = [dict(items) for items in pruned_sources]
            result, _ = BitmaskCPEngine().combine(
                pruned_dicts, rule="yager", universe=omega
            )
            return result

        acc: Dict[FrozenSet, float] = dict(pruned_sources[0])
        for src_items in pruned_sources[1:]:
            nxt: Dict[FrozenSet, float] = {}
            for s1, m1 in acc.items():
                for s2, m2 in src_items:
                    inter = s1 & s2
                    if inter:
                        nxt[inter] = nxt.get(inter, 0.0) + m1 * m2
            if not nxt:
                return {omega: 1.0}
            acc = nxt

        conflict = max(0.0, 1.0 - sum(acc.values()))
        if conflict > 0.0:
            acc[omega] = acc.get(omega, 0.0) + conflict
        return acc
