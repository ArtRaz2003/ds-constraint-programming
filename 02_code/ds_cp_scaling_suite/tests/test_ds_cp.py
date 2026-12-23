"""Модульные тесты, проверяющие численную эквивалентность всех движков теории Демпстера — Шейфера."""

from __future__ import annotations

import unittest

from ds_cp import (
    BitmaskCPAdapter,
    BitmaskCPEngine,
    GenerateAndTestAdapter,
    GenerateAndTestEngine,
    OrToolsCPAdapter,
    OrToolsCPEngine,
    PairwiseSetAdapter,
    PairwiseSetEngine,
    belief,
    discount_mass,
    generate_benchmark_case,
    plausibility,
    validate_mass_function,
)


class TestDempsterShaferCP(unittest.TestCase):
    def assertMassAlmostEqual(self, m1: dict, m2: dict, places: int = 9) -> None:
        self.assertEqual(set(m1.keys()), set(m2.keys()))
        for key in m1:
            self.assertAlmostEqual(m1[key], m2[key], places=places)

    def test_classic_two_sources_dempster_and_yager(self) -> None:
        u = frozenset({"A", "B", "C"})
        m1 = {frozenset({"A", "B"}): 0.6, frozenset({"C"}): 0.4}
        m2 = {frozenset({"B", "C"}): 0.7, frozenset({"A"}): 0.3}
        validate_mass_function(m1)
        validate_mass_function(m2)

        engines = [
            GenerateAndTestEngine(),
            PairwiseSetEngine(),
            OrToolsCPEngine(),
            BitmaskCPEngine(),
        ]

        ref_dempster, ref_d_stats = engines[0].combine([m1, m2], rule="dempster", universe=u)
        ref_yager, ref_y_stats = engines[0].combine([m1, m2], rule="yager", universe=u)

        # Manual check:
        # {A,B}&{B,C}={B}: 0.42; {A,B}&{A}={A}: 0.18; {C}&{B,C}={C}: 0.28; {C}&{A}=empty: 0.12 (K=0.12)
        self.assertAlmostEqual(ref_d_stats.conflict_k, 0.12, places=9)
        self.assertAlmostEqual(ref_dempster[frozenset({"B"})], 0.42 / 0.88, places=9)
        self.assertAlmostEqual(ref_yager[u], 0.12, places=9)

        for eng in engines[1:]:
            d_res, d_st = eng.combine([m1, m2], rule="dempster", universe=u)
            y_res, y_st = eng.combine([m1, m2], rule="yager", universe=u)
            self.assertMassAlmostEqual(ref_dempster, d_res)
            self.assertMassAlmostEqual(ref_yager, y_res)
            self.assertAlmostEqual(ref_d_stats.conflict_k, d_st.conflict_k, places=9)
            self.assertAlmostEqual(ref_y_stats.conflict_k, y_st.conflict_k, places=9)

    def test_n_ary_equivalence_random_cases(self) -> None:
        gt = GenerateAndTestEngine()
        pw = PairwiseSetEngine()
        cp = OrToolsCPEngine()
        bm = BitmaskCPEngine()

        for seed in (7, 19, 42):
            case = generate_benchmark_case(
                universe_size=15,
                num_masses=6,
                focal_count=3,
                focal_size_range=(3, 7),
                ensure_consistent=True,
                seed=seed,
            )
            for rule in ("dempster", "yager"):
                m_gt, st_gt = gt.combine(case.mass_functions, rule=rule, universe=case.universe)
                m_pw, st_pw = pw.combine(case.mass_functions, rule=rule, universe=case.universe)
                m_cp, st_cp = cp.combine(case.mass_functions, rule=rule, universe=case.universe)
                m_bm, st_bm = bm.combine(case.mass_functions, rule=rule, universe=case.universe)

                self.assertMassAlmostEqual(m_gt, m_pw)
                self.assertMassAlmostEqual(m_gt, m_cp)
                self.assertMassAlmostEqual(m_gt, m_bm)
                self.assertAlmostEqual(st_gt.conflict_k, st_pw.conflict_k, places=9)
                self.assertAlmostEqual(st_gt.conflict_k, st_cp.conflict_k, places=9)
                self.assertAlmostEqual(st_gt.conflict_k, st_bm.conflict_k, places=9)
                self.assertEqual(st_gt.non_empty_intersections, st_cp.non_empty_intersections)
                self.assertEqual(st_gt.non_empty_intersections, st_bm.non_empty_intersections)

    def test_direct_belief_and_plausibility(self) -> None:
        gt = GenerateAndTestEngine()
        cp = OrToolsCPEngine()
        bm = BitmaskCPEngine()

        case = generate_benchmark_case(
            universe_size=12,
            num_masses=5,
            focal_count=3,
            focal_size_range=(3, 6),
            ensure_consistent=True,
            seed=101,
        )
        joint, stats = gt.combine(case.mass_functions, rule="dempster", universe=case.universe)
        k = stats.conflict_k

        for target in case.query_targets + [case.universe, frozenset()]:
            ref_bel = belief(joint, target)
            ref_pl = plausibility(joint, target)

            cp_bel, _ = cp.direct_belief(case.mass_functions, target, conflict_k=k, universe=case.universe)
            bm_bel, _ = bm.direct_belief(case.mass_functions, target, conflict_k=k, universe=case.universe)
            cp_pl, _ = cp.direct_plausibility(case.mass_functions, target, conflict_k=k, universe=case.universe)
            bm_pl, _ = bm.direct_plausibility(case.mass_functions, target, conflict_k=k, universe=case.universe)

            self.assertAlmostEqual(ref_bel, cp_bel, places=9)
            self.assertAlmostEqual(ref_bel, bm_bel, places=9)
            self.assertAlmostEqual(ref_pl, cp_pl, places=9)
            self.assertAlmostEqual(ref_pl, bm_pl, places=9)
            self.assertLessEqual(ref_bel, ref_pl + 1e-12)

    def test_total_conflict_handling(self) -> None:
        u = frozenset({1, 2})
        m1 = {frozenset({1}): 1.0}
        m2 = {frozenset({2}): 1.0}

        for eng in (GenerateAndTestEngine(), PairwiseSetEngine(), OrToolsCPEngine(), BitmaskCPEngine()):
            with self.assertRaises(ValueError):
                eng.combine([m1, m2], rule="dempster", universe=u)
            yager_res, st = eng.combine([m1, m2], rule="yager", universe=u)
            self.assertAlmostEqual(st.conflict_k, 1.0, places=9)
            self.assertMassAlmostEqual(yager_res, {u: 1.0})

    def test_discounting_and_4step_adapters(self) -> None:
        u = frozenset({1, 2, 3})
        m = {frozenset({1}): 0.8, frozenset({2, 3}): 0.2}
        d = discount_mass(m, 0.5, u)
        validate_mass_function(d)
        self.assertAlmostEqual(d[frozenset({1})], 0.4, places=9)
        self.assertAlmostEqual(d[u], 0.5, places=9)

        case = generate_benchmark_case(
            universe_size=10, num_masses=5, focal_count=3, focal_size_range=(2, 5), seed=77
        )
        adapters = [
            GenerateAndTestAdapter(),
            PairwiseSetAdapter(),
            OrToolsCPAdapter(),
            BitmaskCPAdapter(),
        ]
        results = [
            a.run_4step_pipeline(
                case.mass_functions, case.reliabilities, case.universe, case.query_targets
            )
            for a in adapters
        ]
        ref = results[0]
        for res in results[1:]:
            self.assertMassAlmostEqual(ref.dempster_mass, res.dempster_mass)
            self.assertMassAlmostEqual(ref.yager_mass, res.yager_mass)
            for t in case.query_targets:
                self.assertAlmostEqual(ref.beliefs[t], res.beliefs[t], places=9)
                self.assertAlmostEqual(ref.plausibilities[t], res.plausibilities[t], places=9)


if __name__ == "__main__":
    unittest.main()
