# Słownik pojęć telekomunikacyjnych (`docs/slownik_pojec.md`)

> Dokument przygotowany przez sekcję Dokumentacji (**Daryna Moiseieva**, **Tymon Mickiewicz**).  
> Zgodnie z wymaganiami przedmiotu każdy termin użyty w projekcie został tu wyjaśniony prostym, intuicyjnym językiem.

| Termin / Skrót | Rozwinięcie angielskie | Wyjaśnienie w języku polskim |
|---|---|---|
| **5G** | *5th Generation Mobile Network* | Piąta generacja sieci komórkowych (następca 4G/LTE), zapewniająca wysokie przepustowości i niskie opóźnienia. |
| **3GPP** | *3rd Generation Partnership Project* | Międzynarodowa organizacja opracowująca standardy techniczne dla sieci komórkowych (m.in. LTE, 5G oraz mechanizmów SON). |
| **SON** | *Self-Organizing Network* | Sieć samoorganizująca się — zestaw mechanizmów pozwalających stacjom bazowym automatycznie się konfigurować, optymalizować moc i naprawiać pokrycie po awariach bez ręcznej ingerencji inżyniera. |
| **gNB** | *next-generation Node B* | Stacja bazowa w sieci 5G — maszt z antenami i urządzeniami radiowymi wysyłający oraz odbierający fale radiowe od telefonów. |
| **UE** | *User Equipment* | Urządzenie końcowe użytkownika, np. smartfon pieszego, modem w samochodzie lub router mobilny. |
| **dB / dBm** | *decibel / decibel-milliwatt* | **dB** wyraża stosunek dwóch mocy w skali logarytmicznej (np. `+3 dB` to dwukrotny wzrost mocy, `+10 dB` to dziesięciokrotny wzrost). **dBm** to bezwzględna jednostka mocy odniesiona do `1 mW` (`0 dBm = 1 mW`, `30 dBm = 1 W`, `46 dBm ≈ 39,8 W`). |
| **Path Loss** | *Tłumienie ścieżki radiowej* | Naturalne słabnięcie fali radiowej wraz ze wzrostem odległości od stacji bazowej oraz rozpraszaniem w przestrzeni. |
| **Shadow Fading** | *Zacienienie powolne* | Dodatkowe lokalne osłabienie (lub odbicie) sygnału spowodowane przeszkodami terenowymi, takimi jak budynki czy drzewa. |
| **RSRP** | *Reference Signal Received Power* | Moc użytecznego sygnału odniesienia odbieranego przez telefon z danej stacji bazowej (wyrażana w `dBm`; typowo od `-50 dBm` blisko masztu do `-90 dBm` na granicy zasięgu). |
| **Interferencja** | *Co-channel Interference* | Wzajemne zakłócanie się fal radiowych nadawanych w tym samym czasie i na tej samej częstotliwości przez sąsiednie stacje bazowe. |
| **SINR** | *Signal-to-Interference-plus-Noise Ratio* | Stosunek mocy sygnału użytecznego z własnej stacji do sumy mocy zakłóceń od stacji sąsiednich oraz szumu termicznego odbiornika (w `dB`). Kluczowy wskaźnik jakości połączenia! |
| **Handover** | *Przekazanie połączenia* | Płynne przełączenie trwającej rozmowy lub sesji internetowej z jednej stacji gNB na drugą podczas przemieszczania się użytkownika. |
| **Histereza i TTT** | *Hysteresis & Time-To-Trigger* | Zabezpieczenia procedury Handover: sąsiednia stacja musi być silniejsza o określony zapas (**histerezę**, np. `1,5 dB`) przez minimalny czas (**TTT**, np. `2 s`), zanim telefon się przełączy. |
| **Efekt Ping-Pong** | *Ping-Pong Handover* | Niekorzystne, wielokrotne przełączanie telefonu tam i z powrotem między dwiema stacjami na granicy ich zasięgu w krótkim czasie. |
| **CIO** | *Cell Individual Offset* | Indywidualna poprawka (w `dB`) dodawana w algorytmie SON do mierzonej mocy danej stacji podczas decyzji o handoverze — pozwala sztucznie „powiększyć” luźną komórkę lub „zmniejszyć” komórkę przeciążoną. |
| **RLF / Przerwane połączenie** | *Radio Link Failure (Dropped Call)* | Zerwanie połączenia radiowego występujące wtedy, gdy SINR lub RSRP utrzymuje się poniżej minimalnego progu odbioru przez określony czas (zegar `T310`, w symulacji `3 s`). |
| **QoS** | *Quality of Service* | Jakość obsługi użytkownika — mierzona m.in. liczbą przerwanych połączeń, dostępnością sieci oraz osiąganym poziomem SINR. |
| **ANR** | *Automatic Neighbor Relation* | Funkcja *Self-Configuration* w SON: stacja automatycznie wykrywa swoje sąsiednie stacje i buduje tabelę sąsiedztwa. |
| **CCO** | *Coverage and Capacity Optimization* | Funkcja *Self-Optimization* w SON: automatyczna regulacja mocy (lub pochylenia anten), by pogodzić dobry zasięg z niską interferencją. |
| **MLB** | *Mobility Load Balancing* | Funkcja *Self-Optimization* w SON: przesuwanie użytkowników z przepełnionych stacji do luźniejszych sąsiadów za pomocą parametru CIO. |
| **COC** | *Cell Outage Compensation* | Funkcja *Self-Healing* (samonaprawy) w SON: automatyczne przejęcie obszaru zasięgu uszkodzonej stacji przez jej sąsiadów. |
