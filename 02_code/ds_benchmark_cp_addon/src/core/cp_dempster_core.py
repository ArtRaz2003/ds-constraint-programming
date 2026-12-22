"""Ядро Constraint Programming для теории Демпстера — Шейфера (интеграция в DS-Benchmark).

Реализует два взаимозаменяемых движка в парадигме «ограничение перед генерацией»
(constrain-and-generate) вместо наивного перебора (generate-and-test):
1. OrToolsCPEngine — универсальный решатель программирования в ограничениях (Google OR-Tools CP-SAT).
2. BitmaskCPEngine — специализированное распространение ограничений на конечных множествах
   с представлением фокальных элементов в виде целых битовых масок.

Научная основа:
- A. Kaltsounidis, I. Karali (IPMU 2020), "Dempster-Shafer Theory: How Constraint Programming Can Help".
- В. А. Пархоменко, Ф. А. Новиков, Е. С. Плеханов (КИО, № 2, 2026),
  «Теория Демпстера — Шейфера: разработка новой программной реализации и создание бенчмарка».
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, FrozenSet, Hashable, Iterable, List, Sequence, Tuple

# OR-Tools — опциональная зависимость: требуется только для OrToolsCPEngine.
# BitmaskCPEngine работает на чистом Python без сторонних библиотек.
try:
    from ortools.sat.python import cp_model
except ImportError:  # pragma: no cover
    cp_model = None  # type: ignore[assignment]

# Фокальный элемент — неизменяемое подмножество фрейма различения Theta (U).
FocalSet = FrozenSet[Hashable]
# Функция масс (BPA / BBA): отображение непустых подмножеств в вероятностные массы [0, 1].
MassFunction = Dict[FocalSet, float]


@dataclass
class CombinationStats:
    """Телеметрия процесса комбинирования свидетельств (для профилирования и отладки).

    Атрибуты:
        evaluated_combinations: число рассмотренных узлов / решений при поиске.
        non_empty_intersections: число комбинаций с непустым пересечением.
        conflict_k: коэффициент конфликта K = sum_{intersection == empty} prod m_i(A_i).
    """

    evaluated_combinations: int = 0
    non_empty_intersections: int = 0
    conflict_k: float = 0.0


def belief(mass: MassFunction, target: FocalSet) -> float:
    """Вычисляет меру доверия (Belief): Bel(A) = sum_{B subseteq A, B != empty} m(B)."""
    if not target:
        return 0.0
    # Суммируем массы всех непустых фокальных элементов B, целиком входящих в A.
    return sum(v for b, v in mass.items() if b and b.issubset(target))


def plausibility(mass: MassFunction, target: FocalSet) -> float:
    """Вычисляет меру правдоподобия (Plausibility): Pl(A) = sum_{B cap A != empty} m(B)."""
    if not target:
        return 0.0
    # Суммируем массы всех непустых фокальных элементов B, имеющих непустое пересечение с A.
    return sum(v for b, v in mass.items() if b and not b.isdisjoint(target))


def discount_mass(
    mass: MassFunction,
    alpha: float,
    universe: FocalSet,
) -> MassFunction:
    """Применяет операцию дисконтирования Шейфера с коэффициентом alpha в [0, 1].

    Используется стандартная конвенция Шейфера / DS-Benchmark:
      - alpha = 0 — источник абсолютно надёжен (массы не меняются);
      - alpha = 1 — полная потеря доверия (вся масса переходит в фрейм U).

    Формулы:
      m^alpha(A) = (1 - alpha) * m(A)               для A != U
      m^alpha(U) = alpha + (1 - alpha) * m(U)       для A == U
    """
    if not (0.0 <= alpha <= 1.0):
        raise ValueError(f"Коэффициент дисконтирования alpha должен быть в [0, 1], получено {alpha}.")

    # Вес сохранения исходных масс: при alpha = 0 возвращаем очищенную копию.
    weight = 1.0 - alpha
    if alpha == 0.0:
        return {fs: v for fs, v in mass.items() if v > 0.0}

    discounted: MassFunction = {}
    for fs, val in mass.items():
        if val <= 0.0:
            continue
        scaled = weight * val
        if scaled > 0.0:
            discounted[fs] = discounted.get(fs, 0.0) + scaled

    # Остаток массы alpha переносим на полное множество гипотез (незнание).
    if alpha > 0.0:
        discounted[universe] = discounted.get(universe, 0.0) + alpha

    return discounted


def _build_universe_index(
    mass_functions: Sequence[MassFunction],
    universe: Iterable[Hashable] | None = None,
) -> Tuple[Tuple[Hashable, ...], Dict[Hashable, int]]:
    """Строит детерминированную нумерацию элементов фрейма различения Theta.

    Возвращает кортеж упорядоченных гипотез и словарь {гипотеза -> индекс бита}.
    """
    elements = set(universe) if universe is not None else set()
    # На случай если в массах встретились гипотезы, не перечисленные явно в universe.
    for m in mass_functions:
        for fs in m:
            elements.update(fs)
    try:
        ordered = tuple(sorted(elements))  # type: ignore[type-var]
    except TypeError:
        # Защита для разнотипных ключей гипотез (например, int и str одновременно).
        ordered = tuple(sorted(elements, key=str))
    return ordered, {e: idx for idx, e in enumerate(ordered)}


def _finalize_rule(
    raw_masses: Dict[FocalSet, float],
    conflict_k: float,
    rule: str,
    universe: FocalSet,
) -> MassFunction:
    """Завершает комбинирование, применяя выбранную стратегию обработки конфликта K.

    - rule == 'dempster': нормировка на (1 - K); при K = 1 возникает ValueError.
    - rule == 'yager': нормировка не выполняется, масса конфликта K добавляется к фрейму U.
    """
    if rule == "dempster":
        denom = 1.0 - conflict_k
        # Полный конфликт (K = 1): правило Демпстера математически не определено.
        if denom <= 1e-15:
            raise ValueError("Total conflict (K = 1): Dempster combination is undefined.")
        return {fs: val / denom for fs, val in raw_masses.items() if val > 0.0}

    if rule == "yager":
        # По правилу Ягера конфликтная масса K переносится на всё множество гипотез U.
        result = {fs: val for fs, val in raw_masses.items() if val > 0.0}
        if conflict_k > 0.0:
            result[universe] = result.get(universe, 0.0) + conflict_k
        return result

    raise ValueError(f"Неподдерживаемое правило комбинирования: {rule!r}. Ожидалось 'dempster' или 'yager'.")


class _JointMassCallback(cp_model.CpSolverSolutionCallback if cp_model else object):
    """Обработчик решений CP-SAT: накапливает массы только для непустых пересечений.

    Вызывается решателем OR-Tools каждый раз, когда найдена допустимая комбинация
    фокальных элементов (A_1, ..., A_n), удовлетворяющая ограничению intersection != empty.
    """

    def __init__(
        self,
        choice_vars: List[List[object]],
        y_vars: Dict[int, object],
        focal_masses: List[List[float]],
        universe_ordered: Tuple[Hashable, ...],
    ) -> None:
        super().__init__()
        self._choice_vars = choice_vars
        self._y_vars = y_vars
        self._focal_masses = focal_masses
        self._universe_ordered = universe_ordered
        self.raw_masses: Dict[FocalSet, float] = {}
        self.non_empty_sum: float = 0.0
        self.solution_count: int = 0

    def on_solution_callback(self) -> None:
        """Считывает выбранные фокальные элементы и обновляет суммарную массу их пересечения."""
        self.solution_count += 1
        prod_mass = 1.0
        # В каждом источнике i ровно одна булева переменная b_{i,j} равна 1 (AddExactlyOne).
        for i, row in enumerate(self._choice_vars):
            for j, var in enumerate(row):
                if self.Value(var) == 1:
                    prod_mass *= self._focal_masses[i][j]
                    break
        # Восстанавливаем множество-пересечение по активным индикаторам y_u == 1.
        inter = frozenset(
            self._universe_ordered[u_idx]
            for u_idx, y_var in self._y_vars.items()
            if self.Value(y_var) == 1
        )
        self.raw_masses[inter] = self.raw_masses.get(inter, 0.0) + prod_mass
        self.non_empty_sum += prod_mass


class OrToolsCPEngine:
    """Движок Constraint Programming на базе Google OR-Tools CP-SAT.

    Формальная CSP-модель для n источников свидетельств:
      - Булевы переменные выбора b_{i,j} in {0, 1}: выбран ли j-й фокальный элемент i-го источника.
      - Ограничение выбора: sum_j b_{i,j} == 1 для каждого источника i (AddExactlyOne).
      - Булевы переменные пересечения y_u in {0, 1}: принадлежит ли гипотеза u пересечению.
      - Связь y_u = AND_{i=1..n} (sum_{j: u in A_{i,j}} b_{i,j}) линеаризуется неравенствами:
            y_u <= s_{i,u}   для всех i
            y_u >= sum_i s_{i,u} - (n - 1)
      - Ограничение непустоты: sum_u y_u >= 1.

    Решатель перечисляет только решения с непустым пересечением, отсекая конфликтные ветви
    на этапе распространения ограничений; конфликт вычисляется как K = 1 - sum_{B != empty} m_raw(B).
    """

    @staticmethod
    def is_available() -> bool:
        """Проверяет, установлена ли библиотека Google OR-Tools."""
        return cp_model is not None

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str = "dempster",
        universe: FocalSet | None = None,
    ) -> Tuple[MassFunction, CombinationStats]:
        """Комбинирует последовательность функций масс с помощью CP-SAT."""
        if cp_model is None:
            raise ImportError("Библиотека ortools не установлена. Выполните: pip install ortools")
        if not mass_functions:
            return {}, CombinationStats()
        if len(mass_functions) == 1:
            # Для одного источника комбинирование тривиально: оставляем непустые положительные массы.
            single = {fs: v for fs, v in mass_functions[0].items() if fs and v > 0.0}
            return single, CombinationStats(len(single), len(single), 0.0)

        universe_ordered, elem_to_idx = _build_universe_index(mass_functions, universe)
        full_universe = frozenset(universe_ordered)
        n = len(mass_functions)

        model = cp_model.CpModel()
        choice_vars: List[List[cp_model.IntVar]] = []
        focal_sets_idx: List[List[set[int]]] = []
        focal_masses: List[List[float]] = []

        # Шаг 1. Заводим переменные выбора фокального элемента для каждого источника.
        for i, m in enumerate(mass_functions):
            items = [(fs, v) for fs, v in m.items() if fs and v > 0.0]
            if not items:
                # Если источник не содержит ни одного непустого фокального элемента, конфликт K = 1.
                result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
                return result, CombinationStats(0, 0, 1.0)
            row_vars, row_sets, row_masses = [], [], []
            for j, (fs, v) in enumerate(items):
                row_vars.append(model.NewBoolVar(f"b_{i}_{j}"))
                row_sets.append({elem_to_idx[e] for e in fs})
                row_masses.append(v)
            # Ровно один фокальный элемент должен быть выбран у каждого источника.
            model.AddExactlyOne(row_vars)
            choice_vars.append(row_vars)
            focal_sets_idx.append(row_sets)
            focal_masses.append(row_masses)

        # Шаг 2. Предварительная фильтрация гипотез: гипотеза u может попасть в пересечение
        # только если она встречается хотя бы в одном фокальном элементе каждого источника.
        possible_u: List[int] = []
        support_by_u: Dict[int, List[List[cp_model.IntVar]]] = {}
        for u_idx in range(len(universe_ordered)):
            per_source = []
            feasible = True
            for i in range(n):
                sup = [
                    choice_vars[i][j]
                    for j, s in enumerate(focal_sets_idx[i])
                    if u_idx in s
                ]
                if not sup:
                    feasible = False
                    break
                per_source.append(sup)
            if feasible:
                possible_u.append(u_idx)
                support_by_u[u_idx] = per_source

        # Если ни одна гипотеза не поддержана всеми источниками — немедленный полный конфликт (K = 1).
        if not possible_u:
            result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
            return result, CombinationStats(0, 0, 1.0)

        # Шаг 3. Линеаризация пересечения y_u = AND_i (sum_{j: u in A_{i,j}} b_{i,j}).
        y_vars: Dict[int, cp_model.IntVar] = {}
        for u_idx in possible_u:
            y_u = model.NewBoolVar(f"y_{u_idx}")
            y_vars[u_idx] = y_u
            source_sums = [sum(v_list) for v_list in support_by_u[u_idx]]
            for s_expr in source_sums:
                model.Add(y_u <= s_expr)
            model.Add(y_u >= sum(source_sums) - (n - 1))

        # Шаг 4. Ключевое ограничение CP: пересечение обязано быть непустым.
        model.Add(sum(y_vars.values()) >= 1)

        # Шаг 5. Перечисление всех допустимых решений в детерминированном однопоточном режиме.
        solver = cp_model.CpSolver()
        solver.parameters.enumerate_all_solutions = True
        solver.parameters.num_search_workers = 1
        cb = _JointMassCallback(choice_vars, y_vars, focal_masses, universe_ordered)
        solver.Solve(model, cb)

        # Шаг 6. Вычисление конфликта и финальная нормировка (Демпстер) или перенос на U (Ягер).
        conflict_k = max(0.0, 1.0 - cb.non_empty_sum)
        result = _finalize_rule(cb.raw_masses, conflict_k, rule=rule, universe=full_universe)
        return result, CombinationStats(cb.solution_count, cb.solution_count, conflict_k)


class BitmaskCPEngine:
    """Специализированный движок распространения ограничений на битовых масках.

    Устраняет накладные расходы универсального CP-SAT решателя, сохраняя идею
    constrain-and-generate:
      1. Каждое подмножество гипотез кодируется целым числом (битовой маской).
      2. Вычисляется глобальная верхняя граница global_bound = AND_i (OR_j mask_{i,j}).
         Элементы, не входящие в global_bound, гарантированно не попадут в пересечение.
      3. Источники сортируются по эвристике fail-first (сначала самые «узкие» домены).
      4. Предвычисляются суффиксные границы suffix_bound[d] для мгновенного отсечения
         бесперспективных ветвей DFS за O(1) через побитовое И.
    """

    @staticmethod
    def _mask_to_frozenset(mask: int, universe_ordered: Tuple[Hashable, ...]) -> FocalSet:
        """Декодирует битовую маску обратно в frozenset гипотез."""
        elems = []
        idx = 0
        while mask:
            if mask & 1:
                elems.append(universe_ordered[idx])
            mask >>= 1
            idx += 1
        return frozenset(elems)

    def combine(
        self,
        mass_functions: Sequence[MassFunction],
        rule: str = "dempster",
        universe: FocalSet | None = None,
    ) -> Tuple[MassFunction, CombinationStats]:
        """Комбинирует функции масс с помощью битового распространения ограничений."""
        if not mass_functions:
            return {}, CombinationStats()
        if len(mass_functions) == 1:
            single = {fs: v for fs, v in mass_functions[0].items() if fs and v > 0.0}
            return single, CombinationStats(len(single), len(single), 0.0)

        universe_ordered, elem_to_idx = _build_universe_index(mass_functions, universe)
        full_universe = frozenset(universe_ordered)

        # Шаг 1. Кодируем каждый непустой фокальный элемент в целую битовую маску.
        encoded: List[List[Tuple[int, float]]] = []
        for m in mass_functions:
            row = []
            for fs, v in m.items():
                if fs and v > 0.0:
                    mask = 0
                    for e in fs:
                        mask |= 1 << elem_to_idx[e]
                    row.append((mask, v))
            if not row:
                result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
                return result, CombinationStats(0, 0, 1.0)
            encoded.append(row)

        # Шаг 2. Глобальное распространение ограничений (bound consistency):
        # пересечение объединений всех источников даёт максимальное возможное пересечение.
        global_bound = (1 << len(universe_ordered)) - 1
        for row in encoded:
            u_mask = 0
            for mask, _ in row:
                u_mask |= mask
            global_bound &= u_mask

        # Если глобальная граница пуста — ни одна комбинация не даст непустого пересечения.
        if global_bound == 0:
            result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
            return result, CombinationStats(0, 0, 1.0)

        # Шаг 3. Сужение доменов: отбрасываем фокальные элементы, не пересекающиеся с global_bound.
        filtered: List[List[Tuple[int, float]]] = []
        for row in encoded:
            f_row = [(mask & global_bound, v) for mask, v in row if (mask & global_bound) != 0]
            if not f_row:
                result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
                return result, CombinationStats(0, 0, 1.0)
            filtered.append(f_row)

        # Шаг 4. Эвристика fail-first: сначала ветвимся по источникам с наименьшим числом
        # фокальных элементов и наименьшей средней мощностью множеств.
        filtered.sort(key=lambda r: (len(r), sum(m.bit_count() for m, _ in r) / len(r)))
        n = len(filtered)

        # Шаг 5. Суффиксные маски: suffix_bound[d] — верхняя граница пересечения источников [d..n-1].
        suffix_bound = [0] * (n + 1)
        suffix_bound[n] = global_bound
        for i in range(n - 1, -1, -1):
            u_mask = 0
            for mask, _ in filtered[i]:
                u_mask |= mask
            suffix_bound[i] = suffix_bound[i + 1] & u_mask

        raw_mask_masses: Dict[int, float] = {}
        nodes_visited = 0
        leaf_solutions = 0

        # Шаг 6. Поиск в глубину с мгновенным отсечением по суффиксной границе (forward checking).
        def dfs(depth: int, cur_mask: int, cur_prod: float) -> None:
            nonlocal nodes_visited, leaf_solutions
            if depth == n:
                leaf_solutions += 1
                raw_mask_masses[cur_mask] = raw_mask_masses.get(cur_mask, 0.0) + cur_prod
                return
            next_bound = suffix_bound[depth + 1]
            for f_mask, f_val in filtered[depth]:
                nodes_visited += 1
                nxt = cur_mask & f_mask
                # Если пересечение с будущими источниками гарантированно пусто — ветвь отсекается.
                if nxt & next_bound:
                    dfs(depth + 1, nxt, cur_prod * f_val)

        dfs(0, global_bound, 1.0)

        # Шаг 7. Декодирование итоговых масок в frozenset и финализация правила комбинирования.
        non_empty_sum = sum(raw_mask_masses.values())
        conflict_k = max(0.0, 1.0 - non_empty_sum)
        raw_masses = {
            self._mask_to_frozenset(mask, universe_ordered): val
            for mask, val in raw_mask_masses.items()
        }
        result = _finalize_rule(raw_masses, conflict_k, rule=rule, universe=full_universe)
        return result, CombinationStats(nodes_visited, leaf_solutions, conflict_k)
