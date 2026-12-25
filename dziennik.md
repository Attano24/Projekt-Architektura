# Dziennik decyzji projektowych (`dziennik.md`)

> **Przedmiot:** Architektura systemów telekomunikacyjnych  
> **Temat 3:** Samoorganizująca się sieć komórkowa (SON)  
> **Zespół (11 osób):** Dmytro Lozynskyi, Bartłomiej Paczesny, Kamil Kumszczyński, Denys Melnyk, Dmytro Medyk, Hleb Malynkin, Maksym Kuznietsov, Nazarii Lozynskyi, Taras Lutsenko, Daryna Moiseieva, Tymon Mickiewicz

---

## Etap 1 — Zajęcia wprowadzające: Model 3 stacji w arkuszu kalkulacyjnym

1. **Parametry modelu arkuszowego (`excel/Model_Wprowadzajacy_SON_200_krokow.xlsx`):**
   - Przyjęto 200 kroków czasowych oraz trzy stacje bazowe o różnych mocach początkowych: **Stacja A = 34,0 dBm**, **Stacja B = 38,5 dBm**, **Stacja C = 43,0 dBm** (gdzie **dBm** to jednostka mocy wyrażona w decybelach względem 1 miliwata; średnia moc układu wynosiła 38,5 dBm).
   - Zastosowano naiwną regułę wyrównywania: w każdym kroku stacja o najmniejszej mocy zwiększa ją o `+1,0 dB`, a dwie pozostałe zmniejszają o `-0,5 dB` (z jednoznacznym rozstrzyganiem remisów `A → B → C`, aby suma zmian `+1 - 0,5 - 0,5 = 0` zachowywała stałą średnią moc układu).
2. **Co pokazał wykres liniowy?**
   - W ciągu pierwszych ~10 kroków skrajne dysproporcje zanikły, a przez pozostałe 190 kroków moce stacji regularnie „falowały” w wąskim przedziale `37,5–39,5 dBm` wokół średniej `38,5 dBm`.
3. **Wnioski zespołu — dlaczego naiwna reguła nie wystarcza w prawdziwej sieci?**
   - *Zaleta względem skrajnej stałej nastawy:* automatycznie likwiduje sytuację, w której jedna stacja została omyłkowo skonfigurowana za słabo, a inna za mocno.
   - *Fundamentalna wada:* reguła jest całkowicie „ślepa” na warunki radiowe i ruch użytkowników! Nie uwzględnia tego, gdzie znajdują się telefony ani jakie mają zakłócenia. W efekcie potrafi obniżyć moc zatłoczonej stacji na rynku miasta i jednocześnie podnieść moc pustej stacji obok, pogarszając jakość połączeń.
4. **Pomysł zespołu na właściwy algorytm SON:**
   - Regulacja musi działać w **pętli sprzężenia zwrotnego** opartej na pomiarach z telefonów: stacje bez użytkowników powinny wyciszać moc (aby nie zakłócać sąsiadów), stacje w gęstym centrum powinny unikać wzajemnego przesterowania, a rozległe stacje na przedmieściach muszą zwiększać moc, gdy użytkownik oddala się na krawędź zasięgu.

---

## Etap 2 — Budowa uproszczonego, realistycznego modelu 2D w Pythonie

 zgodnie ze wskazówką prowadzącego (*„zacząć od prostego modelu i stopniowo dokładać szczegóły”*), rozbudowywaliśmy symulator krok po kroku:
1. **Krok A — Nie równomierna siatka miasta (7 stacji gNB na mapie 2600 m × 2600 m):**
   - Zauważyliśmy ważną własność fizyczną: gdyby wszystkie stacje stały w idealnie równych odstępach i miały tyle samo użytkowników, ręczne ustawienie jednakowej mocy byłoby już symetryczne.
   - W prawdziwym mieście mamy **gęste śródmieście** (`gNB-1..gNB-4`, odstępy `290–470 m`) oraz **rozległe przedmieścia** (`gNB-5..gNB-7`, odstępy `950–1150 m`). To właśnie ta niejednorodność sprawia, że jedna ręczna nastawa mocy zawsze zawodzi (wysoka moc = zakłócenia w centrum; niska moc = brak zasięgu na obrzeżach).
2. **Krok B — Fizyka propagacji i SINR:**
   - Wprowadziliśmy logarytmiczne tłumienie ścieżki radiowej $32{,}4 + 35 \log_{10}(d_{3\text{D}})$ dla pasma 5G 3,5 GHz (szerokość kanału 100 MHz, poziom szumu termicznego `-86,0 dBm`) oraz deterministyczną funkcję zacienienia budynków (`±3,2 dB`), dzięki czemu każde uruchomienie symulacji z tym samym ziarnem (`seed=42`) jest w 100% powtarzalne.
3. **Krok C — Mobilność, Handover i zerwania połączeń:**
   - Dodaliśmy 60 ruchomych użytkowników (piesi na rynku i przy dworcu, kierowcy jadący między dzielnicami z prędkością `11–17 m/s` oraz mieszkańcy obrzeży).
   - Zaimplementowaliśmy realistyczny **Handover** z histerezą (`1,5 dB`) oraz czasem wyzwalania **TTT** (*Time-To-Trigger* = `2 s`), a także licznik zerwań połączeń (**RLF** — *Radio Link Failure*), gdy stosunek sygnału do zakłóceń **SINR** spada poniżej `-4,0 dB` lub moc sygnału **RSRP** poniżej `-85,5 dBm` przez `3` kolejne sekundy.

---

## Etap 3 — Odkrycie i rozwiązanie problemu „przyjęcia koktajlowego” w SON

Podczas testowania pierwszej wersji algorytmu SON natrafiliśmy na dwa pouczające zjawiska inżynierskie:
1. **Efekt przyjęcia koktajlowego (*Cocktail-Party Effect*):**
   - W pierwszej wersji każda stacja, widząc niski SINR u swojego klienta, podnosiła własną moc. W gęstym śródmieściu powodowało to spiralę wzajemnego przekrzykiwania się: wszystkie stacje dochodziły do maksymalnych `46 dBm` i zakłócenia rosły zamiast maleć!
   - *Rozwiązanie:* nauczyliśmy algorytm SON rozróżniać **brak zasięgu** (niski sygnał użyteczny RSRP na przedmieściach → trzeba podnieść moc!) od **nadmiaru interferencji** (silny sygnał RSRP, ale niski SINR w centrum → sąsiednie stacje o małym obciążeniu muszą *obniżyć* moc do `33,5–35 dBm`, a główna stacja utrzymać umiarkowane `38,5–39,8 dBm` bez przesterowania).
2. **Problem „krzyżowego ognia” podczas samonaprawy (*Self-Healing* po awarii `gNB-3`):**
   - Gdy w kroku 100 wyłączyliśmy stację wschodnią `gNB-3`, jednoczesne podniesienie mocy przez czterech sąsiadów naraz powodowało spotkanie czterech równych sygnałów w miejscu awarii (`SINR ≈ -4,8 dB`) oraz oscylacje wyboru kompensatora.
   - *Rozwiązanie:* wprowadziliśmy skoordynowany wybór **jednego dominującego kompensatora** (`gNB-2` podnosi moc do `40,9 dBm` i otwiera komórkę dodatnim offsetem `CIO = +3,0 dB`), podczas gdy drugoplanowi sąsiedzi celowo obniżają moc tła (`32,5–36,8 dBm`), zapewniając czysty kanał ratunkowy. Liczba zerwanych połączeń w scenariuszu awarii spadła dzięki temu z **36 do zaledwie 6**!

---

## Etap 4 — Podział prac nad dokumentacją końcową i prezentacją

1. Sprawdziliśmy wszystkie obliczenia sześcioma testami automatycznymi (`tests/test_son_simulation.py` — `6/6 OK`).
2. Dopilnowaliśmy, aby w raporcie końcowym Word (`docs/Dokumentacja_Projektu_SON.docx`) każdy termin i skrót techniczny został jasno wyjaśniony przy pierwszym użyciu.
3. Wygenerowaliśmy 5 czytelnych diagramów wysokiej rozdzielczości (`results/charts/01..05.png`) i osadziliśmy je w 12-slajdowej prezentacji zespołu (`docs/Prezentacja_SON_5G.pptx`).
