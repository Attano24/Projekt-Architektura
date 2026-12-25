# Samoorganizująca się sieć komórkowa (SON) — Model i Symulator 5G

> **Przedmiot:** Architektura systemów telekomunikacyjnych  
> **Temat 3:** Samoorganizująca się sieć komórkowa (SON)  
> **Technologia:** Python 3 (biblioteka standardowa + wykresy `matplotlib`) oraz Microsoft Excel (`.xlsx`)

---

## 1. Wprowadzenie i wyjaśnienie pojęć (przy pierwszym użyciu)

Współczesne sieci komórkowe piątej generacji (**5G** — standard sieci mobilnych opracowany przez organizację standaryzacyjną **3GPP**, *3rd Generation Partnership Project*) składają się z tysięcy nadajników nazywanych **stacjami bazowymi gNB** (*next-generation Node B* — urządzenie radiowe komunikujące się bezpośrednio z telefonami użytkowników). Ponieważ sąsiednie stacje pracują w tym samym paśmie częstotliwości, ich sygnały wzajemnie się zakłócają — zjawisko to nosi nazwę **interferencji** (*interference*). Dodatkowo użytkownicy wyposażeni w **terminale UE** (*User Equipment* — smartfony, modemy w pojazdach) przemieszczają się po mieście, co wymaga płynnego przełączania aktywnej rozmowy między stacjami, czyli procedury **handover** (przekazania połączenia).

Ręczne dobieranie mocy każdej stacji jest w dużej sieci nieefektywne: zbyt duża moc wywołuje silne interferencje w gęstym centrum miasta, a zbyt mała tworzy dziury zasięgowe na przedmieściach. Rozwiązaniem jest **SON** (*Self-Organizing Network* — sieć samoorganizująca się), czyli architektura, w której stacje bazowe automatycznie się konfigurują (*Self-Configuration*), optymalizują moc nadawania i granice komórek (*Self-Optimization*) oraz kompensują skutki awarii sąsiadów (*Self-Healing*).

---

## 2. Skład zespołu i podział ról (11 osób)

Projekt został zrealizowany z podziałem na dwuosobowe sekcje odpowiedzialności (modelowanie, implementacja, analiza wyników, dokumentacja i prezentacja), przy czym każdy członek zespołu rozumie działanie całego systemu:

| Sekcja projektowa | Członkowie zespołu | Zakres odpowiedzialności i artefakty |
|---|---|---|
| **1. Lider Zespołu i Architektura Modelu** | **Dmytro Lozynskyi** | Koordynacja zespołu, repozytorium Git, spójność parametrów radiowych 5G oraz integracja modułów. |
| **2. Model Wprowadzający (Arkusz Excel)** | **Bartłomiej Paczesny**, **Kamil Kumszczyński** | Budowa modelu 200 kroków dla 3 stacji A/B/C (`excel/Model_Wprowadzajacy_SON_200_krokow.xlsx`), analiza falowania mocy. |
| **3. Model Fizyczny Sieci 2D i Mobilność** | **Denys Melnyk**, **Dmytro Medyk** | Implementacja propagacji radiowej, interferencji, stosunku sygnału do szumu i zakłóceń (**SINR**) oraz procedury Handover (`src/network_model.py`). |
| **4. Implementacja Algorytmu SON** | **Hleb Malynkin**, **Maksym Kuznietsov** | Implementacja regulatora ręcznego, reguły naiwnej oraz adaptacyjnego kontrolera SON z samonaprawą (`src/son_controller.py`). |
| **5. Eksperymenty Porównawcze i Wykresy** | **Nazarii Lozynskyi**, **Taras Lutsenko** | Scenariusze testowe (`src/experiments.py`), wizualizacje 300 DPI (`src/plots.py`), testy jednostkowe (`tests/test_son_simulation.py`). |
| **6. Dokumentacja Techniczna i Prezentacja** | **Daryna Moiseieva**, **Tymon Mickiewicz** | Słownik pojęć, dziennik decyzji (`dziennik.md`), raport końcowy Word (`.docx`) oraz prezentacja PowerPoint (`.pptx`). |

---

## 3. Najważniejsze wyniki porównawcze (200 kroków, 60 mobilnych UE, 7 stacji gNB)

### Scenariusz A — Normalna praca sieci miejsko-podmiejskiej
| Strategia konfiguracji | Przerwane połączenia | Średni SINR [dB] | SINR na brzegu (P10) | Śr. interferencja | Pobór mocy 7 stacji | Dostępność usługi |
|---|---:|---:|---:|---:|---:|---:|
| **Ręczna — wysoka moc (46 dBm)** | **52** | 11,95 dB | 1,59 dB | -61,0 dBm | 278,7 W | 96,24% |
| **Ręczna — niska moc (31 dBm)** | **24** | 13,90 dB | 1,52 dB | -79,6 dBm | 8,8 W | 95,21% |
| **Naiwna reguła (wyrównywanie)** | **11** | 13,68 dB | 3,06 dB | -66,5 dBm | 136,2 W | 99,38% |
| **Algorytm SON (adaptacyjny)** | **2** | **16,12 dB** | **4,85 dB** | **-73,4 dBm** | **57,2 W** | **99,93%** |

> **Wniosek:** Algorytm SON zmniejszył liczbę przerwanych połączeń o **96%** względem ręcznej konfiguracji wysokiej mocy (z 52 do 2) oraz o **92%** względem ręcznej niskiej mocy (z 24 do 2), zużywając przy tym o **79% mniej energii radiowej** niż nastawa maksymalna.

### Scenariusz B — Nagła awaria stacji wschodniej `gNB-3` w 100. sekundzie (*Self-Healing*)
| Strategia konfiguracji | Przerwane połączenia | Średni SINR [dB] | SINR na brzegu (P10) | Dostępność usługi |
|---|---:|---:|---:|---:|
| **Konfiguracja ręczna (stała 44 dBm — brak reakcji)** | **36** | 11,79 dB | -0,01 dB | 94,19% |
| **Algorytm SON (samonaprawa — kompensacja COC)** | **6** | **13,81 dB** | **+2,50 dB** | **99,80%** |

---

## 4. Struktura projektu

```text
Projekt Telekomunikacja/
├── README.md                                        # Opis projektu, wyniki i instrukcja uruchomienia
├── dziennik.md                                      # Dziennik decyzji projektowych zespołu
├── requirements.txt                                 # Pakiety do wykresów i arkusza (matplotlib, openpyxl)
├── run_simulation.py                                # Skrypt główny uruchamiający symulacje i wykresy
├── excel/
│   └── Model_Wprowadzajacy_SON_200_krokow.xlsx      # Arkusz Excel z zajęć wprowadzających (formuły + wykres)
├── src/
│   ├── network_model.py                             # Model fizyczny 2D: gNB, UE, tłumienie, SINR, Handover, RLF
│   ├── son_controller.py                            # Kontrolery: Ręczny, Naiwny oraz Adaptacyjny SON
│   ├── experiments.py                               # Scenariusze porównawcze i eksport CSV / JSON
│   └── plots.py                                     # Generator 5 przejrzystych diagramów PNG (300 DPI)
├── tests/
│   └── test_son_simulation.py                       # Zestaw 6 testów weryfikacyjnych (unittest)
├── results/
│   ├── summary_normal.csv                           # Tabela wyników Scenariusza A
│   ├── summary_outage.csv                           # Tabela wyników Scenariusza B (awaria stacji)
│   ├── timeseries_comparison.csv                    # Przebiegi czasowe krok po kroku (1..200)
│   ├── experiment_results.json                      # Pełny zapis metryk eksperymentów
│   └── charts/                                      # Wygenerowane diagramy PNG do raportu i prezentacji
└── docs/
    ├── slownik_pojec.md                             # Słownik pojęć telekomunikacyjnych wyjaśnionych od podstaw
    ├── opis_algorytmu_SON.md                        # Opis modelu matematycznego i reguł sterowania SON
    ├── analiza_wynikow.md                           # Szczegółowa interpretacja wykresów i eksperymentów
    ├── Dokumentacja_Projektu_SON.docx               # Pełny raport końcowy (Microsoft Word)
    └── Prezentacja_SON_5G.pptx                      # Prezentacja końcowa — 12 slajdów z diagramami (PowerPoint)
```

---

## 5. Instrukcja uruchomienia

Rdzeń symulatora oraz testy jednostkowe nie wymagają żadnych zewnętrznych bibliotek (działają na standardowym Pythonie 3.10+ na Windows, Linux i macOS):

```bash
# 1. (Opcjonalnie) instalacja matplotlib do ponownego wygenerowania wykresów PNG:
pip install -r requirements.txt

# 2. Uruchomienie symulacji porównawczych (eksport CSV/JSON + 5 wykresów PNG):
python run_simulation.py

# 3. Uruchomienie testów jednostkowych i weryfikacyjnych:
python -m unittest discover -s tests -v
```
