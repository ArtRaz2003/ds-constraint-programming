"""Constraint Programming engines for Dempster-Shafer Theory.

Provides two CP implementations of the constrain-and-generate paradigm:
1. OrToolsCPEngine: General-purpose Constraint Programming using Google OR-Tools CP-SAT.
   Models focal element selection and set intersections via Boolean constraints and
   enumerates only valid (non-empty / target-constrained) combinations.
2. BitmaskCPEngine: Specialized finite-set constraint propagation engine using integer
   bitmasks, domain filtering, and fail-fast search to eliminate both empty intersections
   and Python set/frozenset overhead (addressing Parkhomenko et al., 2026 bottleneck).
"""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

from ortools.sat.python import cp_model

from .baseline import CombinationStats, _finalize_rule
from .types import FocalSet, MassFunction, build_universe_index


class _JointMassSolutionCallback(cp_model.CpSolverSolutionCallback):
    """Collects valid non-empty focal combinations from CP-SAT."""

    def __init__(
        self,
        choice_vars: List[List[cp_model.IntVar]],
        y_vars: Dict[int, cp_model.IntVar],
        focal_masses: List[List[float]],
        universe_ordered: Tuple[object, ...],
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
        self.solution_count += 1
        prod_mass = 1.0
        for i, row in enumerate(self._choice_vars):
            for j, var in enumerate(row):
                if self.Value(var) == 1:
                    prod_mass *= self._focal_masses[i][j]
                    break

        inter_elems = [
            self._universe_ordered[u_idx]
            for u_idx, y_var in self._y_vars.items()
            if self.Value(y_var) == 1
        ]
        fs = frozenset(inter_elems)
        self.raw_masses[fs] = self.raw_masses.get(fs, 0.0) + prod_mass
        self.non_empty_sum += prod_mass


class _TargetQuerySolutionCallback(cp_model.CpSolverSolutionCallback):
    """Accumulates mass sum for direct Bel(A) or Pl(A) queries."""

    def __init__(
        self,
        choice_vars: List[List[cp_model.IntVar]],
        focal_masses: List[List[float]],
    ) -> None:
        super().__init__()
        self._choice_vars = choice_vars
        self._focal_masses = focal_masses
        self.mass_sum: float = 0.0
        self.solution_count: int = 0

    def on_solution_callback(self) -> None:
        self.solution_count += 1
        prod_mass = 1.0
        for i, row in enumerate(self._choice_vars):
            for j, var in enumerate(row):
                if self.Value(var) == 1:
                    prod_mass *= self._focal_masses[i][j]
                    break
        self.mass_sum += prod_mass


class OrToolsCPEngine:
    """Constraint Programming engine powered by Google OR-Tools CP-SAT."""

    def _build_model(
        self,
        mass_functions: Sequence[MassFunction],
        universe: FocalSet | None = None,
        subset_target: FocalSet | None = None,
        intersect_target: FocalSet | None = None,
    ) -> Tuple[
        cp_model.CpModel,
        List[List[cp_model.IntVar]],
        Dict[int, cp_model.IntVar],
        List[List[float]],
        Tuple[object, ...],
        FocalSet,
        bool,
    ]:
        """Build CP-SAT model encoding focal selection and exact intersection constraints."""
        universe_ordered, elem_to_idx = build_universe_index(mass_functions, universe)
        full_universe = frozenset(universe_ordered)
        n = len(mass_functions)

        model = cp_model.CpModel()
        choice_vars: List[List[cp_model.IntVar]] = []
        focal_sets_idx: List[List[set[int]]] = []
        focal_masses: List[List[float]] = []

        for i, m in enumerate(mass_functions):
            items = [(fs, v) for fs, v in m.items() if fs and v > 0.0]
            row_vars: List[cp_model.IntVar] = []
            row_sets: List[set[int]] = []
            row_masses: List[float] = []
            for j, (fs, v) in enumerate(items):
                row_vars.append(model.NewBoolVar(f"b_{i}_{j}"))
                row_sets.append({elem_to_idx[e] for e in fs})
                row_masses.append(v)
            model.AddExactlyOne(row_vars)
            choice_vars.append(row_vars)
            focal_sets_idx.append(row_sets)
            focal_masses.append(row_masses)

        # Determine which universe elements can possibly appear in an intersection
        # (element u must be present in at least one focal set of EVERY mass function)
        possible_u: List[int] = []
        support_by_u: Dict[int, List[List[cp_model.IntVar]]] = {}
        for u_idx in range(len(universe_ordered)):
            per_source: List[List[cp_model.IntVar]] = []
            feasible = True
            for i in range(n):
                supporting = [
                    choice_vars[i][j]
                    for j, s in enumerate(focal_sets_idx[i])
                    if u_idx in s
                ]
                if not supporting:
                    feasible = False
                    break
                per_source.append(supporting)
            if feasible:
                possible_u.append(u_idx)
                support_by_u[u_idx] = per_source

        if not possible_u:
            return model, choice_vars, {}, focal_masses, universe_ordered, full_universe, False

        y_vars: Dict[int, cp_model.IntVar] = {}
        for u_idx in possible_u:
            y_u = model.NewBoolVar(f"y_{u_idx}")
            y_vars[u_idx] = y_u
            per_source = support_by_u[u_idx]
            # y_u <= sum(b_{i,j} for j containing u) for each source i
            source_sums = [sum(vars_i) for vars_i in per_source]
            for s_expr in source_sums:
                model.Add(y_u <= s_expr)
            # y_u >= sum_i(source_sums[i]) - (n - 1) ensures exact equivalence:
            # y_u == 1 iff every source selects a focal set containing u
            model.Add(y_u >= sum(source_sums) - (n - 1))

        if subset_target is not None:
            # Bel(A): intersection must be non-empty AND subset of A
            target_idx = {elem_to_idx[e] for e in subset_target if e in elem_to_idx}
            in_target_y = [y_vars[u] for u in possible_u if u in target_idx]
            if not in_target_y:
                return model, choice_vars, y_vars, focal_masses, universe_ordered, full_universe, False
            for u in possible_u:
                if u not in target_idx:
                    model.Add(y_vars[u] == 0)
            model.Add(sum(in_target_y) >= 1)
        elif intersect_target is not None:
            # Pl(A): intersection must intersect A (implies non-empty)
            target_idx = {elem_to_idx[e] for e in intersect_target if e in elem_to_idx}
            in_target_y = [y_vars[u] for u in possible_u if u in target_idx]
            if not in_target_y:
                return model, choice_vars, y_vars, focal_masses, universe_ordered, full_universe, False
            model.Add(sum(in_target_y) >= 1)
        else:
            # Joint mass: intersection must be non-empty
            model.Add(sum(y_vars.values()) >= 1)

        return model, choice_vars, y_vars, focal_masses, universe_ordered, full_universe, True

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

        model, choice_vars, y_vars, focal_masses, universe_ordered, full_universe, feasible = (
            self._build_model(mass_functions, universe=universe)
        )

        if not feasible:
            result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
            return result, CombinationStats(
                evaluated_combinations=0,
                non_empty_intersections=0,
                conflict_k=1.0,
            )

        solver = cp_model.CpSolver()
        solver.parameters.enumerate_all_solutions = True
        solver.parameters.num_search_workers = 1  # required for enumerate_all_solutions

        callback = _JointMassSolutionCallback(
            choice_vars=choice_vars,
            y_vars=y_vars,
            focal_masses=focal_masses,
            universe_ordered=universe_ordered,
        )
        solver.Solve(model, callback)

        conflict_k = max(0.0, 1.0 - callback.non_empty_sum)
        result = _finalize_rule(callback.raw_masses, conflict_k, rule=rule, universe=full_universe)
        return result, CombinationStats(
            evaluated_combinations=callback.solution_count,
            non_empty_intersections=callback.solution_count,
            conflict_k=conflict_k,
        )

    def direct_belief(
        self,
        mass_functions: Sequence[MassFunction],
        target: FocalSet,
        conflict_k: float = 0.0,
        universe: FocalSet | None = None,
    ) -> Tuple[float, CombinationStats]:
        """Compute Bel(target) directly with CP constraints without enumerating unrelated sets."""
        denom = 1.0 - conflict_k
        if denom <= 1e-15:
            raise ValueError("Total conflict (K = 1): belief is undefined.")
        if not target:
            return 0.0, CombinationStats(0, 0, conflict_k)

        model, choice_vars, _, focal_masses, _, _, feasible = self._build_model(
            mass_functions, universe=universe, subset_target=target
        )
        if not feasible:
            return 0.0, CombinationStats(0, 0, conflict_k)

        solver = cp_model.CpSolver()
        solver.parameters.enumerate_all_solutions = True
        solver.parameters.num_search_workers = 1
        callback = _TargetQuerySolutionCallback(choice_vars, focal_masses)
        solver.Solve(model, callback)
        return callback.mass_sum / denom, CombinationStats(
            evaluated_combinations=callback.solution_count,
            non_empty_intersections=callback.solution_count,
            conflict_k=conflict_k,
        )

    def direct_plausibility(
        self,
        mass_functions: Sequence[MassFunction],
        target: FocalSet,
        conflict_k: float = 0.0,
        universe: FocalSet | None = None,
    ) -> Tuple[float, CombinationStats]:
        """Compute Pl(target) directly with CP constraints."""
        denom = 1.0 - conflict_k
        if denom <= 1e-15:
            raise ValueError("Total conflict (K = 1): plausibility is undefined.")
        if not target:
            return 0.0, CombinationStats(0, 0, conflict_k)

        model, choice_vars, _, focal_masses, _, _, feasible = self._build_model(
            mass_functions, universe=universe, intersect_target=target
        )
        if not feasible:
            return 0.0, CombinationStats(0, 0, conflict_k)

        solver = cp_model.CpSolver()
        solver.parameters.enumerate_all_solutions = True
        solver.parameters.num_search_workers = 1
        callback = _TargetQuerySolutionCallback(choice_vars, focal_masses)
        solver.Solve(model, callback)
        return callback.mass_sum / denom, CombinationStats(
            evaluated_combinations=callback.solution_count,
            non_empty_intersections=callback.solution_count,
            conflict_k=conflict_k,
        )


class BitmaskCPEngine:
    """Specialized Constraint Propagation engine using integer bitmasks.

    Combines the constrain-and-generate principle of Kaltsounidis & Karali (2020)
    with bitmask set encoding to eliminate Python frozenset overhead identified
    in Parkhomenko et al. (2026):
    - Each focal element is encoded as an int bitmask.
    - Domain propagation computes suffix unions (upper bounds on remaining sources)
      and orders sources by minimum domain size / tightest union (fail-first heuristic).
    - Any branch where `current_intersection & suffix_union[depth] == 0` is pruned immediately.
    """

    @staticmethod
    def _mask_to_frozenset(mask: int, universe_ordered: Tuple[object, ...]) -> FocalSet:
        elems = []
        idx = 0
        while mask:
            if mask & 1:
                elems.append(universe_ordered[idx])
            mask >>= 1
            idx += 1
        return frozenset(elems)

    def _encode_sources(
        self,
        mass_functions: Sequence[MassFunction],
        universe: FocalSet | None = None,
    ) -> Tuple[List[List[Tuple[int, float]]], Tuple[object, ...], Dict[object, int], FocalSet]:
        universe_ordered, elem_to_idx = build_universe_index(mass_functions, universe)
        full_universe = frozenset(universe_ordered)

        encoded: List[List[Tuple[int, float]]] = []
        for m in mass_functions:
            row: List[Tuple[int, float]] = []
            for fs, v in m.items():
                if fs and v > 0.0:
                    mask = 0
                    for e in fs:
                        mask |= 1 << elem_to_idx[e]
                    row.append((mask, v))
            encoded.append(row)
        return encoded, universe_ordered, elem_to_idx, full_universe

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

        encoded, universe_ordered, _, full_universe = self._encode_sources(
            mass_functions, universe=universe
        )

        # Global arc-consistency bound: only elements present in every source's union can survive
        global_bound = (1 << len(universe_ordered)) - 1
        unions: List[int] = []
        for row in encoded:
            u_mask = 0
            for mask, _ in row:
                u_mask |= mask
            unions.append(u_mask)
            global_bound &= u_mask

        if global_bound == 0:
            result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
            return result, CombinationStats(0, 0, 1.0)

        # Prune focal elements that have empty intersection with global_bound
        filtered_sources: List[List[Tuple[int, float]]] = []
        for row in encoded:
            f_row = [(mask & global_bound, v) for mask, v in row if (mask & global_bound) != 0]
            if not f_row:
                result = _finalize_rule({}, 1.0, rule=rule, universe=full_universe)
                return result, CombinationStats(0, 0, 1.0)
            filtered_sources.append(f_row)

        # Fail-first variable ordering: smallest domain & sparsest masks first
        filtered_sources.sort(
            key=lambda r: (len(r), sum(m.bit_count() for m, _ in r) / len(r))
        )

        n = len(filtered_sources)
        # Precompute suffix intersection of unions: any surviving element must be in suffix_bound[depth]
        suffix_bound = [0] * (n + 1)
        suffix_bound[n] = global_bound
        for i in range(n - 1, -1, -1):
            u_mask = 0
            for mask, _ in filtered_sources[i]:
                u_mask |= mask
            suffix_bound[i] = suffix_bound[i + 1] & u_mask

        raw_mask_masses: Dict[int, float] = {}
        nodes_visited = 0
        leaf_solutions = 0

        def dfs(depth: int, cur_mask: int, cur_prod: float) -> None:
            nonlocal nodes_visited, leaf_solutions
            if depth == n:
                leaf_solutions += 1
                raw_mask_masses[cur_mask] = raw_mask_masses.get(cur_mask, 0.0) + cur_prod
                return

            next_bound = suffix_bound[depth + 1]
            for f_mask, f_val in filtered_sources[depth]:
                nodes_visited += 1
                nxt = cur_mask & f_mask
                if nxt & next_bound:
                    dfs(depth + 1, nxt, cur_prod * f_val)

        dfs(0, global_bound, 1.0)

        non_empty_sum = sum(raw_mask_masses.values())
        conflict_k = max(0.0, 1.0 - non_empty_sum)
        raw_masses = {
            self._mask_to_frozenset(mask, universe_ordered): val
            for mask, val in raw_mask_masses.items()
        }
        result = _finalize_rule(raw_masses, conflict_k, rule=rule, universe=full_universe)
        return result, CombinationStats(
            evaluated_combinations=nodes_visited,
            non_empty_intersections=leaf_solutions,
            conflict_k=conflict_k,
        )

    def direct_belief(
        self,
        mass_functions: Sequence[MassFunction],
        target: FocalSet,
        conflict_k: float = 0.0,
        universe: FocalSet | None = None,
    ) -> Tuple[float, CombinationStats]:
        """Compute Bel(target) via bitmask constraint propagation."""
        denom = 1.0 - conflict_k
        if denom <= 1e-15:
            raise ValueError("Total conflict (K = 1): belief is undefined.")
        if not target:
            return 0.0, CombinationStats(0, 0, conflict_k)

        encoded, universe_ordered, elem_to_idx, _ = self._encode_sources(
            mass_functions, universe=universe
        )
        target_mask = 0
        for e in target:
            if e in elem_to_idx:
                target_mask |= 1 << elem_to_idx[e]
        if target_mask == 0:
            return 0.0, CombinationStats(0, 0, conflict_k)

        # Every chosen focal set must intersect target_mask;
        # final intersection must satisfy: (inter != 0) and (inter & ~target_mask == 0)
        filtered_sources: List[List[Tuple[int, float]]] = []
        for row in encoded:
            f_row = [(mask, v) for mask, v in row if (mask & target_mask) != 0]
            if not f_row:
                return 0.0, CombinationStats(0, 0, conflict_k)
            filtered_sources.append(f_row)

        filtered_sources.sort(
            key=lambda r: (len(r), sum((m & target_mask).bit_count() for m, _ in r) / len(r))
        )
        n = len(filtered_sources)
        full_mask = (1 << len(universe_ordered)) - 1
        outside_mask = full_mask ^ target_mask

        # Precompute suffix intersection of masks inside target, and suffix intersection of outside bits
        # (if an outside bit is forced in ALL remaining focal elements of some source, we can prune early!)
        suffix_target_union = [0] * (n + 1)
        suffix_target_union[n] = target_mask
        suffix_outside_forced = [0] * (n + 1)
        suffix_outside_forced[n] = outside_mask
        for i in range(n - 1, -1, -1):
            t_u = 0
            o_forced = outside_mask
            for mask, _ in filtered_sources[i]:
                t_u |= mask & target_mask
                o_forced &= mask & outside_mask
            suffix_target_union[i] = suffix_target_union[i + 1] & t_u
            suffix_outside_forced[i] = suffix_outside_forced[i + 1] & o_forced

        bel_sum = 0.0
        nodes_visited = 0
        leaf_solutions = 0

        def dfs(depth: int, cur_mask: int, cur_prod: float) -> None:
            nonlocal bel_sum, nodes_visited, leaf_solutions
            if depth == n:
                if (cur_mask & outside_mask) == 0 and (cur_mask & target_mask) != 0:
                    leaf_solutions += 1
                    bel_sum += cur_prod
                return

            nxt_t_bound = suffix_target_union[depth + 1]
            nxt_o_forced = suffix_outside_forced[depth + 1]
            for f_mask, f_val in filtered_sources[depth]:
                nodes_visited += 1
                nxt = cur_mask & f_mask
                if (nxt & nxt_t_bound) == 0:
                    continue
                if (nxt & nxt_o_forced) != 0:
                    # An outside element is guaranteed to survive to the leaf -> cannot be subset of target
                    continue
                dfs(depth + 1, nxt, cur_prod * f_val)

        dfs(0, full_mask, 1.0)
        return bel_sum / denom, CombinationStats(
            evaluated_combinations=nodes_visited,
            non_empty_intersections=leaf_solutions,
            conflict_k=conflict_k,
        )

    def direct_plausibility(
        self,
        mass_functions: Sequence[MassFunction],
        target: FocalSet,
        conflict_k: float = 0.0,
        universe: FocalSet | None = None,
    ) -> Tuple[float, CombinationStats]:
        """Compute Pl(target) via bitmask constraint propagation."""
        denom = 1.0 - conflict_k
        if denom <= 1e-15:
            raise ValueError("Total conflict (K = 1): plausibility is undefined.")
        if not target:
            return 0.0, CombinationStats(0, 0, conflict_k)

        encoded, _, elem_to_idx, _ = self._encode_sources(mass_functions, universe=universe)
        target_mask = 0
        for e in target:
            if e in elem_to_idx:
                target_mask |= 1 << elem_to_idx[e]
        if target_mask == 0:
            return 0.0, CombinationStats(0, 0, conflict_k)

        filtered_sources: List[List[Tuple[int, float]]] = []
        for row in encoded:
            f_row = [(mask & target_mask, v) for mask, v in row if (mask & target_mask) != 0]
            if not f_row:
                return 0.0, CombinationStats(0, 0, conflict_k)
            filtered_sources.append(f_row)

        filtered_sources.sort(
            key=lambda r: (len(r), sum(m.bit_count() for m, _ in r) / len(r))
        )
        n = len(filtered_sources)
        suffix_bound = [0] * (n + 1)
        suffix_bound[n] = target_mask
        for i in range(n - 1, -1, -1):
            u_mask = 0
            for mask, _ in filtered_sources[i]:
                u_mask |= mask
            suffix_bound[i] = suffix_bound[i + 1] & u_mask

        pl_sum = 0.0
        nodes_visited = 0
        leaf_solutions = 0

        def dfs(depth: int, cur_mask: int, cur_prod: float) -> None:
            nonlocal pl_sum, nodes_visited, leaf_solutions
            if depth == n:
                leaf_solutions += 1
                pl_sum += cur_prod
                return

            nxt_bound = suffix_bound[depth + 1]
            for f_mask, f_val in filtered_sources[depth]:
                nodes_visited += 1
                nxt = cur_mask & f_mask
                if nxt & nxt_bound:
                    dfs(depth + 1, nxt, cur_prod * f_val)

        dfs(0, target_mask, 1.0)
        return pl_sum / denom, CombinationStats(
            evaluated_combinations=nodes_visited,
            non_empty_intersections=leaf_solutions,
            conflict_k=conflict_k,
        )
