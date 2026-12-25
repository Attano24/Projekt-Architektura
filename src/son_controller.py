#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Moduł: son_controller.py
Opis:  Strategie regulacji mocy i mobilności dla stacji bazowych gNB w sieci 5G:
         1. ManualFixedController     — stała ręczna moc na wszystkich stacjach.
         2. NaiveEqualizingController — ślepa reguła cyklicznego wyrównywania mocy
                                        z zajęć wprowadzających (bez pomiarów UE).
         3. AdaptiveSONController     — inteligentny algorytm SON rozróżniający
                                        problem braku zasięgu (niski RSRP -> podnieś moc)
                                        od problemu interferencji w gęstej zabudowie
                                        (wysoki RSRP, niski SINR -> wycisz sąsiadów o małym
                                        obciążeniu, dostosuj CIO i histerezę), wraz z
                                        automatyczną kompensacją awarii stacji (Self-Healing).
"""

from __future__ import annotations

import math
from typing import Optional

from src.network_model import (
    DEFAULT_HYSTERESIS_DB,
    MAX_TX_POWER_DBM,
    MIN_TX_POWER_DBM,
    BaseStation,
    UserEquipment,
)


class ManualFixedController:
    """Konfiguracja ręczna — wszystkie stacje gNB nadają ze stałą, jednakową mocą."""

    def __init__(self, fixed_power_dbm: float = 46.0, label: Optional[str] = None) -> None:
        self.fixed_power_dbm = fixed_power_dbm
        self.name = label or f"Ręczna (stała {fixed_power_dbm:.0f} dBm)"

    def initialize(self, stations: list[BaseStation]) -> None:
        for st in stations:
            st.tx_power_dbm = self.fixed_power_dbm
            st.cio_db = 0.0
            st.hysteresis_db = DEFAULT_HYSTERESIS_DB

    def update(
        self,
        _step: int,
        _stations: list[BaseStation],
        _users: list[UserEquipment],
    ) -> None:
        return


class NaiveEqualizingController:
    """
    Uogólnienie naiwnej reguły z zajęć wprowadzających na N stacji bazowych:
    w każdym kroku stacja o najniższej mocy zwiększa ją o +1,5 dB, a pozostałe
    (N-1) stacji zmniejszają moc tak, by średnia moc sieci pozostawała stała
    (dla 3 stacji: +1,0 / -0,5 dB; dla 7 stacji: +1,5 / -0,25 dB).
    """

    def __init__(self, initial_powers: Optional[list[float]] = None) -> None:
        # Startujemy z typowych, wysokich nastaw fabrycznych stacji makro (średnia ~42.9 dBm):
        # naiwna reguła wyrówna je wokół średniej, lecz nie potrafi obniżyć zakłóceń w śródmieściu!
        self.initial_powers = initial_powers or [40.0, 44.0, 42.0, 45.0, 41.0, 44.0, 44.0]
        self.name = "Naiwna reguła (ślepe wyrównywanie)"

    def initialize(self, stations: list[BaseStation]) -> None:
        for idx, st in enumerate(stations):
            st.tx_power_dbm = self.initial_powers[idx % len(self.initial_powers)]
            st.cio_db = 0.0
            st.hysteresis_db = DEFAULT_HYSTERESIS_DB

    def update(
        self,
        _step: int,
        stations: list[BaseStation],
        _users: list[UserEquipment],
    ) -> None:
        active = [st for st in stations if st.active]
        if len(active) < 2:
            return
        step_up = 1.5
        step_down = step_up / (len(active) - 1)
        min_station = min(active, key=lambda s: (s.tx_power_dbm, s.station_id))
        for st in active:
            if st.station_id == min_station.station_id:
                st.tx_power_dbm += step_up
            else:
                st.tx_power_dbm -= step_down


class AdaptiveSONController:
    """
    Zamknięta pętla sterowania SON (Self-Organizing Network):
      1. Self-Configuration (ANR): automatyczne rozpoznanie gęstości zabudowy (odległości
         do najbliższych sąsiadów ISD) i dobór bazowego profilu mocy (mikrokomórka vs makrokomórka).
      2. Self-Optimization (CCO + ICIC + MLB):
         - Eliminacja „efektu przyjęcia koktajlowego”: stacje w gęstym śródmieściu unikają
           wzajemnego przekrzykiwania się; komórki o małym ruchu wyciszają nadmiarową moc
           do poziomu gwarantującego swoim bliskim użytkownikom czysty sygnał, co o 10–14 dB
           redukuje interferencję w zatłoczonej komórce centralnej!
         - Rozległe komórki podmiejskie utrzymują wysoką moc tylko wtedy, gdy obsługują
           dalekich użytkowników zagrożonych utratą zasięgu (niski RSRP).
         - Dynamiczny offset CIO i podwyższona histereza w gęstym klastrze eliminują
           zjawisko ping-pong handover i równoważą obciążenie.
      3. Self-Healing (COC — Cell Outage Compensation): natychmiastowe wykrycie awarii
         sąsiedniej stacji gNB i podniesienie mocy oraz CIO sąsiadów przejmujących ruch.
    """

    def __init__(self, max_step_db: float = 1.5) -> None:
        self.max_step_db = max_step_db
        self.name = "Algorytm SON (CCO + MLB + COC)"
        self._outage_compensators: dict[str, str] = {}

    def initialize(self, stations: list[BaseStation]) -> None:
        """
        1. Faza Self-Configuration (ANR — Automatic Neighbor Relation):
           Automatyczne wyznaczenie sąsiadów oraz klasy komórki na podstawie geometrii sieci.
        """
        self._outage_compensators.clear()
        for st in stations:
            st.neighbors = [
                other.station_id
                for other in stations
                if other.station_id != st.station_id
                and math.hypot(st.x - other.x, st.y - other.y) <= 980.0
            ]
            # Jeśli najbliższy sąsiad jest bliżej niż 450 m -> gęsty klaster miejski
            if st.nearest_neighbor_dist_m < 450.0:
                st.tx_power_dbm = 37.5
                st.hysteresis_db = 1.5
            else:
                st.tx_power_dbm = 42.5
                st.hysteresis_db = 1.5
            st.cio_db = 0.0

    def update(
        self,
        _step: int,
        stations: list[BaseStation],
        users: list[UserEquipment],
    ) -> None:
        station_map = {st.station_id: st for st in stations}
        ues_by_station: dict[str, list[UserEquipment]] = {st.station_id: [] for st in stations}
        unconnected_ues: list[UserEquipment] = []

        for ue in users:
            if ue.serving_gnb and ue.serving_gnb in ues_by_station:
                ues_by_station[ue.serving_gnb].append(ue)
            else:
                unconnected_ues.append(ue)

        for st in stations:
            if not st.active:
                continue

            served = ues_by_station[st.station_id]
            load_count = len(served)
            load_ratio = load_count / max(1, st.max_capacity)
            is_dense_urban = st.nearest_neighbor_dist_m < 450.0

            failed_neighbors = [
                station_map[nid]
                for nid in st.neighbors
                if nid in station_map and not station_map[nid].active
            ]
            busy_neighbors = [
                station_map[nid]
                for nid in st.neighbors
                if nid in station_map
                and station_map[nid].active
                and len(ues_by_station[nid]) >= 10
            ]

            # Czy w naturalnej strefie tej stacji pojawił się odłączony użytkownik bez zasięgu?
            catchment_radius = 480.0 if is_dense_urban else 620.0
            nearby_stranded = any(
                math.hypot(u.x - st.x, u.y - st.y) <= catchment_radius
                for u in unconnected_ues
            )

            # Wyznaczamy docelową moc nadawania P_target zależną od sytuacji radiowej:
            close_failed = [
                fn for fn in failed_neighbors if math.hypot(st.x - fn.x, st.y - fn.y) <= 650.0
            ]
            if close_failed:
                # --- SELF-HEALING (COC): Bliski sąsiad uległ awarii! ---
                # Wybieramy JEDNEGO dominującego kompensatora (najbliższego sprawnego sąsiada),
                # a pozostałych sąsiadów celowo wyciszamy, aby nie powstał "krzyżowy ogień"
                # czterech równych sygnałów (pilot pollution) w miejscu awarii!
                failed_st = close_failed[0]
                if failed_st.station_id not in self._outage_compensators:
                    cands = [
                        station_map[nid]
                        for nid in failed_st.neighbors
                        if nid in station_map
                        and station_map[nid].active
                        and math.hypot(station_map[nid].x - failed_st.x, station_map[nid].y - failed_st.y) <= 650.0
                        and len(ues_by_station[nid]) <= 10
                    ]
                    if not cands:
                        cands = [
                            station_map[nid]
                            for nid in failed_st.neighbors
                            if nid in station_map and station_map[nid].active
                        ]
                    cands.sort(key=lambda s: math.hypot(s.x - failed_st.x, s.y - failed_st.y))
                    if cands:
                        self._outage_compensators[failed_st.station_id] = cands[0].station_id

                primary_id = self._outage_compensators.get(failed_st.station_id, "")
                if st.station_id == primary_id:
                    target_power = 40.9
                    cio_target = 3.0 if load_count < 21 else 0.5
                elif load_count >= 14:
                    target_power = 36.8
                    cio_target = -1.0
                else:
                    # Drugoplanowy sąsiad wycisza się do 32.5 dBm, dając czysty SINR kompensatorowi!
                    target_power = 32.5
                    cio_target = -1.5
            elif is_dense_urban:
                # --- SELF-OPTIMIZATION w gęstym śródmieściu (ochrona przed interferencją!) ---
                if load_count == 0:
                    target_power = 35.5 if nearby_stranded else 33.5
                    cio_target = 0.5 if busy_neighbors else 0.0
                elif load_count <= 5 and busy_neighbors:
                    # Łagodne wyciszenie stacji o małym ruchu (34–35.5 dBm): wyraźnie zmniejsza
                    # interferencje w zatłoczonej komórce centralnej bez tworzenia zbyt głębokiego progu!
                    min_rsrp = min(u.rsrp_dbm for u in served)
                    needed_boost = (-73.0) - min_rsrp
                    target_power = max(34.0, min(36.0, st.tx_power_dbm + needed_boost))
                    cio_target = -0.3
                else:
                    min_rsrp = min(u.rsrp_dbm for u in served)
                    worst_sinr = min(u.sinr_db for u in served)
                    if min_rsrp < -82.0 or worst_sinr < 1.0:
                        target_power = 39.8
                    else:
                        target_power = 38.5
                    cio_target = -1.8 if load_ratio > 0.78 else 0.3
            else:
                # --- SELF-OPTIMIZATION na rozległych przedmieściach (ochrona przed dziurami zasięgu!) ---
                if load_count == 0 and not nearby_stranded:
                    target_power = 34.0
                    cio_target = 0.0
                elif nearby_stranded:
                    target_power = 44.0
                    cio_target = 1.5
                else:
                    min_rsrp = min(u.rsrp_dbm for u in served)
                    if min_rsrp < -81.5:
                        target_power = 43.8
                    elif min_rsrp < -77.5:
                        target_power = 41.8
                    else:
                        target_power = 39.5
                    cio_target = 0.0

            delta = target_power - st.tx_power_dbm
            delta = max(-self.max_step_db, min(self.max_step_db, delta))
            st.tx_power_dbm += delta
            st.cio_db = 0.65 * st.cio_db + 0.35 * cio_target
            st.clamp_parameters()
