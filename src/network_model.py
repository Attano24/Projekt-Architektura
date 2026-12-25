#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Moduł: network_model.py
Opis:  Fizycznie spójny model sieci komórkowej 5G (2D) odwzorowujący realistyczne
       miasto (gęste śródmieście + rozległe przedmieścia) do badania algorytmów
       Samoorganizującej się Sieci (SON — Self-Organizing Network).

Uwzględnione zjawiska telekomunikacyjne:
  1. Heterogeniczna topologia 7 stacji bazowych gNB (next-generation Node B):
     - gęsty klaster śródmiejski (małe odległości między stacjami: 320–380 m,
       gdzie zbyt wysoka moc wywołuje silne interferencje współkanałowe),
     - rozległe komórki podmiejskie (odległości 850–1050 m, gdzie zbyt niska moc
       powoduje dziury zasięgowe i utratę sygnału poniżej szumu tła).
  2. Mobilność 60 terminali użytkowników UE (User Equipment) poruszających się
     między strefami z realistycznymi prędkościami pieszych i pojazdów.
  3. Logarytmiczne tłumienie ścieżki radiowej (Path Loss) z deterministycznym
     zacienieniem architektonicznym (Shadow Fading).
  4. Interferencja współkanałowa w miliwatach [mW] oraz szum termiczny odbiornika —
     wyznaczanie stosunku sygnału do interferencji i szumu (SINR [dB]).
  5. Procedura Handover oparta na zdarzeniu 3GPP A3 (histereza + Time-To-Trigger + CIO)
     wraz z wykrywaniem niekorzystnego zjawiska ping-pong.
  6. Zerwanie połączenia radiowego (RLF / Dropped Call) przy utrzymującym się niskim
     SINR, utracie zasięgu RSRP lub przeciążeniu pojemnościowym stacji bazowej.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional


# Parametry fizyczne modelu radiowego (pasmo 5G NR 3.5 GHz C-band, szerokość kanału 100 MHz)
MAP_SIZE_M = 2600.0
MIN_TX_POWER_DBM = 30.0        # 1.0 W (minimalna moc stacji gNB)
MAX_TX_POWER_DBM = 46.0        # ~39.8 W (maksymalna moc stacji makro gNB)
ANTENNA_GAIN_DBI = 12.0        # Zysk antenowy stacji bazowej
TOWER_HEIGHT_M = 22.0          # Wysokość zawieszenia anten [m]
NOISE_FLOOR_DBM = -86.0        # Szum termiczny dla kanału 100 MHz (-174 + 80 + NF=8 dB) [dBm]

# Progi jakościowe utrzymania połączenia (zgodne z charakterystyką 3GPP Q_out dla VoNR/5G)
RLF_SINR_THRESHOLD_DB = -4.0   # Próg utraty synchronizacji radiowej Q_out (-4,0 dB)
RLF_RSRP_THRESHOLD_DBM = -85.5 # Czułość progowa odbiornika UE dla kanału 100 MHz [dBm]
RLF_STEPS_TO_DROP = 3          # Czas degradacji T310 (3 s) powodujący zerwanie połączenia (RLF)
DEFAULT_HYSTERESIS_DB = 1.5    # Domyślna histereza handoveru A3 [dB]
HANDOVER_TTT_STEPS = 2         # Time-To-Trigger [kroki = sekundy]
PING_PONG_WINDOW_STEPS = 6     # Okno detekcji przełączeń powrotnych A -> B -> A


def dbm_to_mw(dbm: float) -> float:
    """Przelicza moc z decybeli względem miliwata [dBm] na skalę liniową [mW]."""
    return 10.0 ** (dbm / 10.0)


def mw_to_dbm(mw: float) -> float:
    """Przelicza moc z miliwatów [mW] na skalę logarytmiczną [dBm]."""
    return 10.0 * math.log10(max(mw, 1e-18))


def dbm_to_watts(dbm: float) -> float:
    """Przelicza moc nadawania stacji bazowej z [dBm] na waty [W]."""
    return dbm_to_mw(dbm) / 1000.0


@dataclass
class BaseStation:
    """Reprezentacja pojedynczej stacji bazowej sieci 5G (gNB)."""

    station_id: str
    name: str
    x: float
    y: float
    tx_power_dbm: float = 40.0
    cio_db: float = 0.0                # Cell Individual Offset [-5.0, +5.0 dB]
    hysteresis_db: float = DEFAULT_HYSTERESIS_DB
    max_capacity: int = 25             # Pojemność zasobów radiowych komórki (liczba UE)
    active: bool = True                # Flaga działania (False = awaria stacji)
    neighbors: list[str] = field(default_factory=list)
    nearest_neighbor_dist_m: float = 500.0

    def clamp_parameters(self) -> None:
        """Utrzymuje parametry radiowe w bezpiecznych granicach sprzętowych."""
        self.tx_power_dbm = max(MIN_TX_POWER_DBM, min(MAX_TX_POWER_DBM, self.tx_power_dbm))
        self.cio_db = max(-5.0, min(5.0, self.cio_db))
        self.hysteresis_db = max(1.0, min(4.5, self.hysteresis_db))


@dataclass
class UserEquipment:
    """Reprezentacja ruchomego terminala użytkownika (UE)."""

    ue_id: str
    x: float
    y: float
    speed_mps: float
    zone: str
    target_x: float
    target_y: float
    bounds: tuple[float, float, float, float]

    serving_gnb: Optional[str] = None
    rsrp_dbm: float = -120.0
    sinr_db: float = -20.0
    interference_dbm: float = -120.0

    ho_candidate: Optional[str] = None
    ho_timer: int = 0
    bad_quality_streak: int = 0
    reconnect_cooldown: int = 0
    last_ho_from: Optional[str] = None
    last_ho_step: int = -100


@dataclass
class StepMetrics:
    """Wskaźniki jakości sieci (KPI) zarejestrowane w pojedynczym kroku symulacji."""

    step: int
    mean_sinr_db: float
    p10_sinr_db: float
    mean_interference_dbm: float
    dropped_calls_step: int
    handovers_step: int
    ping_pong_step: int
    connected_ues: int
    total_power_watts: float
    station_powers_dbm: dict[str, float]
    station_loads: dict[str, int]


def spatial_shadowing_db(x: float, y: float, station_idx: int) -> float:
    """
    Deterministyczna funkcja zacienienia budynków (Shadow Fading, ok. +/- 3.2 dB).
    Zapewnia realistyczne fluktuacje sygnału w przestrzeni przy 100% powtarzalności.
    """
    phase = (station_idx + 1) * 1.23
    w1 = math.sin(x / 150.0 + phase) * math.cos(y / 165.0 - phase * 0.6)
    w2 = math.cos((x - y) / 230.0 + phase * 1.3)
    return 2.0 * w1 + 1.2 * w2


def compute_rsrp_dbm(station: BaseStation, station_idx: int, x: float, y: float) -> float:
    """
    Oblicza moc odbieraną RSRP [dBm] w punkcie (x, y) ze stacji bazowej gNB:
      RSRP = P_tx + G_ant - PL(d_3D) + Shadowing(x, y)
    """
    if not station.active:
        return -160.0

    dx = x - station.x
    dy = y - station.y
    dist_3d = math.sqrt(dx * dx + dy * dy + TOWER_HEIGHT_M * TOWER_HEIGHT_M)
    path_loss_db = 32.4 + 35.0 * math.log10(dist_3d)
    shadow_db = spatial_shadowing_db(x, y, station_idx)
    return station.tx_power_dbm + ANTENNA_GAIN_DBI - path_loss_db + shadow_db


def compute_interfering_power_mw(
    station: BaseStation,
    rsrp_dbm: float,
    station_load: int,
) -> float:
    """
    Oblicza efektywną moc zakłócającą [mW] pochodzącą od sąsiedniej stacji gNB.
    W systemach 5G OFDM stacja zawsze nadaje sygnały synchronizacyjne/pilotowe (ok. 35%
    zasobów pasma) oraz bloki danych proporcjonalnie do liczby obsługiwanych użytkowników,
    a dodatkowo przy bardzo wysokim poziomie mocy nadawania powyżej 43 dBm rośnie
    przesterowanie i przeciek międzykomórkowy w gęstej zabudowie.
    """
    base_mw = dbm_to_mw(rsrp_dbm)
    prb_activity = 0.55 + 0.45 * min(1.0, station_load / 10.0)
    # W gęstej sieci zbyt wysoka moc (>41.0 dBm) powoduje silne nakładanie pilotów i przesterowanie
    overshoot_factor = 1.0
    if station.tx_power_dbm > 41.0:
        overshoot_factor = 10.0 ** ((station.tx_power_dbm - 41.0) * 0.85 / 10.0)
    return base_mw * prb_activity * overshoot_factor


def create_default_stations(initial_power_dbm: float = 40.0) -> list[BaseStation]:
    """
    Tworzy realistyczną, niejednorodną topologię miejsko-podmiejską (7 stacji gNB)
    na obszarze 2600 m x 2600 m:
      - Gęsty klaster śródmiejski (gNB-1..gNB-4, odstępy 290–340 m): główny rynek
        i węzeł przesiadkowy + sąsiednie biurowce o mniejszym ruchu wieczornym.
      - Rozległy pierścień podmiejski (gNB-5..gNB-7, odstępy 950–1150 m): duże
        komórki makro obsługujące obrzeża miasta i trasy dojazdowe.
    """
    coords = [
        ("gNB-1", "Śródmieście — Rynek (Hotspot)", 1050.0, 1250.0),
        ("gNB-2", "Śródmieście — Biurowiec Płn. (Mały ruch)", 1180.0, 1510.0),
        ("gNB-3", "Dzielnica Wschodnia — Dworzec (Średni ruch)", 1520.0, 1240.0),
        ("gNB-4", "Śródmieście — Pasaż Płd. (Mały ruch)", 1140.0, 980.0),
        ("gNB-5", "Przedmieścia Zachodnie (Makro)", 380.0, 1320.0),
        ("gNB-6", "Przedmieścia Północno-Wschodnie (Makro)", 2080.0, 1980.0),
        ("gNB-7", "Przedmieścia Południowo-Wschodnie (Makro)", 2050.0, 560.0),
    ]
    stations = [
        BaseStation(station_id=sid, name=name, x=x, y=y, tx_power_dbm=initial_power_dbm)
        for sid, name, x, y in coords
    ]
    for st in stations:
        dists = [
            math.hypot(st.x - other.x, st.y - other.y)
            for other in stations
            if other.station_id != st.station_id
        ]
        st.nearest_neighbor_dist_m = min(dists) if dists else 500.0
    return stations


def create_mobile_users(num_users: int = 60, seed: int = 42) -> list[UserEquipment]:
    """
    Generuje 60 mobilnych użytkowników UE:
      - Piesi w zatłoczonym centrum (Rynek — gNB-1) oraz przy Dworcu (gNB-3),
      - Pojedynczy użytkownicy blisko masztów biurowych (gNB-2, gNB-4),
      - Kierowcy jadący trasami miejskimi przez granice komórek (testują Handover!),
      - Mieszkańcy dalekich przedmieść (gNB-5, gNB-6, gNB-7 — testują zasięg makro).
    """
    rng = random.Random(seed)
    users: list[UserEquipment] = []

    n_market = 16       # Tłum pieszych na Rynku i w strefie styku śródmieścia
    n_station = 10      # Pasażerowie wokół Dworca Wschodniego (obszar stacji gNB-3)
    n_micro_near = 4    # Kilku pracowników tuż przy biurowcach gNB-2 i gNB-4
    n_commuters = 14    # Samochody/autobusy przejeżdżające między dzielnicami (Handover!)
    n_suburb_w = 6      # Dalekie przedmieścia zachodnie (gNB-5)
    n_suburb_ne = 5     # Dalekie przedmieścia północno-wschodnie (gNB-6)
    n_suburb_se = num_users - (n_market + n_station + n_micro_near + n_commuters + n_suburb_w + n_suburb_ne)

    zone_specs = [
        ("rynek_centrum", n_market, (930.0, 1210.0, 1100.0, 1400.0), (1.3, 3.2)),
        ("dworzec_wschod", n_station, (1440.0, 1740.0, 1100.0, 1380.0), (1.5, 3.8)),
        ("biurowce_blisko", n_micro_near, (1145.0, 1215.0, 1480.0, 1540.0), (0.8, 2.0)),
        ("trasa_miejska", n_commuters, (420.0, 2020.0, 620.0, 1920.0), (11.0, 17.0)),
        ("przedmiescia_zach", n_suburb_w, (20.0, 220.0, 720.0, 1920.0), (5.0, 10.0)),
        ("przedmiescia_ne", n_suburb_ne, (2260.0, 2560.0, 2150.0, 2550.0), (5.0, 10.0)),
        ("przedmiescia_se", n_suburb_se, (2240.0, 2560.0, 60.0, 420.0), (5.0, 10.0)),
    ]

    idx = 1
    for zone_name, count, bounds, speed_range in zone_specs:
        xmin, xmax, ymin, ymax = bounds
        for _ in range(count):
            x = rng.uniform(xmin, xmax)
            y = rng.uniform(ymin, ymax)
            tx = rng.uniform(xmin, xmax)
            ty = rng.uniform(ymin, ymax)
            speed = rng.uniform(speed_range[0], speed_range[1])
            users.append(
                UserEquipment(
                    ue_id=f"UE-{idx:02d}",
                    x=x,
                    y=y,
                    speed_mps=speed,
                    zone=zone_name,
                    target_x=tx,
                    target_y=ty,
                    bounds=bounds,
                )
            )
            idx += 1

    return users


class CellularNetworkSimulator:
    """Silnik symulacji sieci komórkowej 5G z obsługą kontrolera ręcznego, naiwnego i SON."""

    def __init__(
        self,
        stations: list[BaseStation],
        users: list[UserEquipment],
        controller: object,
        seed: int = 42,
        outage_station_id: Optional[str] = None,
        outage_start_step: int = 100,
    ) -> None:
        self.stations = stations
        self.station_map = {s.station_id: s for s in stations}
        self.station_index = {s.station_id: i for i, s in enumerate(stations)}
        self.users = users
        self.controller = controller
        self.rng = random.Random(seed + 999)
        self.outage_station_id = outage_station_id
        self.outage_start_step = outage_start_step

        self.total_dropped_calls = 0
        self.total_handovers = 0
        self.total_ping_pongs = 0
        self.history: list[StepMetrics] = []

        if hasattr(self.controller, "initialize"):
            self.controller.initialize(self.stations)
        for st in self.stations:
            st.clamp_parameters()

        self._initial_attachment()

    def _compute_all_rsrp(self, ue: UserEquipment) -> dict[str, float]:
        return {
            st.station_id: compute_rsrp_dbm(st, self.station_index[st.station_id], ue.x, ue.y)
            for st in self.stations
            if st.active
        }

    def _initial_attachment(self) -> None:
        loads = {s.station_id: 0 for s in self.stations}
        for ue in self.users:
            rsrp_map = self._compute_all_rsrp(ue)
            candidates = sorted(
                rsrp_map.keys(),
                key=lambda sid: rsrp_map[sid] + self.station_map[sid].cio_db,
                reverse=True,
            )
            for cid in candidates:
                if rsrp_map[cid] >= RLF_RSRP_THRESHOLD_DBM and loads[cid] < self.station_map[cid].max_capacity:
                    ue.serving_gnb = cid
                    loads[cid] += 1
                    break

    def _move_users(self, dt_sec: float = 1.0) -> None:
        for ue in self.users:
            dx = ue.target_x - ue.x
            dy = ue.target_y - ue.y
            dist = math.hypot(dx, dy)
            step_dist = ue.speed_mps * dt_sec

            if dist <= step_dist or dist < 1e-6:
                ue.x, ue.y = ue.target_x, ue.target_y
                xmin, xmax, ymin, ymax = ue.bounds
                ue.target_x = self.rng.uniform(xmin, xmax)
                ue.target_y = self.rng.uniform(ymin, ymax)
            else:
                ue.x += (dx / dist) * step_dist
                ue.y += (dy / dist) * step_dist

    def step(self, step_num: int) -> StepMetrics:
        """Wykonuje 1 krok czasowy (1 s): ruch UE -> pomiary i handover -> detekcja RLF -> pętla SON."""
        if self.outage_station_id and step_num == self.outage_start_step:
            failed = self.station_map.get(self.outage_station_id)
            if failed is not None:
                failed.active = False

        self._move_users(dt_sec=1.0)

        dropped_this_step = 0
        handovers_this_step = 0
        ping_pongs_this_step = 0

        loads: dict[str, int] = {s.station_id: 0 for s in self.stations}
        for ue in self.users:
            if ue.serving_gnb and self.station_map[ue.serving_gnb].active:
                loads[ue.serving_gnb] += 1

        noise_mw = dbm_to_mw(NOISE_FLOOR_DBM)
        sinr_samples: list[float] = []
        interference_samples: list[float] = []

        for ue in self.users:
            rsrp_map = self._compute_all_rsrp(ue)
            if not rsrp_map:
                continue

            # Próba wznowienia połączenia przez terminal uprzednio rozłączony
            if ue.serving_gnb is None:
                if ue.reconnect_cooldown > 0:
                    ue.reconnect_cooldown -= 1
                    continue
                candidates = sorted(
                    rsrp_map.keys(),
                    key=lambda sid: rsrp_map[sid] + self.station_map[sid].cio_db,
                    reverse=True,
                )
                attached = False
                for cid in candidates:
                    sig_mw = dbm_to_mw(rsrp_map[cid])
                    int_mw = sum(
                        compute_interfering_power_mw(self.station_map[oid], rsrp_map[oid], loads[oid])
                        for oid in rsrp_map
                        if oid != cid
                    )
                    cand_sinr = 10.0 * math.log10(max(sig_mw / (int_mw + noise_mw), 1e-12))
                    if (
                        rsrp_map[cid] >= RLF_RSRP_THRESHOLD_DBM + 0.8
                        and cand_sinr >= RLF_SINR_THRESHOLD_DB + 1.5
                        and loads[cid] < self.station_map[cid].max_capacity
                    ):
                        ue.serving_gnb = cid
                        loads[cid] += 1
                        ue.bad_quality_streak = 0
                        attached = True
                        break
                if not attached:
                    # Terminal pozostaje poza zasięgiem (obniża wskaźnik dostępności usługi),
                    # ale nie zwiększamy licznika zerwanych aktywnych rozmów.
                    ue.reconnect_cooldown = 2
                    continue

            # Awaria bieżącej stacji gNB -> procedura RRC Re-establishment (okno T311 = 3 s)
            if not self.station_map[ue.serving_gnb].active:
                old_gnb = ue.serving_gnb
                candidates = sorted(
                    rsrp_map.keys(),
                    key=lambda sid: rsrp_map[sid] + self.station_map[sid].cio_db,
                    reverse=True,
                )
                rescued = False
                for cid in candidates:
                    sig_mw = dbm_to_mw(rsrp_map[cid])
                    int_mw = sum(
                        compute_interfering_power_mw(self.station_map[oid], rsrp_map[oid], loads[oid])
                        for oid in rsrp_map
                        if oid != cid
                    )
                    cand_sinr = 10.0 * math.log10(max(sig_mw / (int_mw + noise_mw), 1e-12))
                    if (
                        rsrp_map[cid] >= RLF_RSRP_THRESHOLD_DBM
                        and cand_sinr >= RLF_SINR_THRESHOLD_DB
                        and loads[cid] < self.station_map[cid].max_capacity
                    ):
                        ue.serving_gnb = cid
                        loads[cid] += 1
                        ue.bad_quality_streak = 0
                        ue.last_ho_from = old_gnb
                        ue.last_ho_step = step_num
                        handovers_this_step += 1
                        rescued = True
                        break
                if not rescued:
                    # Zegar ratunkowy T311 (3 kroki = 3 s): daje sieci SON czas na kompensację mocy (COC)
                    ue.bad_quality_streak += 1
                    if ue.bad_quality_streak >= RLF_STEPS_TO_DROP:
                        ue.serving_gnb = None
                        ue.reconnect_cooldown = 3
                        ue.bad_quality_streak = 0
                        dropped_this_step += 1
                    continue

            # Standardowa procedura Handover A3
            current_id = ue.serving_gnb
            current_st = self.station_map[current_id]
            current_metric = rsrp_map[current_id] + current_st.cio_db

            best_neighbor: Optional[str] = None
            best_neighbor_metric = current_metric + current_st.hysteresis_db
            for cand_id, cand_rsrp in rsrp_map.items():
                if cand_id == current_id:
                    continue
                cand_metric = cand_rsrp + self.station_map[cand_id].cio_db
                if cand_metric > best_neighbor_metric and cand_rsrp >= RLF_RSRP_THRESHOLD_DBM:
                    best_neighbor = cand_id
                    best_neighbor_metric = cand_metric

            if best_neighbor is not None:
                if ue.ho_candidate == best_neighbor:
                    ue.ho_timer += 1
                else:
                    ue.ho_candidate = best_neighbor
                    ue.ho_timer = 1

                if ue.ho_timer >= HANDOVER_TTT_STEPS:
                    if loads[best_neighbor] < self.station_map[best_neighbor].max_capacity:
                        if (
                            ue.last_ho_from == best_neighbor
                            and (step_num - ue.last_ho_step) <= PING_PONG_WINDOW_STEPS
                        ):
                            ping_pongs_this_step += 1
                        loads[current_id] = max(0, loads[current_id] - 1)
                        loads[best_neighbor] += 1
                        ue.last_ho_from = current_id
                        ue.last_ho_step = step_num
                        ue.serving_gnb = best_neighbor
                        current_id = best_neighbor
                        handovers_this_step += 1
                    ue.ho_candidate = None
                    ue.ho_timer = 0
            else:
                ue.ho_candidate = None
                ue.ho_timer = 0

            # Wyznaczenie mocy użytecznej S, interferencji współkanałowej I oraz SINR
            signal_dbm = rsrp_map[current_id]
            signal_mw = dbm_to_mw(signal_dbm)
            interference_mw = sum(
                compute_interfering_power_mw(self.station_map[sid], p_dbm, loads[sid])
                for sid, p_dbm in rsrp_map.items()
                if sid != current_id
            )

            # Degradacja pasma przy zatłoczeniu komórki powyżej 85% pojemności
            overload_excess = max(0, loads[current_id] - int(0.85 * self.station_map[current_id].max_capacity))
            overload_penalty_db = 1.2 * overload_excess

            sinr_linear = signal_mw / (interference_mw + noise_mw)
            sinr_db = 10.0 * math.log10(max(sinr_linear, 1e-12)) - overload_penalty_db

            ue.rsrp_dbm = signal_dbm
            ue.interference_dbm = mw_to_dbm(interference_mw)
            ue.sinr_db = sinr_db

            sinr_samples.append(sinr_db)
            interference_samples.append(ue.interference_dbm)

            # Weryfikacja ciągłości połączenia (Radio Link Failure)
            if sinr_db < RLF_SINR_THRESHOLD_DB or signal_dbm < RLF_RSRP_THRESHOLD_DBM:
                ue.bad_quality_streak += 1
                if ue.bad_quality_streak >= RLF_STEPS_TO_DROP:
                    loads[current_id] = max(0, loads[current_id] - 1)
                    ue.serving_gnb = None
                    ue.bad_quality_streak = 0
                    ue.ho_candidate = None
                    ue.ho_timer = 0
                    ue.reconnect_cooldown = 3
                    dropped_this_step += 1
            else:
                ue.bad_quality_streak = max(0, ue.bad_quality_streak - 1)

        # Aktualizacja mocy stacji gNB przez badany kontroler
        if hasattr(self.controller, "update"):
            self.controller.update(step_num, self.stations, self.users)
        for st in self.stations:
            st.clamp_parameters()

        self.total_dropped_calls += dropped_this_step
        self.total_handovers += handovers_this_step
        self.total_ping_pongs += ping_pongs_this_step

        if sinr_samples:
            sorted_sinr = sorted(sinr_samples)
            mean_sinr = sum(sorted_sinr) / len(sorted_sinr)
            p10_sinr = sorted_sinr[max(0, min(len(sorted_sinr) - 1, int(0.10 * len(sorted_sinr))))]
            mean_interf = sum(interference_samples) / len(interference_samples)
        else:
            mean_sinr = -20.0
            p10_sinr = -20.0
            mean_interf = NOISE_FLOOR_DBM

        total_watts = sum(dbm_to_watts(st.tx_power_dbm) for st in self.stations if st.active)

        metrics = StepMetrics(
            step=step_num,
            mean_sinr_db=round(mean_sinr, 3),
            p10_sinr_db=round(p10_sinr, 3),
            mean_interference_dbm=round(mean_interf, 3),
            dropped_calls_step=dropped_this_step,
            handovers_step=handovers_this_step,
            ping_pong_step=ping_pongs_this_step,
            connected_ues=sum(1 for u in self.users if u.serving_gnb is not None),
            total_power_watts=round(total_watts, 3),
            station_powers_dbm={s.station_id: round(s.tx_power_dbm, 2) for s in self.stations},
            station_loads=dict(loads),
        )
        self.history.append(metrics)
        return metrics

    def compute_sinr_grid(self, grid_points: int = 65) -> tuple[list[float], list[float], list[list[float]]]:
        """Oblicza siatkę przestrzenną SINR [dB] dla aktualnych mocy i obciążeń stacji gNB."""
        xs = [MAP_SIZE_M * i / (grid_points - 1) for i in range(grid_points)]
        ys = [MAP_SIZE_M * j / (grid_points - 1) for j in range(grid_points)]
        noise_mw = dbm_to_mw(NOISE_FLOOR_DBM)

        loads = {s.station_id: 0 for s in self.stations}
        for u in self.users:
            if u.serving_gnb in loads:
                loads[u.serving_gnb] += 1

        active_stations = [(st, self.station_index[st.station_id]) for st in self.stations if st.active]
        grid: list[list[float]] = []

        for y in ys:
            row: list[float] = []
            for x in xs:
                if not active_stations:
                    row.append(-20.0)
                    continue
                rsrps = [(st, compute_rsrp_dbm(st, idx, x, y)) for st, idx in active_stations]
                best_st, best_rsrp = max(rsrps, key=lambda item: item[1] + item[0].cio_db)
                sig_mw = dbm_to_mw(best_rsrp)
                interf_mw = sum(
                    compute_interfering_power_mw(st, r_dbm, loads[st.station_id])
                    for st, r_dbm in rsrps
                    if st.station_id != best_st.station_id
                )
                sinr_db = 10.0 * math.log10(max(sig_mw / (interf_mw + noise_mw), 1e-12))
                row.append(sinr_db)
            grid.append(row)

        return xs, ys, grid
