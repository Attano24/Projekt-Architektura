#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Testy jednostkowe i weryfikacyjne dla symulatora Samoorganizującej się Sieci Komórkowej (SON).
Uruchomienie:
    python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import math
import os
import sys
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.experiments import run_all_benchmarks, simulate_intro_3stations_naive  # noqa: E402
from src.network_model import (  # noqa: E402
    MAX_TX_POWER_DBM,
    MIN_TX_POWER_DBM,
    compute_rsrp_dbm,
    create_default_stations,
    dbm_to_mw,
    mw_to_dbm,
)
from src.son_controller import AdaptiveSONController  # noqa: E402


class TestSONSimulation(unittest.TestCase):
    """Weryfikuje prawa fizyki radiowej, regułę wprowadzającą oraz przewagę algorytmu SON."""

    def test_dbm_mw_conversions_invertible(self) -> None:
        """Konwersje dBm <-> mW muszą być wzajemnie odwrotne (0 dBm = 1 mW, 30 dBm = 1000 mW)."""
        self.assertAlmostEqual(dbm_to_mw(0.0), 1.0, places=9)
        self.assertAlmostEqual(dbm_to_mw(30.0), 1000.0, places=6)
        for val in (-85.0, -50.0, 0.0, 33.5, 46.0):
            self.assertAlmostEqual(mw_to_dbm(dbm_to_mw(val)), val, places=8)

    def test_path_loss_monotonic_with_distance(self) -> None:
        """Przy braku zacienienia moc odbierana RSRP maleje wraz ze wzrostem odległości."""
        st = create_default_stations(40.0)[0]
        # Porównujemy bardzo bliską odległość (50 m) oraz daleką (900 m), gdzie tłumienie dominuje nad zacienieniem
        rsrp_near = compute_rsrp_dbm(st, 0, st.x + 50.0, st.y)
        rsrp_far = compute_rsrp_dbm(st, 0, st.x + 900.0, st.y)
        self.assertGreater(rsrp_near, rsrp_far + 25.0)

    def test_intro_3stations_conserves_average_power(self) -> None:
        """W 3-stacyjnym modelu z zajęć wprowadzających (+1 / -0,5 dB) średnia moc jest niezmiennikiem."""
        rows = simulate_intro_3stations_naive(steps=200)
        self.assertEqual(len(rows), 200)
        initial_avg = (rows[0]["A"] + rows[0]["B"] + rows[0]["C"]) / 3.0
        for row in rows:
            avg = (row["A"] + row["B"] + row["C"]) / 3.0
            self.assertAlmostEqual(avg, initial_avg, places=9)

    def test_anr_self_configuration_discovers_neighbors(self) -> None:
        """Faza Self-Configuration (ANR) musi wykryć sąsiadów dla stacji śródmiejskich."""
        stations = create_default_stations(40.0)
        ctrl = AdaptiveSONController()
        ctrl.initialize(stations)
        st_map = {s.station_id: s for s in stations}
        self.assertIn("gNB-2", st_map["gNB-1"].neighbors)
        self.assertIn("gNB-3", st_map["gNB-1"].neighbors)
        for st in stations:
            self.assertGreaterEqual(st.tx_power_dbm, MIN_TX_POWER_DBM)
            self.assertLessEqual(st.tx_power_dbm, MAX_TX_POWER_DBM)

    def test_adaptive_son_outperforms_manual_and_naive_in_normal_scenario(self) -> None:
        """Algorytm SON musi osiągać mniej zerwanych połączeń i wyższy SINR niż konfiguracje ręczne i naiwna."""
        bundle = run_all_benchmarks(steps=200, num_users=60, seed=42)
        by_key = {s.strategy_key: s for s in bundle["normal_summaries"]}

        son = by_key["adaptive_son"]
        man_high = by_key["manual_high"]
        man_low = by_key["manual_low"]
        naive = by_key["naive_rule"]

        self.assertLess(son.total_dropped_calls, man_high.total_dropped_calls)
        self.assertLess(son.total_dropped_calls, man_low.total_dropped_calls)
        self.assertLess(son.total_dropped_calls, naive.total_dropped_calls)

        self.assertGreater(son.avg_sinr_db, man_high.avg_sinr_db)
        self.assertGreater(son.avg_sinr_db, man_low.avg_sinr_db)
        self.assertGreater(son.avg_edge_p10_sinr_db, man_high.avg_edge_p10_sinr_db)
        self.assertLess(son.avg_total_power_watts, man_high.avg_total_power_watts * 0.5)

    def test_self_healing_reduces_drops_during_station_outage(self) -> None:
        """Podczas awarii stacji gNB-3 mechanizm Self-Healing (COC) musi ograniczyć zerwane połączenia."""
        bundle = run_all_benchmarks(steps=200, num_users=60, seed=42)
        out_by_key = {s.strategy_key: s for s in bundle["outage_summaries"]}

        son_out = out_by_key["adaptive_son_outage"]
        man_out = out_by_key["manual_mid_outage"]

        self.assertLess(son_out.total_dropped_calls, man_out.total_dropped_calls)
        self.assertGreater(son_out.avg_sinr_db, man_out.avg_sinr_db)
        self.assertGreater(son_out.avg_connected_ratio_pct, man_out.avg_connected_ratio_pct)


if __name__ == "__main__":
    unittest.main()
