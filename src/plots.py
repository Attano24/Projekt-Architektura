#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Moduł: plots.py
Opis:  Generuje zestaw 5 przejrzystych, polskojęzycznych diagramów (300 DPI)
       prezentujących działanie Samoorganizującej się Sieci Komórkowej (SON)
       na potrzeby raportu końcowego Word oraz prezentacji PowerPoint.
"""

from __future__ import annotations

import os
from typing import Any

from src.experiments import ExperimentSummary
from src.network_model import MAP_SIZE_M, CellularNetworkSimulator


def generate_all_charts(results_bundle: dict[str, Any], charts_dir: str) -> list[str]:
    """Tworzy komplet wykresów PNG w katalogu results/charts/ i zwraca listę ścieżek."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False

    os.makedirs(charts_dir, exist_ok=True)
    generated: list[str] = []

    # ==========================================================================
    # WYKRES 1: Falowanie mocy 3 stacji z zajęć wprowadzających (reguła +1 / -0,5)
    # ==========================================================================
    intro_rows = results_bundle["intro_3stations"]
    steps_intro = [r["step"] for r in intro_rows]
    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=300)
    ax.plot(steps_intro, [r["A"] for r in intro_rows], label="Stacja A (start: 34,0 dBm)", color="#0284C7", linewidth=2.0)
    ax.plot(steps_intro, [r["B"] for r in intro_rows], label="Stacja B (start: 38,5 dBm)", color="#DC2626", linewidth=2.0)
    ax.plot(steps_intro, [r["C"] for r in intro_rows], label="Stacja C (start: 43,0 dBm)", color="#16A34A", linewidth=2.0)
    ax.axhline(38.5, color="#475569", linestyle="--", linewidth=1.2, label="Średnia moc układu (38,5 dBm)")
    ax.set_title("Model wprowadzający (arkusz): Falowanie mocy stacji A, B, C (naiwna reguła +1 / -0,5 dB)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Krok symulacji (1–200)", fontsize=10.5)
    ax.set_ylabel("Moc nadawania stacji [dBm]", fontsize=10.5)
    ax.set_xlim(1, 200)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend(loc="upper right", frameon=True)
    fig.tight_layout()
    p1 = os.path.join(charts_dir, "01_naiwna_regula_falowanie.png")
    fig.savefig(p1)
    plt.close(fig)
    generated.append(p1)

    # ==========================================================================
    # WYKRES 2: Mapa 2D sieci 7 stacji gNB i rozkład jakości SINR (Ręczna vs SON)
    # ==========================================================================
    sim_manual: CellularNetworkSimulator = results_bundle["normal_sims"]["manual_high"]
    sim_son: CellularNetworkSimulator = results_bundle["normal_sims"]["adaptive_son"]

    xs_m, ys_m, grid_m = sim_manual.compute_sinr_grid(grid_points=65)
    xs_s, ys_s, grid_s = sim_son.compute_sinr_grid(grid_points=65)

    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.8), dpi=300, sharey=True)
    vmin, vmax = -4.0, 22.0

    for ax, sim_obj, grid_data, panel_title in [
        (axes[0], sim_manual, grid_m, "Konfiguracja ręczna (wszystkie stacje = 46 dBm)\nSilne interferencje na granicach komórek"),
        (axes[1], sim_son, grid_s, "Algorytm SON (automatyczna regulacja mocy)\nWyciszenie pustych stacji i czysty sygnał w hotspotach"),
    ]:
        im = ax.imshow(
            grid_data,
            origin="lower",
            extent=[0, MAP_SIZE_M, 0, MAP_SIZE_M],
            vmin=vmin,
            vmax=vmax,
            cmap="RdYlGn",
            aspect="equal",
        )
        # Użytkownicy UE
        ux = [u.x for u in sim_obj.users]
        uy = [u.y for u in sim_obj.users]
        ax.scatter(ux, uy, s=22, c="#0F172A", edgecolors="white", linewidths=0.5, zorder=4, label="Terminale UE (60)")

        # Stacje bazowe gNB z opisem aktualnej mocy (indywidualne przesunięcia etykiet w gęstym centrum)
        label_offsets = {
            "gNB-1": (-36, -6),
            "gNB-2": (0, 13),
            "gNB-3": (34, -6),
            "gNB-4": (0, -28),
        }
        for st in sim_obj.stations:
            ax.scatter([st.x], [st.y], marker="^", s=165, c="#1D4ED8", edgecolors="white", linewidths=1.4, zorder=5)
            ox, oy = label_offsets.get(st.station_id, (0, 12))
            ax.annotate(
                f"{st.station_id}\n{st.tx_power_dbm:.1f} dBm",
                (st.x, st.y),
                textcoords="offset points",
                xytext=(ox, oy),
                ha="center",
                fontsize=8.0,
                fontweight="bold",
                color="#0F172A",
                bbox={"boxstyle": "round,pad=0.20", "fc": "white", "ec": "#94A3B8", "alpha": 0.92},
                zorder=6,
            )

        ax.set_title(panel_title, fontsize=11.2, fontweight="bold", pad=10)
        ax.set_xlabel("Współrzędna X [m]", fontsize=10)
        ax.set_xlim(0, MAP_SIZE_M)
        ax.set_ylim(0, MAP_SIZE_M)
        ax.grid(True, linestyle="--", alpha=0.25, color="black")

    axes[0].set_ylabel("Współrzędna Y [m]", fontsize=10)
    axes[0].legend(loc="lower left", fontsize=8.8, frameon=True)
    cbar = fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.86, pad=0.025)
    cbar.set_label("Jakość kanału SINR [dB]", fontsize=10.5, fontweight="bold")
    fig.suptitle("Porównanie przestrzennej mapy jakości sygnału (SINR) dla 7 stacji bazowych gNB", fontsize=13.5, fontweight="bold", y=0.99)
    p2 = os.path.join(charts_dir, "02_mapa_sieci_i_zasiegu_SINR.png")
    fig.savefig(p2, bbox_inches="tight")
    plt.close(fig)
    generated.append(p2)

    # ==========================================================================
    # WYKRES 3: Zestawienie słupkowe KPI (Przerwane połączenia, SINR, Energia)
    # ==========================================================================
    summaries: list[ExperimentSummary] = results_bundle["normal_summaries"]
    short_labels = [
        "Ręczna\nwysoka (46 dBm)",
        "Ręczna\nniska (31 dBm)",
        "Naiwna reguła\n(wyrównywanie)",
        "Algorytm SON\n(adaptacyjny)",
    ]
    bar_colors = ["#DC2626", "#D97706", "#64748B", "#16A34A"]

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.7), dpi=300)

    # Panel A: Liczba przerwanych połączeń
    drops = [s.total_dropped_calls for s in summaries]
    bars_a = axes[0].bar(short_labels, drops, color=bar_colors, edgecolor="#1E293B", linewidth=0.7)
    axes[0].set_title("Liczba przerwanych połączeń\n(mniej = lepiej)", fontsize=11, fontweight="bold")
    axes[0].set_ylabel("Przerwane połączenia (RLF)", fontsize=10)
    axes[0].grid(axis="y", linestyle=":", alpha=0.6)
    for b in bars_a:
        val = int(b.get_height())
        axes[0].annotate(f"{val}", (b.get_x() + b.get_width() / 2, val), xytext=(0, 4), textcoords="offset points", ha="center", fontweight="bold", fontsize=10)
    axes[0].set_ylim(0, max(drops) * 1.22 + 2)

    # Panel B: Średni SINR oraz 10. percentyl SINR na krawędziach
    avg_sinrs = [s.avg_sinr_db for s in summaries]
    bars_b = axes[1].bar(short_labels, avg_sinrs, color=bar_colors, edgecolor="#1E293B", linewidth=0.7)
    axes[1].set_title("Średnia jakość kanału SINR\n(więcej = lepiej)", fontsize=11, fontweight="bold")
    axes[1].set_ylabel("Średni SINR [dB]", fontsize=10)
    axes[1].grid(axis="y", linestyle=":", alpha=0.6)
    for b in bars_b:
        val = b.get_height()
        axes[1].annotate(f"{val:.1f} dB", (b.get_x() + b.get_width() / 2, max(0.0, val)), xytext=(0, 4), textcoords="offset points", ha="center", fontweight="bold", fontsize=9.5)
    axes[1].set_ylim(min(0.0, min(avg_sinrs) - 2), max(avg_sinrs) * 1.24 + 1)

    # Panel C: Średni pobór mocy radiowej całej sieci [W]
    watts = [s.avg_total_power_watts for s in summaries]
    bars_c = axes[2].bar(short_labels, watts, color=bar_colors, edgecolor="#1E293B", linewidth=0.7)
    axes[2].set_title("Całkowita moc nadawania 7 stacji\n(oszczędność energii i zakłóceń)", fontsize=11, fontweight="bold")
    axes[2].set_ylabel("Suma mocy radiowej [W]", fontsize=10)
    axes[2].grid(axis="y", linestyle=":", alpha=0.6)
    for b in bars_c:
        val = b.get_height()
        axes[2].annotate(f"{val:.1f} W", (b.get_x() + b.get_width() / 2, val), xytext=(0, 4), textcoords="offset points", ha="center", fontweight="bold", fontsize=9.5)
    axes[2].set_ylim(0, max(watts) * 1.22 + 5)

    for ax in axes:
        ax.tick_params(axis="x", labelsize=8.6)

    fig.suptitle("Porównanie jakości obsługi (QoS) dla konfiguracji ręcznej, naiwnej oraz SON (200 kroków, 60 UE)", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    p3 = os.path.join(charts_dir, "03_porownanie_zerwanych_polaczen.png")
    fig.savefig(p3, bbox_inches="tight")
    plt.close(fig)
    generated.append(p3)

    # ==========================================================================
    # WYKRES 4: Dynamika mocy stacji gNB w SON oraz skumulowane zerwania połączeń
    # ==========================================================================
    fig, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(12.8, 4.9), dpi=300)

    son_hist = sim_son.history
    t_steps = [m.step for m in son_hist]
    station_styles = [
        ("gNB-1", "gNB-1 (Śródmieście Rynek — duży ruch)", "#DC2626", 2.2),
        ("gNB-3", "gNB-3 (Dworzec Wsch. — średni ruch)", "#D97706", 2.0),
        ("gNB-2", "gNB-2 (Biurowiec — wyciszanie zakłóceń!)", "#0284C7", 2.0),
        ("gNB-4", "gNB-4 (Pasaż Płd. — wyciszanie zakłóceń!)", "#7C3AED", 1.9),
        ("gNB-6", "gNB-6 (Przedmieścia Makro — daleki zasięg)", "#16A34A", 2.1),
    ]
    for sid, lbl, col, lw in station_styles:
        ax_left.plot(t_steps, [m.station_powers_dbm[sid] for m in son_hist], label=lbl, color=col, linewidth=lw)

    ax_left.set_title("Adaptacja mocy nadawania wybranych stacji w algorytmie SON", fontsize=11.2, fontweight="bold")
    ax_left.set_xlabel("Krok symulacji [s]", fontsize=10)
    ax_left.set_ylabel("Moc nadawania gNB [dBm]", fontsize=10)
    ax_left.set_ylim(29, 47.5)
    ax_left.grid(True, linestyle=":", alpha=0.6)
    ax_left.legend(loc="lower right", fontsize=8.3, frameon=True)

    # Prawy panel: Skumulowana liczba przerwanych połączeń w czasie
    series_cfg = [
        ("manual_high", "Ręczna — wysoka moc (46 dBm)", "#DC2626", "-"),
        ("manual_low", "Ręczna — niska moc (31 dBm)", "#D97706", "--"),
        ("naive_rule", "Naiwna reguła (wyrównywanie)", "#64748B", "-."),
        ("adaptive_son", "Algorytm SON (adaptacyjny)", "#16A34A", "-"),
    ]
    for key, lbl, col, ls in series_cfg:
        sim_item = results_bundle["normal_sims"][key]
        cum = []
        acc = 0
        for m in sim_item.history:
            acc += m.dropped_calls_step
            cum.append(acc)
        ax_right.plot(t_steps, cum, label=f"{lbl} (razem: {acc})", color=col, linestyle=ls, linewidth=2.3)

    ax_right.set_title("Skumulowana liczba przerwanych połączeń w funkcji czasu", fontsize=11.2, fontweight="bold")
    ax_right.set_xlabel("Krok symulacji [s]", fontsize=10)
    ax_right.set_ylabel("Łączna liczba zerwanych połączeń", fontsize=10)
    ax_right.grid(True, linestyle=":", alpha=0.6)
    ax_right.legend(loc="upper left", fontsize=8.8, frameon=True)

    fig.tight_layout()
    p4 = os.path.join(charts_dir, "04_dynamika_mocy_i_interferencji.png")
    fig.savefig(p4, bbox_inches="tight")
    plt.close(fig)
    generated.append(p4)

    # ==========================================================================
    # WYKRES 5: Scenariusz awarii stacji gNB-3 w kroku 100 — Self-Healing (COC)
    # ==========================================================================
    sim_out_man: CellularNetworkSimulator = results_bundle["outage_sims"]["manual_mid_outage"]
    sim_out_son: CellularNetworkSimulator = results_bundle["outage_sims"]["adaptive_son_outage"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 4.8), dpi=300)
    t_out = [m.step for m in sim_out_son.history]

    # Panel lewy: Skoordynowana reakcja mocy sąsiadów po awarii gNB-3 w kroku 100
    ax1.axvline(100, color="#DC2626", linestyle="--", linewidth=1.8, label="Krok 100: Awaria stacji gNB-3!")
    ax1.plot(t_out, [m.station_powers_dbm["gNB-2"] for m in sim_out_son.history], label="gNB-2 (Główny kompensator COC — wzrost mocy!)", color="#16A34A", linewidth=2.3)
    ax1.plot(t_out, [m.station_powers_dbm["gNB-1"] for m in sim_out_son.history], label="gNB-1 (Redukcja mocy — ustąpienie pasma)", color="#0284C7", linewidth=2.0)
    ax1.plot(t_out, [m.station_powers_dbm["gNB-4"] for m in sim_out_son.history], label="gNB-4 (Wyciszenie zakłóceń tła)", color="#7C3AED", linewidth=2.0)
    ax1.set_title("Samonaprawa (Self-Healing): Koordynacja sąsiadów po awarii gNB-3", fontsize=10.8, fontweight="bold")
    ax1.set_xlabel("Krok symulacji [s]", fontsize=10)
    ax1.set_ylabel("Moc nadawania sąsiednich stacji [dBm]", fontsize=10)
    ax1.set_ylim(30, 47.5)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="lower right", fontsize=8.5, frameon=True)

    # Panel prawy: Zerwane połączenia po awarii stacji (Ręczna vs SON)
    cum_man, cum_son = [], []
    a_m, a_s = 0, 0
    for mm, ms in zip(sim_out_man.history, sim_out_son.history):
        a_m += mm.dropped_calls_step
        a_s += ms.dropped_calls_step
        cum_man.append(a_m)
        cum_son.append(a_s)

    ax2.axvline(100, color="#DC2626", linestyle="--", linewidth=1.8, label="Krok 100: Awaria stacji gNB-3")
    ax2.plot(t_out, cum_man, color="#DC2626", linewidth=2.4, label=f"Konfiguracja ręczna — brak reakcji (zerwane: {a_m})")
    ax2.plot(t_out, cum_son, color="#16A34A", linewidth=2.4, label=f"Algorytm SON — Self-Healing COC (zerwane: {a_s})")
    ax2.set_title("Skutek awarii gNB-3: Liczba przerwanych połączeń (Ręczna vs SON)", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Krok symulacji [s]", fontsize=10)
    ax2.set_ylabel("Skumulowana liczba zerwanych połączeń", fontsize=10)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(loc="upper left", fontsize=8.8, frameon=True)

    fig.tight_layout()
    p5 = os.path.join(charts_dir, "05_samonaprawa_awaria_stacji.png")
    fig.savefig(p5, bbox_inches="tight")
    plt.close(fig)
    generated.append(p5)

    return generated
