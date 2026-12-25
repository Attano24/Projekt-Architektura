#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Moduł: experiments.py
Opis:  Przeprowadza powtarzalne eksperymenty porównawcze dla różnych strategii
       konfiguracji sieci komórkowej 5G:
         1. Konfiguracja ręczna — wysoka moc (46 dBm, duże interferencje)
         2. Konfiguracja ręczna — niska moc (31 dBm, dziury zasięgowe)
         3. Naiwna reguła z zajęć wprowadzających (+1 / -0,5 dB)
         4. Algorytm SON (adaptacyjna regulacja mocy CCO + równoważenie MLB + samonaprawa COC)

       Dodatkowo uruchamia Scenariusz B (Awaria stacji gNB-3 w kroku 100),
       demonstrujący mechanizm samonaprawy sieci (Self-Healing).
"""

from __future__ import annotations

import csv
import json
import os
from dataclasses import asdict, dataclass
from typing import Any, Optional

from src.network_model import (
    CellularNetworkSimulator,
    StepMetrics,
    create_default_stations,
    create_mobile_users,
)
from src.son_controller import (
    AdaptiveSONController,
    ManualFixedController,
    NaiveEqualizingController,
)


@dataclass
class ExperimentSummary:
    """Podsumowanie końcowych wskaźników KPI pojedynczego przebiegu symulacji."""

    strategy_key: str
    strategy_name: str
    scenario: str
    steps: int
    num_users: int
    total_dropped_calls: int
    avg_sinr_db: float
    avg_edge_p10_sinr_db: float
    avg_interference_dbm: float
    total_handovers: int
    total_ping_pongs: int
    avg_total_power_watts: float
    avg_connected_ratio_pct: float


def run_single_experiment(
    strategy_key: str,
    controller: object,
    scenario_name: str = "normal",
    steps: int = 200,
    num_users: int = 60,
    seed: int = 42,
    outage_station_id: Optional[str] = None,
    outage_start_step: int = 100,
) -> tuple[ExperimentSummary, CellularNetworkSimulator]:
    """Uruchamia jedną deterministyczną symulację (200 kroków) dla podanego kontrolera."""
    stations = create_default_stations(initial_power_dbm=40.0)
    users = create_mobile_users(num_users=num_users, seed=seed)

    sim = CellularNetworkSimulator(
        stations=stations,
        users=users,
        controller=controller,
        seed=seed,
        outage_station_id=outage_station_id,
        outage_start_step=outage_start_step,
    )

    for step_idx in range(1, steps + 1):
        sim.step(step_idx)

    hist = sim.history
    n = max(1, len(hist))
    avg_sinr = sum(m.mean_sinr_db for m in hist) / n
    avg_p10 = sum(m.p10_sinr_db for m in hist) / n
    avg_interf = sum(m.mean_interference_dbm for m in hist) / n
    avg_watts = sum(m.total_power_watts for m in hist) / n
    avg_conn_pct = 100.0 * (sum(m.connected_ues for m in hist) / (n * max(1, num_users)))

    summary = ExperimentSummary(
        strategy_key=strategy_key,
        strategy_name=getattr(controller, "name", strategy_key),
        scenario=scenario_name,
        steps=steps,
        num_users=num_users,
        total_dropped_calls=sim.total_dropped_calls,
        avg_sinr_db=round(avg_sinr, 2),
        avg_edge_p10_sinr_db=round(avg_p10, 2),
        avg_interference_dbm=round(avg_interf, 2),
        total_handovers=sim.total_handovers,
        total_ping_pongs=sim.total_ping_pongs,
        avg_total_power_watts=round(avg_watts, 2),
        avg_connected_ratio_pct=round(avg_conn_pct, 2),
    )
    return summary, sim


def simulate_intro_3stations_naive(steps: int = 200) -> list[dict[str, float]]:
    """
    Odtwarza dokładnie 3-stacyjny model z zajęć wprowadzających (Stacje A, B, C)
    na potrzeby wygenerowania wykresu nr 1 spójnego z plikiem Excel.
    """
    p_a, p_b, p_c = 34.0, 38.5, 43.0
    rows: list[dict[str, float]] = []
    for step in range(1, steps + 1):
        rows.append({"step": float(step), "A": p_a, "B": p_b, "C": p_c})
        m = min(p_a, p_b, p_c)
        if p_a == m:
            p_a, p_b, p_c = p_a + 1.0, p_b - 0.5, p_c - 0.5
        elif p_b == m:
            p_a, p_b, p_c = p_a - 0.5, p_b + 1.0, p_c - 0.5
        else:
            p_a, p_b, p_c = p_a - 0.5, p_b - 0.5, p_c + 1.0
    return rows


def run_all_benchmarks(steps: int = 200, num_users: int = 60, seed: int = 42) -> dict[str, Any]:
    """
    Uruchamia kompletny zestaw eksperymentów:
      - Scenariusz A ('normal'): normalna praca sieci z nierównomiernym ruchem miejskim
      - Scenariusz B ('outage'): nagła awaria stacji gNB-3 w kroku 100 (test Self-Healing)
    """
    normal_configs = [
        ("manual_high", ManualFixedController(46.0, "Ręczna — wysoka moc (46 dBm)")),
        ("manual_low", ManualFixedController(31.0, "Ręczna — niska moc (31 dBm)")),
        ("naive_rule", NaiveEqualizingController()),
        ("adaptive_son", AdaptiveSONController()),
    ]

    normal_summaries: list[ExperimentSummary] = []
    normal_sims: dict[str, CellularNetworkSimulator] = {}
    for key, ctrl in normal_configs:
        summary, sim = run_single_experiment(
            strategy_key=key,
            controller=ctrl,
            scenario_name="normal",
            steps=steps,
            num_users=num_users,
            seed=seed,
        )
        normal_summaries.append(summary)
        normal_sims[key] = sim

    # Scenariusz B — porównanie konfiguracji ręcznej makro (44 dBm) z algorytmem SON podczas awarii gNB-3
    outage_configs = [
        ("manual_mid_outage", ManualFixedController(44.0, "Ręczna (stała 44 dBm) — brak reakcji")),
        ("adaptive_son_outage", AdaptiveSONController()),
    ]
    outage_summaries: list[ExperimentSummary] = []
    outage_sims: dict[str, CellularNetworkSimulator] = {}
    for key, ctrl in outage_configs:
        summary, sim = run_single_experiment(
            strategy_key=key,
            controller=ctrl,
            scenario_name="outage_gNB3",
            steps=steps,
            num_users=num_users,
            seed=seed,
            outage_station_id="gNB-3",
            outage_start_step=100,
        )
        outage_summaries.append(summary)
        outage_sims[key] = sim

    return {
        "normal_summaries": normal_summaries,
        "normal_sims": normal_sims,
        "outage_summaries": outage_summaries,
        "outage_sims": outage_sims,
        "intro_3stations": simulate_intro_3stations_naive(steps=200),
    }


def export_results(results_bundle: dict[str, Any], out_dir: str) -> None:
    """Zapisuje tabele porównawcze CSV oraz pełny raport JSON w katalogu results/."""
    os.makedirs(out_dir, exist_ok=True)

    def write_summary_csv(filename: str, summaries: list[ExperimentSummary]) -> None:
        path = os.path.join(out_dir, filename)
        if not summaries:
            return
        fieldnames = list(asdict(summaries[0]).keys())
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for item in summaries:
                writer.writerow(asdict(item))

    write_summary_csv("summary_normal.csv", results_bundle["normal_summaries"])
    write_summary_csv("summary_outage.csv", results_bundle["outage_summaries"])

    # Zapis przebiegów czasowych krok po kroku (1..200) dla głównych strategii
    ts_path = os.path.join(out_dir, "timeseries_comparison.csv")
    normal_sims: dict[str, CellularNetworkSimulator] = results_bundle["normal_sims"]
    keys = list(normal_sims.keys())
    steps_count = len(normal_sims[keys[0]].history)

    with open(ts_path, "w", newline="", encoding="utf-8") as fh:
        header = ["step"]
        for k in keys:
            header.extend([f"{k}_sinr_db", f"{k}_interf_dbm", f"{k}_drops_cum", f"{k}_watts"])
        writer = csv.writer(fh)
        writer.writerow(header)

        cum_drops = {k: 0 for k in keys}
        for idx in range(steps_count):
            row: list[Any] = [idx + 1]
            for k in keys:
                m: StepMetrics = normal_sims[k].history[idx]
                cum_drops[k] += m.dropped_calls_step
                row.extend([m.mean_sinr_db, m.mean_interference_dbm, cum_drops[k], m.total_power_watts])
            writer.writerow(row)

    json_payload = {
        "normal": [asdict(s) for s in results_bundle["normal_summaries"]],
        "outage_gNB3": [asdict(s) for s in results_bundle["outage_summaries"]],
    }
    with open(os.path.join(out_dir, "experiment_results.json"), "w", encoding="utf-8") as fh:
        json.dump(json_payload, fh, ensure_ascii=False, indent=2)
