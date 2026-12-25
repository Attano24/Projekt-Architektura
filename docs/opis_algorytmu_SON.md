# Opis modelu matematycznego i algorytmu SON (`docs/opis_algorytmu_SON.md`)

> Dokument przygotowany przez sekcję Modelu Fizycznego (**Denys Melnyk**, **Dmytro Medyk**) oraz sekcję Algorytmu SON (**Hleb Malynkin**, **Maksym Kuznietsov**).

---

## 1. Model fizyczny propagacji radiowej i interferencji

### 1.1. Tłumienie ścieżki i moc odbierana (RSRP)
Dla każdej aktywnej stacji bazowej $i \in \{1, \dots, 7\}$ o współrzędnych $(x_i, y_i)$ i wysokości zawieszenia anteny $h = 22\text{ m}$ oraz terminala użytkownika w punkcie $(x, y)$ obliczamy trójwymiarową odległość:

$$d_i = \sqrt{(x - x_i)^2 + (y - y_i)^2 + h^2}$$

Tłumienie ścieżki radiowej (*Path Loss*) w paśmie miejskim 5G ($3{,}5\text{ GHz}$) opisuje model logarytmiczny:

$$\text{PL}(d_i) = 32{,}4 + 35{,}0 \cdot \log_{10}(d_i) \quad [\text{dB}]$$

Uwzględniając moc nadawania stacji $P_{\text{tx}, i}$ $[\text{dBm}]$, zysk antenowy $G = 12\text{ dBi}$ oraz deterministyczne zacienienie budynków $S_i(x, y) \in [-3{,}2,\; +3{,}2]\text{ dB}$, moc sygnału odbieranego wynosi:

$$\text{RSRP}_i(x, y) = P_{\text{tx}, i} + G - \text{PL}(d_i) + S_i(x, y) \quad [\text{dBm}]$$

### 1.2. Interferencja współkanałowa i współczynnik SINR
Po przeliczeniu mocy ze skali logarytmicznej na miliwaty ($P_{[\text{mW}]} = 10^{P_{[\text{dBm}]}/10}$), stosunek sygnału stacji obsługującej $s$ do sumy zakłóceń od pozostałych aktywnych stacji $j \neq s$ oraz szumu termicznego $N_0 = -86{,}0\text{ dBm}$ (kanał 100 MHz) wynosi:

$$\text{SINR}_{[\text{dB}]} = 10 \cdot \log_{10}\!\left(\frac{P_{\text{sygnału}, s}}{\sum_{j \neq s} I_{j} + N_0}\right) - \Delta_{\text{przeciążenie}}$$

gdzie $I_j$ uwzględnia stopień wykorzystania zasobów radiowych sąsiedniej stacji oraz nieliniowy wzrost zakłóceń pilotowych (*pilot pollution*) przy nadmiernym przesterowaniu mocy powyżej $41\text{ dBm}$ w gęstej zabudowie, natomiast $\Delta_{\text{przeciążenie}}$ modeluje degradację pasma po przekroczeniu $85\%$ pojemności komórki.

### 1.3. Warunek Handover (zdarzenie A3) oraz zerwanie połączenia (RLF)
- **Handover:** Terminal przełącza się ze stacji bieżącej $s$ na kandydującą stację $k$, jeżeli przez czas $\text{TTT} = 2\text{ s}$ spełniona jest nierówność:
  $$\text{RSRP}_k + \text{CIO}_k > \text{RSRP}_s + \text{CIO}_s + H$$
  gdzie $H = 1{,}5\text{ dB}$ oznacza histerezę, a $\text{CIO}$ (*Cell Individual Offset*) to dynamiczna poprawka równoważenia ruchu.
- **Zerwanie połączenia (RLF):** Jeżeli przez `3` kolejne sekundy zachodzi $\text{SINR} < -4{,}0\text{ dB}$ lub $\text{RSRP}_s < -85{,}5\text{ dBm}$, aktywne połączenie zostaje przerwane.

---

## 2. Działanie pętli sterowania SON (`AdaptiveSONController`)

Algorytm działa w dyskretnych krokach co `1 s` i realizuje trzy filary architektury SON:

1. **Samokonfiguracja (*Self-Configuration — ANR*):**
   Przy uruchomieniu każda stacja mierzy odległości do pozostałych stacji, automatycznie buduje listę sąsiadów w promieniu `980 m` i klasyfikuje swoje otoczenie jako:
   - *gęsty klaster śródmiejski* (najbliższy sąsiad `< 450 m` → ostrożna moc startowa `37,5 dBm`),
   - *rozległą makrokomórkę podmiejską* (najbliższy sąsiad `≥ 450 m` → moc startowa `42,5 dBm`).

2. **Samooptymalizacja (*Self-Optimization — CCO + MLB*):**
   - **W gęstym śródmieściu:** stacje obsługujące niewielu bliskich użytkowników przy zatłoczonym sąsiedzie (np. biurowce `gNB-2` i `gNB-4` obok zatłoczonego Rynku `gNB-1`) obniżają moc do `33,5–36,0 dBm` — poziomu wystarczającego dla własnych bliskich terminali (`RSRP ≥ -73 dBm`), co aż kilkukrotnie redukuje moc zakłócającą w centrum! Główne stacje (`gNB-1`, `gNB-3`) utrzymują zbalansowane `38,5–39,8 dBm` bez przekraczania progu przesterowania.
   - **Na rozległych przedmieściach:** stacje makro (`gNB-5`, `gNB-6`, `gNB-7`) dynamicznie zwiększają moc do `43,8–44,0 dBm`, gdy obsługują użytkowników na dalekich obrzeżach (`RSRP < -81,5 dBm`), a przy braku dalekich klientów obniżają moc do `34,0–39,5 dBm`, oszczędzając energię.
   - **Równoważenie obciążenia (MLB):** gdy zapełnienie komórki przekracza `78%`, jej offset `CIO` staje się ujemny (`-1,8 dB`), zachęcając użytkowników brzegowych do wcześniejszego handoveru do luźniejszych sąsiadów.

3. **Samonaprawa (*Self-Healing — COC*):**
   - W chwili wykrycia awarii bliskiego sąsiada (np. `gNB-3` w 100. sekundzie) sąsiednie stacje wybierają **jednego dominującego kompensatora** (najbliższą sprawną stację z wolną pojemnością — `gNB-2`), który podnosi moc do `40,9 dBm` i ustawia `CIO = +3,0 dB`.
   - Równocześnie pozostali bliscy sąsiedzi (`gNB-1`, `gNB-4`) celowo obniżają moc tła (`32,5–36,8 dBm`), aby w miejscu uszkodzonej komórki nie powstał wzajemnie znoszący się „krzyżowy ogień” kilku jednakowych sygnałów.
