# Analiza wyników eksperymentalnych (`docs/analiza_wynikow.md`)

> Dokument przygotowany przez sekcję Eksperymentów i QA (**Nazarii Lozynskyi**, **Taras Lutsenko**).

Wszystkie porównywane strategie zostały przetestowane na **identycznych trajektoriach ruchu 60 użytkowników** w czasie **200 sekund** (`seed=42`), co gwarantuje obiektywne porównanie A/B.

---

## 1. Scenariusz A — Normalna praca sieci w mieście (gęste centrum + przedmieścia)

| Strategia | Zerwane połączenia | Średni SINR | SINR brzegowy (P10) | Śr. interferencja | Liczba handoverów | Całkowita moc [W] | Dostępność |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Ręczna — wysoka moc (46 dBm)** | **52** | 11,95 dB | 1,59 dB | -61,04 dBm | 23 | 278,68 W | 96,24% |
| **Ręczna — niska moc (31 dBm)** | **24** | 13,90 dB | 1,52 dB | -79,56 dBm | 70 | 8,81 W | 95,21% |
| **Naiwna reguła (wyrównywanie)** | **11** | 13,68 dB | 3,06 dB | -66,46 dBm | 64 | 136,22 W | 99,38% |
| **Algorytm SON (adaptacyjny)** | **2** | **16,12 dB** | **4,85 dB** | **-73,41 dBm** | **70** | **57,23 W** | **99,93%** |

### Interpretacja inżynierska wyników Scenariusza A
1. **Dlaczego ręczna wysoka moc (`46 dBm`) wypadła najgorzej (52 zerwania)?**
   Nadawanie z pełną mocą ~40 W przez każdą z czterech blisko położonych stacji śródmiejskich (`gNB-1..gNB-4`) wywołuje gwałtowny wzrost interferencji współkanałowej (średnio aż `-61,0 dBm` — ponad `12 dB`, czyli **16 razy więcej mocy zakłócającej** niż w algorytmie SON!). W strefach pomiędzy masztami w centrum sygnały kilku stacji nakładają się z podobną siłą (*pilot pollution*), spychając SINR poniżej progu `-4,0 dB`.
2. **Dlaczego ręczna niska moc (`31 dBm`) również powoduje dużo zerwań (24 zerwania)?**
   W gęstym centrum interferencje znikają, ale na rozległych przedmieściach (`gNB-5`, `gNB-6`, `gNB-7`) w odległości `> 600 m` od masztu moc sygnału RSRP spada poniżej czułości odbiornika (`-85,5 dBm`). Powstają rozległe dziury zasięgowe, przez które dostępność sieci spada do `95,21%`.
3. **Dlaczego naiwna reguła z zajęć wprowadzających daje wynik pośredni (11 zerwań)?**
   Reguła wyrównuje moce wszystkich stacji wokół ich początkowej średniej (`~42,9 dBm`), zużywając `136,2 W`. Eliminuje skrajne przesterowanie `46 dBm`, ale nadal utrzymuje zbyt wysoką moc na mało obciążonych stacjach biurowych w centrum.
4. **Skąd wynika przewaga algorytmu SON (tylko 2 zerwania, 99,93% dostępności)?**
   SON różnicuje rolę stacji w zależności od ich otoczenia i obciążenia: wycisza słabo obciążone stacje w centrum (np. `gNB-4` do `34,0 dBm`), utrzymuje optymalne `38,5–39,8 dBm` na zatłoczonym Rynku i Dworcu, a jednocześnie zasila makrokomórki podmiejskie mocą `39,5–43,8 dBm` tam, gdzie użytkownicy są daleko od masztu. Średni SINR rośnie o **+4,17 dB**, a zużycie mocy spada niemal **5-krotnie** (`57,2 W` zamiast `278,7 W`).

---

## 2. Scenariusz B — Awaria stacji bazowej `gNB-3` w 100. sekundzie (*Self-Healing*)

W drugim eksperymencie sprawdziliśmy odporność sieci na nagłe wyłączenie stacji `gNB-3` (obsługującej rejon Dworca Wschodniego) dokładnie w połowie symulacji (`krok 100/200`):

| Strategia | Zerwane połączenia | Średni SINR | SINR brzegowy (P10) | Pobór mocy [W] | Dostępność usługi |
|---|---:|---:|---:|---:|---:|
| **Ręczna (stała 44 dBm) — brak reakcji** | **36** | 11,79 dB | -0,01 dB | 163,15 W | 94,19% |
| **Algorytm SON (Self-Healing COC)** | **6** | **13,81 dB** | **+2,50 dB** | **54,52 W** | **99,80%** |

### Interpretacja mechanizmu samonaprawy (COC)
- W konfiguracji ręcznej po wyłączeniu `gNB-3` w jej dawnym obszarze spotykają się równe, silne sygnały pozostałych stacji nadających po `44 dBm` — brak wyraźnej stacji dominującej powoduje ciągłe zrywanie połączeń (36 zerwań, spadek P10 SINR do `-0,01 dB`).
- W algorytmie SON w kroku 100 sąsiedzi natychmiast wykrywają brak sygnału `gNB-3`: stacja `gNB-2` przejmuje rolę **dominującego kompensatora** (podnosi moc do `40,9 dBm` i zwiększa offset `CIO` do `+3,0 dB`), natomiast `gNB-1` i `gNB-4` obniżają moc do `36,8 dBm` oraz `32,5 dBm`, oczyszczając pasmo z zakłóceń. Dzięki temu telefony pasażerów przy dworcu przełączają się płynnie w oknie ratunkowym `T311 (3 s)` — liczba zerwanych połączeń jest **6-krotnie mniejsza** (6 zamiast 36).
