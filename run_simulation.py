#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Główny skrypt uruchomieniowy projektu:
  Architektura systemów telekomunikacyjnych — Temat 3: Samoorganizująca się sieć komórkowa (SON)

Uruchomienie:
  python3 run_simulation.py
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.experiments import ExperimentSummary, export_results, run_all_benchmarks  # noqa: E402


def print_table(title: str, summaries: list[ExperimentSummary]) -> None:
    print("\n" + "=" * 108)
    print(f" {title}")
    print("=" * 108)
    header = (
        f"{'Strategia sterowania':<38} | {'Zerwane':>7} | {'Śr. SINR':>9} | "
        f"{'Brzeg P10':>9} | {'Interf.':>10} | {'Handover':>8} | {'Moc [W]':>8}"
    )
    print(header)
    print("-" * 108)
    for s in summaries:
        print(
            f"{s.strategy_name:<38} | {s.total_dropped_calls:>7d} | "
            f"{s.avg_sinr_db:>6.2f} dB | {s.avg_edge_p10_sinr_db:>6.2f} dB | "
            f"{s.avg_interference_dbm:>6.1f} dBm | {s.total_handovers:>8d} | "
            f"{s.avg_total_power_watts:>6.1f} W"
        )
    print("=" * 108)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Symulator Samoorganizującej się Sieci Komórkowej 5G (SON — Temat 3)."
    )
    parser.add_argument("--steps", type=int, default=200, help="Liczba kroków symulacji (domyślnie: 200).")
    parser.add_argument("--users", type=int, default=60, help="Liczba mobilnych użytkowników UE (domyślnie: 60).")
    parser.add_argument("--seed", type=int, default=42, help="Ziarno generatora losowego dla powtarzalności.")
    parser.add_argument("--no-plots", action="store_true", help="Pomija generowanie wykresów PNG.")
    args = parser.parse_args()

    print(f"[SON] Uruchamianie symulacji porównawczych ({args.steps} kroków, {args.users} użytkowników UE)...")
    bundle = run_all_benchmarks(steps=args.steps, num_users=args.users, seed=args.seed)

    results_dir = os.path.join(ROOT_DIR, "results")
    export_results(bundle, results_dir)

    print_table("SCENARIUSZ A: NORMALNA PRACA SIECI MIEJSKIEJ (7 STACJI gNB, NIERÓWNOMIERNY RUCH)", bundle["normal_summaries"])
    print_table("SCENARIUSZ B: AWARIA STACJI gNB-3 W KROKU 100 (TEST SAMONAPRAWY / SELF-HEALING)", bundle["outage_summaries"])

    print(f"\n[OK] Zapisano dane tabelaryczne CSV oraz JSON w katalogu: {results_dir}")

    if not args.no_plots:
        try:
            from src.plots import generate_all_charts

            charts_dir = os.path.join(results_dir, "charts")
            chart_paths = generate_all_charts(bundle, charts_dir)
            print(f"[OK] Wygenerowano {len(chart_paths)} diagramów PNG (300 DPI) w katalogu: {charts_dir}")
        except ImportError:
            print(
                "[INFO] Pakiet 'matplotlib' nie jest zainstalowany — pominięto generowanie wykresów PNG.\n"
                "       Aby wygenerować wykresy: pip install matplotlib",
                file=sys.stderr,
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())
