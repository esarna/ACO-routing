# Analiza eksperymentów ACO i Dijkstry

within_5 to odsetek wszystkich przebiegów z trasą najwyżej 5% droższą od optimum (brak trasy = porażka).
Przedziały w nawiasach to 95% bootstrap po parach źródło-cel: seedy i awarie tej samej pary są zależne,
więc losujemy całe pary, a nie pojedyncze przebiegi.

## 1. ACO bazowe a Dijkstra

| topologia | znaleziona trasa | optimum | within_5 | mediana kosztu / opt. | within_5 po awarii | awaria na wspólnym łączu | czas ACO / Dijkstra | iteracja końcowej trasy, przed / po | maks. iteracji, przed / po | czas po awarii |
|---|---|---|---|---|---|---|---|---|---|---|
| Ans | 100.0% | 48.8% | 56.7% | 1.016 | 24.8% | 86.1% | 29× | 1 / 1 | 50 / 10 | 11× |
| Geant2010 | 97.6% | 37.3% | 41.5% | 1.163 | 19.3% | 91.1% | 15× | 1 / 1 | 50 / 10 | 9× |
| Deltacom | 100.0% | 19.3% | 22.6% | 1.490 | 9.0% | 89.8% | 10× | 2 / 1 | 50 / 10 | 7× |

Awaria trafia w łącze wspólne dla tras ACO i Dijkstry, a jeśli takiego nie ma, w łącze trasy ACO. Wiersze po awarii obejmują tylko przebiegi, w których ACO miało trasę przed awarią i cel jest osiągalny. Czas ACO to czas do ustabilizowania trasy, mediana z przebiegów, które znalazły trasę.

![Dystrybuanta różnicy kosztu](01_odleglosc_od_optimum.png)

![within_5 a liczba skoków](02_jakosc_a_dlugosc_trasy.png)

## 2. Pamięć feromonów: warm i cold (parametry bazowe)

| topologia | awaria | trasa warm / cold | warm − cold (trasa) | within_5 warm / cold | warm − cold (within_5) |
|---|---|---|---|---|---|
| Ans | łącze | 80.0% / 93.7% | -13.7 p.p. [-20.9; -8.0] | 22.1% / 26.3% | -4.2 p.p. [-19.4; +7.8] |
| Ans | węzeł | 68.8% / 88.3% | -19.5 p.p. [-34.3; -7.4] | 26.0% / 33.8% | -7.8 p.p. [-18.9; +3.8] |
| Geant2010 | łącze | 85.3% / 85.3% | +0.0 p.p. [-4.5; +3.9] | 32.4% / 41.2% | -8.8 p.p. [-17.8; +0.0] |
| Geant2010 | węzeł | 76.0% / 82.0% | -6.0 p.p. [-20.0; +4.0] | 30.0% / 36.0% | -6.0 p.p. [-29.7; +14.3] |
| Deltacom | łącze | 71.0% / 84.9% | -14.0 p.p. [-22.1; -5.0] | 0.0% / 3.2% | -3.2 p.p. [-7.5; +0.0] |
| Deltacom | węzeł | 68.4% / 84.2% | -15.8 p.p. [-24.4; -7.1] | 3.2% / 2.1% | +1.1 p.p. [-2.1; +5.0] |

![Warm i cold](03_warm_vs_cold.png)

## 3. Zmiana jednego parametru naraz (po awarii)

| topologia | konfiguracja | trasa | within_5 | różnica within_5 | iteracja końcowej trasy | maks. iteracji | czas do stabilizacji [ms] |
|---|---|---|---|---|---|---|---|
| Ans | baseline | 83.6% | 36.4% | – | 1 | 100 | 0 |
| Ans | alpha=0.5 | 90.6% | 49.4% | +13.1 p.p. [+5.6; +21.5] | 1 | 100 | 0 |
| Ans | alpha=2.0 | 78.6% | 29.7% | -6.7 p.p. [-16.1; +2.1] | 1 | 100 | 0 |
| Ans | beta=1.0 | 86.9% | 44.7% | +8.3 p.p. [+2.5; +15.1] | 1 | 100 | 0 |
| Ans | beta=4.0 | 83.6% | 35.3% | -1.1 p.p. [-8.1; +7.0] | 1 | 100 | 1 |
| Ans | rho=0.05 | 83.9% | 39.4% | +3.1 p.p. [+1.1; +5.5] | 1 | 100 | 0 |
| Ans | rho=0.3 | 77.8% | 30.8% | -5.6 p.p. [-12.3; -0.3] | 1 | 100 | 0 |
| Ans | reroute_ants=20 | 84.4% | 36.9% | +0.6 p.p. [-0.5; +1.8] | 1 | 100 | 1 |
| Ans | reroute_ants=40 | 85.0% | 38.1% | +1.7 p.p. [+0.5; +3.2] | 1 | 100 | 2 |
| Geant2010 | baseline | 83.2% | 29.7% | – | 1 | 100 | 1 |
| Geant2010 | alpha=0.5 | 96.2% | 54.7% | +25.0 p.p. [+12.9; +37.6] | 3 | 100 | 2 |
| Geant2010 | alpha=2.0 | 76.8% | 18.2% | -11.5 p.p. [-18.7; -3.6] | 1 | 100 | 1 |
| Geant2010 | beta=1.0 | 91.2% | 36.5% | +6.8 p.p. [+0.9; +12.6] | 1 | 100 | 1 |
| Geant2010 | beta=4.0 | 73.2% | 16.8% | -12.9 p.p. [-19.7; -6.2] | 1 | 100 | 1 |
| Geant2010 | rho=0.05 | 85.6% | 32.6% | +2.9 p.p. [+0.3; +5.7] | 1 | 100 | 1 |
| Geant2010 | rho=0.3 | 79.4% | 20.3% | -9.4 p.p. [-16.0; -3.4] | 1 | 100 | 1 |
| Geant2010 | reroute_ants=20 | 84.1% | 33.5% | +3.8 p.p. [+1.7; +6.1] | 1 | 100 | 2 |
| Geant2010 | reroute_ants=40 | 85.6% | 36.2% | +6.5 p.p. [+3.5; +9.7] | 1 | 100 | 3 |
| Deltacom | baseline | 77.0% | 5.2% | – | 1 | 100 | 2 |
| Deltacom | alpha=0.5 | 90.0% | 13.5% | +8.2 p.p. [+1.2; +17.8] | 12 | 100 | 13 |
| Deltacom | alpha=2.0 | 64.2% | 2.8% | -2.5 p.p. [-5.0; -0.8] | 1 | 100 | 2 |
| Deltacom | beta=1.0 | 79.2% | 7.8% | +2.5 p.p. [-0.5; +5.8] | 1 | 100 | 2 |
| Deltacom | beta=4.0 | 71.5% | 3.0% | -2.2 p.p. [-4.5; -0.5] | 1 | 100 | 2 |
| Deltacom | rho=0.05 | 77.2% | 6.5% | +1.2 p.p. [-1.0; +4.8] | 1 | 100 | 2 |
| Deltacom | rho=0.3 | 69.5% | 4.0% | -1.2 p.p. [-3.0; +0.0] | 1 | 100 | 2 |
| Deltacom | reroute_ants=20 | 77.5% | 5.5% | +0.2 p.p. [-0.5; +1.2] | 1 | 100 | 3 |
| Deltacom | reroute_ants=40 | 77.5% | 7.5% | +2.2 p.p. [+0.5; +4.8] | 1 | 100 | 5 |

![Efekt pojedynczych parametrów](04_parametry_pojedynczo.png)

## 4. Siatka parametrów (pary strojące)

Każda wartość to średnia z faz: przed awarią i po awarii (warm). `alpha=0` to mrówki bez feromonu. Wyniki z siatki są zawyżone przez sam wybór najlepszych, uczciwa ocena jest w punkcie 5.

### Najlepsze konfiguracje

| miejsce | konfiguracja | within_5 | optimum | trasa |
|---|---|---|---|---|
| 1 | alpha=0.5 beta=0.5 rho=0.1 q=0.01 | 87.9% | 82.4% | 100.0% |
| 2 | alpha=0.25 beta=0.5 rho=0.05 q=1 | 87.5% | 82.0% | 100.0% |
| 3 | alpha=0.25 beta=0.5 rho=0.3 q=0.01 | 87.1% | 81.3% | 100.0% |
| 4 | alpha=0.5 beta=0.5 rho=0.05 q=1 | 86.8% | 81.6% | 99.9% |
| 5 | alpha=0.5 beta=0.5 rho=0.05 q=0.1 | 86.7% | 82.2% | 100.0% |
| 6 | alpha=0.5 beta=0.5 rho=0.1 q=0.1 | 86.5% | 81.5% | 100.0% |
| 7 | alpha=0.25 beta=0.5 rho=0.1 q=1 | 85.6% | 81.5% | 100.0% |
| 8 | alpha=0.5 beta=0.5 rho=0.05 q=0.01 | 85.3% | 80.8% | 100.0% |
| 9 | alpha=0.25 beta=0.5 rho=0.1 q=0.01 | 85.3% | 81.7% | 100.0% |
| 10 | alpha=0.25 beta=0.5 rho=0.3 q=0.1 | 85.3% | 81.6% | 99.9% |

### Najlepsza konfiguracja w każdej topologii

| topologia | najlepsze z feromonem | within_5 | najlepsze bez feromonu | within_5  |
|---|---|---|---|---|
| Ans | alpha=0.25 beta=0.5 rho=0.1 q=0.1 | 100.0% | beta=0.5 | 100.0% |
| Geant2010 | alpha=0.5 beta=0.5 rho=0.1 q=0.01 | 100.0% | beta=0.5 | 98.5% |
| Deltacom | alpha=0.5 beta=0.5 rho=0.1 q=0.01 | 64.2% | beta=1 | 49.2% |

### Średni wpływ każdego parametru (uśredniony po pozostałych, alpha > 0)

| parametr | wartość | Ans | Geant2010 | Deltacom |
|---|---|---|---|---|
| alpha | 0.25 | 92.9% | 97.1% | 46.9% |
| alpha | 0.5 | 83.9% | 87.1% | 40.3% |
| alpha | 1 | 63.1% | 62.9% | 22.0% |
| alpha | 2 | 47.2% | 41.8% | 12.9% |
| beta | 0.5 | 80.7% | 77.5% | 36.9% |
| beta | 1 | 75.4% | 74.5% | 31.1% |
| beta | 2 | 59.3% | 64.6% | 23.6% |
| rho | 0.05 | 74.2% | 75.0% | 32.1% |
| rho | 0.1 | 72.7% | 73.3% | 31.7% |
| rho | 0.3 | 68.5% | 68.2% | 27.9% |
| q | 0.01 | 76.2% | 80.9% | 33.9% |
| q | 0.1 | 73.0% | 75.6% | 32.2% |
| q | 1 | 70.5% | 69.9% | 30.3% |
| q | 100 | 67.5% | 62.4% | 25.6% |

![Interakcje parametrów](05_siatka_interakcje.png)

## 5. Walidacja na nowych parach

| rola | konfiguracja |
|---|---|
| bazowa | alpha=1 beta=2 rho=0.1 q=100 |
| alpha=0.5 (OFAT) | alpha=0.5 beta=2 rho=0.1 q=100 |
| nastrojone ACO | alpha=0.5 beta=0.5 rho=0.1 q=0.01 |
| bez feromonu | alpha=0 beta=1 rho=0.1 q=100 |
| bez feromonu, to samo beta | alpha=0 beta=0.5 rho=0.1 q=100 |

### within_5 i 95% przedział

| topologia | rola | przed awarią | po awarii, warm | po awarii, cold |
|---|---|---|---|---|
| Ans | bazowa | 52.0% [36.2%; 66.9%] | 26.9% [16.2%; 39.2%] | 42.1% [31.0%; 53.6%] |
| Ans | alpha=0.5 (OFAT) | 66.0% [51.4%; 79.7%] | 45.8% [33.5%; 58.6%] | 57.1% [47.3%; 67.6%] |
| Ans | nastrojone ACO | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] |
| Ans | bez feromonu | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] |
| Ans | bez feromonu, to samo beta | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] |
| Geant2010 | bazowa | 46.0% [32.3%; 60.0%] | 37.6% [26.0%; 49.0%] | 42.6% [29.8%; 55.6%] |
| Geant2010 | alpha=0.5 (OFAT) | 61.0% [48.3%; 74.7%] | 59.4% [47.3%; 70.7%] | 54.1% [42.9%; 65.7%] |
| Geant2010 | nastrojone ACO | 100.0% [100.0%; 100.0%] | 98.7% [96.0%; 100.0%] | 94.3% [88.0%; 99.1%] |
| Geant2010 | bez feromonu | 99.0% [97.3%; 100.0%] | 92.6% [84.5%; 98.5%] | 92.6% [84.5%; 98.5%] |
| Geant2010 | bez feromonu, to samo beta | 100.0% [100.0%; 100.0%] | 94.3% [88.1%; 98.7%] | 94.3% [88.1%; 98.7%] |
| Deltacom | bazowa | 19.3% [9.0%; 32.0%] | 5.7% [2.0%; 10.0%] | 8.8% [4.7%; 13.7%] |
| Deltacom | alpha=0.5 (OFAT) | 39.3% [27.7%; 52.3%] | 22.2% [14.0%; 31.7%] | 18.3% [11.7%; 26.7%] |
| Deltacom | nastrojone ACO | 77.0% [64.0%; 88.3%] | 67.7% [56.0%; 79.3%] | 62.7% [50.8%; 74.5%] |
| Deltacom | bez feromonu | 62.7% [48.0%; 77.0%] | 50.5% [37.2%; 64.3%] | 50.5% [37.2%; 64.3%] |
| Deltacom | bez feromonu, to samo beta | 67.7% [54.3%; 80.3%] | 52.2% [38.3%; 65.8%] | 52.2% [38.3%; 65.8%] |

### Różnice na tych samych przebiegach

Jeśli przedział zawiera 0, dane nie rozstrzygają, która konfiguracja jest lepsza.

| topologia | faza | nastrojone − bazowa | nastrojone − bez feromonu | wpływ samego feromonu (to samo beta) |
|---|---|---|---|---|
| Ans | przed awarią | +48.0 p.p. [+33.1; +63.8] | +0.0 p.p. [+0.0; +0.0] | +0.0 p.p. [+0.0; +0.0] |
| Ans | po awarii, warm | +73.1 p.p. [+60.8; +83.8] | +0.0 p.p. [+0.0; +0.0] | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | przed awarią | +54.0 p.p. [+40.0; +67.7] | +1.0 p.p. [+0.0; +2.7] | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | po awarii, warm | +61.1 p.p. [+50.0; +72.4] | +6.1 p.p. [+1.3; +13.6] | +4.4 p.p. [+0.6; +10.5] |
| Deltacom | przed awarią | +57.7 p.p. [+45.0; +69.3] | +14.3 p.p. [+7.7; +21.7] | +9.3 p.p. [+3.7; +15.7] |
| Deltacom | po awarii, warm | +62.0 p.p. [+51.2; +72.3] | +17.2 p.p. [+10.7; +24.0] | +15.5 p.p. [+9.0; +22.5] |

### Czy pamięć feromonów pomaga? (within_5 po awarii)

| topologia | rola | warm − cold |
|---|---|---|
| Ans | bazowa | -15.2 p.p. [-23.5; -7.4] |
| Ans | alpha=0.5 (OFAT) | -11.3 p.p. [-18.5; -3.8] |
| Ans | nastrojone ACO | +0.0 p.p. [+0.0; +0.0] |
| Ans | bez feromonu | +0.0 p.p. [+0.0; +0.0] |
| Ans | bez feromonu, to samo beta | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | bazowa | -5.0 p.p. [-12.1; +2.7] |
| Geant2010 | alpha=0.5 (OFAT) | +5.4 p.p. [-0.7; +12.0] |
| Geant2010 | nastrojone ACO | +4.4 p.p. [+0.7; +9.8] |
| Geant2010 | bez feromonu | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | bez feromonu, to samo beta | +0.0 p.p. [+0.0; +0.0] |
| Deltacom | bazowa | -3.2 p.p. [-6.0; -0.3] |
| Deltacom | alpha=0.5 (OFAT) | +3.8 p.p. [-0.5; +8.2] |
| Deltacom | nastrojone ACO | +5.0 p.p. [+0.8; +9.8] |
| Deltacom | bez feromonu | +0.0 p.p. [+0.0; +0.0] |
| Deltacom | bez feromonu, to samo beta | +0.0 p.p. [+0.0; +0.0] |

![Walidacja konfiguracji](06_walidacja.png)

![Zbieżność](07_zbieznosc.png)

## 6. Czas do trasy

- **Stabilizacja**: koniec iteracji, po której najlepsza trasa już się nie zmieniła. Wiadomo to dopiero po całym budżecie. Krótki czas może też oznaczać, że ACO szybko utknęło na złej trasie, dlatego trzeba go czytać razem z kolumną „do 5% od optimum”. „Iteracja końcowej trasy” to numer tej iteracji, a „maks. iteracji” to budżet.
- **Czas do 5%**: pierwsza trasa najwyżej 5% droższa od optimum. Kolumna obok mówi, jaka część przebiegów w ogóle ją znalazła.
- Każda mediana czasu obejmuje tylko przebiegi, w których dane zdarzenie nastąpiło, więc jej wartości dla różnych konfiguracji mogą pochodzić z różnych przebiegów.

| topologia | faza | konfiguracja | Dijkstra [ms] | znaleziona trasa | pierwsza trasa [ms] | stabilizacja [ms] | iteracja końcowej trasy | maks. iteracji | stabilizacja / Dijkstra | do 5% od optimum | czas do 5% [ms] | cały budżet [ms] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Ans | przed awarią | bazowa | 0.00771 | 100.0% | 0.309 | 0.324 | 1 | 50 | 42× | 50.6% | 0.277 | 12.9 |
| Ans | przed awarią | alpha=0.5 (OFAT) | 0.00771 | 100.0% | 0.306 | 0.326 | 1 | 50 | 42× | 62.1% | 0.302 | 13.4 |
| Ans | przed awarią | nastrojone ACO | 0.00771 | 100.0% | 0.311 | 0.348 | 1 | 50 | 45× | 100.0% | 0.334 | 14.8 |
| Ans | przed awarią | bez feromonu | 0.00771 | 100.0% | 0.305 | 0.33 | 1 | 50 | 43× | 100.0% | 0.326 | 15.5 |
| Ans | przed awarią | bez feromonu, to samo beta | 0.00771 | 100.0% | 0.3 | 0.32 | 1 | 50 | 42× | 100.0% | 0.316 | 14.8 |
| Geant2010 | przed awarią | bazowa | 0.0193 | 98.9% | 0.333 | 0.362 | 1 | 50 | 19× | 48.3% | 0.327 | 19.5 |
| Geant2010 | przed awarią | alpha=0.5 (OFAT) | 0.0193 | 100.0% | 0.344 | 0.446 | 1 | 50 | 23× | 60.9% | 0.38 | 21.6 |
| Geant2010 | przed awarią | nastrojone ACO | 0.0193 | 100.0% | 0.378 | 0.617 | 2 | 50 | 32× | 100.0% | 0.521 | 17.8 |
| Geant2010 | przed awarią | bez feromonu | 0.0193 | 100.0% | 0.364 | 0.451 | 2 | 50 | 23× | 98.9% | 0.448 | 17 |
| Geant2010 | przed awarią | bez feromonu, to samo beta | 0.0193 | 100.0% | 0.357 | 0.671 | 2 | 50 | 35× | 100.0% | 0.637 | 17.6 |
| Deltacom | przed awarią | bazowa | 0.0699 | 100.0% | 0.707 | 0.894 | 1 | 50 | 13× | 18.9% | 0.658 | 36.7 |
| Deltacom | przed awarią | alpha=0.5 (OFAT) | 0.0699 | 100.0% | 0.7 | 4.84 | 6.5 | 50 | 69× | 42.2% | 2.03 | 41 |
| Deltacom | przed awarią | nastrojone ACO | 0.0699 | 100.0% | 0.709 | 7.26 | 11 | 50 | 104× | 73.3% | 2.64 | 32.9 |
| Deltacom | przed awarią | bez feromonu | 0.0699 | 100.0% | 0.707 | 5.33 | 8 | 50 | 76× | 63.3% | 2.02 | 32 |
| Deltacom | przed awarią | bez feromonu, to samo beta | 0.0699 | 100.0% | 0.681 | 4.97 | 8 | 50 | 71× | 67.8% | 1.93 | 31.7 |
| Ans | po awarii, warm | bazowa | 0.0347 | 80.5% | 0.553 | 0.581 | 1 | 50 | 17× | 25.3% | 0.442 | 21.7 |
| Ans | po awarii, warm | alpha=0.5 (OFAT) | 0.0347 | 88.5% | 0.554 | 0.739 | 1 | 50 | 21× | 43.7% | 0.499 | 20.9 |
| Ans | po awarii, warm | nastrojone ACO | 0.0347 | 100.0% | 0.463 | 0.554 | 1 | 50 | 16× | 100.0% | 0.51 | 18.4 |
| Ans | po awarii, warm | bez feromonu | 0.0347 | 100.0% | 0.492 | 0.577 | 1 | 50 | 17× | 100.0% | 0.543 | 18.8 |
| Ans | po awarii, warm | bez feromonu, to samo beta | 0.0347 | 100.0% | 0.492 | 0.671 | 2 | 50 | 19× | 100.0% | 0.553 | 18.4 |
| Geant2010 | po awarii, warm | bazowa | 0.0699 | 88.5% | 0.73 | 0.809 | 1 | 50 | 12× | 36.8% | 0.574 | 26 |
| Geant2010 | po awarii, warm | alpha=0.5 (OFAT) | 0.0699 | 97.7% | 0.775 | 0.992 | 1 | 50 | 14× | 50.6% | 0.767 | 29 |
| Geant2010 | po awarii, warm | nastrojone ACO | 0.0699 | 100.0% | 0.733 | 0.969 | 1 | 50 | 14× | 97.7% | 0.82 | 27.2 |
| Geant2010 | po awarii, warm | bez feromonu | 0.0699 | 100.0% | 0.65 | 2.16 | 4 | 50 | 31× | 92.0% | 1.74 | 20.6 |
| Geant2010 | po awarii, warm | bez feromonu, to samo beta | 0.0699 | 100.0% | 0.691 | 2.02 | 4 | 50 | 29× | 96.6% | 1.71 | 21.9 |
| Deltacom | po awarii, warm | bazowa | 0.221 | 73.3% | 1.76 | 2.07 | 1 | 50 | 9× | 6.7% | 1.18 | 49.7 |
| Deltacom | po awarii, warm | alpha=0.5 (OFAT) | 0.221 | 93.3% | 1.57 | 7.65 | 8.5 | 50 | 35× | 26.7% | 1.71 | 50.9 |
| Deltacom | po awarii, warm | nastrojone ACO | 0.221 | 100.0% | 1.39 | 8.5 | 9.5 | 50 | 39× | 73.3% | 5.27 | 44.6 |
| Deltacom | po awarii, warm | bez feromonu | 0.221 | 100.0% | 1.51 | 10.3 | 12 | 50 | 47× | 47.8% | 3.34 | 39.3 |
| Deltacom | po awarii, warm | bez feromonu, to samo beta | 0.221 | 100.0% | 1.51 | 11.1 | 13.5 | 50 | 50× | 52.2% | 4.34 | 39.6 |

![Czas do trasy](08_czas.png)

## 7. Opłacalność ACO względem Dijkstry

Dijkstra to punkt odniesienia: czas 1× i zawsze optimum, także po awarii.

- **Stabilizacja / Dijkstra**: iloraz median czasu. Mediana ACO obejmuje tylko przebiegi z trasą.
- **Koszt jednej dobrej trasy**: łączny czas wszystkich przebiegów podzielony przez liczbę tych, które znalazły trasę do 5% od optimum, i odniesiony do średniego czasu Dijkstry. Udany przebieg liczy się do znalezienia takiej trasy, a nieudany jako cały budżet. To ocena korzystna dla ACO, bo w praktyce bez optimum nie wiadomo, kiedy można przerwać.
- **Dobra trasa szybciej niż Dijkstra**: odsetek wszystkich przebiegów, w których ACO znalazło trasę do 5% od optimum, zanim Dijkstra skończyłaby liczyć.

| topologia | faza | konfiguracja | przebiegi | trasa do 5% od optimum | stabilizacja / Dijkstra | koszt jednej dobrej trasy / Dijkstra | dobra trasa szybciej niż Dijkstra |
|---|---|---|---|---|---|---|---|
| Ans | przed awarią | bazowa | 87 | 50.6% [33.3%; 66.7%] | 42× | 1782× | 0.0% |
| Ans | przed awarią | alpha=0.5 (OFAT) | 87 | 62.1% [46.0%; 77.4%] | 42× | 1257× | 0.0% |
| Ans | przed awarią | nastrojone ACO | 87 | 100.0% [100.0%; 100.0%] | 45× | 48× | 0.0% |
| Ans | przed awarią | bez feromonu | 87 | 100.0% [100.0%; 100.0%] | 43× | 49× | 0.0% |
| Ans | przed awarią | bez feromonu, to samo beta | 87 | 100.0% [100.0%; 100.0%] | 42× | 37× | 0.0% |
| Geant2010 | przed awarią | bazowa | 87 | 48.3% [33.3%; 63.2%] | 19× | 1308× | 0.0% |
| Geant2010 | przed awarią | alpha=0.5 (OFAT) | 87 | 60.9% [47.1%; 74.7%] | 23× | 849× | 0.0% |
| Geant2010 | przed awarią | nastrojone ACO | 87 | 100.0% [100.0%; 100.0%] | 32× | 79× | 0.0% |
| Geant2010 | przed awarią | bez feromonu | 87 | 98.9% [96.6%; 100.0%] | 23× | 76× | 0.0% |
| Geant2010 | przed awarią | bez feromonu, to samo beta | 87 | 100.0% [100.0%; 100.0%] | 35× | 75× | 0.0% |
| Deltacom | przed awarią | bazowa | 90 | 18.9% [8.9%; 32.2%] | 13× | 3177× | 0.0% |
| Deltacom | przed awarią | alpha=0.5 (OFAT) | 90 | 42.2% [30.0%; 56.7%] | 69× | 1088× | 0.0% |
| Deltacom | przed awarią | nastrojone ACO | 90 | 73.3% [58.9%; 86.7%] | 104× | 312× | 0.0% |
| Deltacom | przed awarią | bez feromonu | 90 | 63.3% [47.8%; 77.8%] | 76× | 390× | 0.0% |
| Deltacom | przed awarią | bez feromonu, to samo beta | 90 | 67.8% [52.2%; 82.2%] | 71× | 333× | 0.0% |
| Ans | po awarii, warm | bazowa | 87 | 25.3% [11.9%; 39.1%] | 17× | 2184× | 0.0% |
| Ans | po awarii, warm | alpha=0.5 (OFAT) | 87 | 43.7% [29.8%; 58.3%] | 21× | 1046× | 0.0% |
| Ans | po awarii, warm | nastrojone ACO | 87 | 100.0% [100.0%; 100.0%] | 16× | 26× | 0.0% |
| Ans | po awarii, warm | bez feromonu | 87 | 100.0% [100.0%; 100.0%] | 16× | 29× | 0.0% |
| Ans | po awarii, warm | bez feromonu, to samo beta | 87 | 100.0% [100.0%; 100.0%] | 20× | 25× | 0.0% |
| Geant2010 | po awarii, warm | bazowa | 87 | 36.8% [23.0%; 50.6%] | 12× | 922× | 0.0% |
| Geant2010 | po awarii, warm | alpha=0.5 (OFAT) | 87 | 50.6% [36.8%; 64.4%] | 14× | 540× | 0.0% |
| Geant2010 | po awarii, warm | nastrojone ACO | 87 | 97.7% [93.1%; 100.0%] | 14× | 37× | 0.0% |
| Geant2010 | po awarii, warm | bez feromonu | 87 | 92.0% [81.6%; 100.0%] | 31× | 72× | 0.0% |
| Geant2010 | po awarii, warm | bez feromonu, to samo beta | 87 | 96.6% [90.8%; 100.0%] | 29× | 68× | 0.0% |
| Deltacom | po awarii, warm | bazowa | 90 | 6.7% [0.0%; 13.3%] | 9× | 3904× | 0.0% |
| Deltacom | po awarii, warm | alpha=0.5 (OFAT) | 90 | 26.7% [14.4%; 41.1%] | 35× | 810× | 0.0% |
| Deltacom | po awarii, warm | nastrojone ACO | 90 | 73.3% [61.1%; 84.4%] | 38× | 152× | 0.0% |
| Deltacom | po awarii, warm | bez feromonu | 90 | 47.8% [32.2%; 63.3%] | 46× | 267× | 0.0% |
| Deltacom | po awarii, warm | bez feromonu, to samo beta | 90 | 52.2% [36.7%; 67.8%] | 52× | 250× | 0.0% |

![Opłacalność ACO względem Dijkstry](09_oplacalnosc.png)
