# Analiza eksperymentów ACO i Dijkstry

within_5 to odsetek wszystkich przebiegów z trasą najwyżej 5% droższą od optimum (brak trasy = porażka).
Przedziały w nawiasach to 95% bootstrap po parach źródło-cel: seedy i awarie tej samej pary są zależne,
więc losujemy całe pary, a nie pojedyncze przebiegi.

## 1. ACO bazowe a Dijkstra

| topologia | znaleziona trasa | optimum | within_5 | mediana kosztu / opt. | within_5 po awarii | awaria na wspólnym łączu | czas ACO / Dijkstra | iteracja końcowej trasy, przed / po | maks. iteracji, przed / po | czas po awarii |
|---|---|---|---|---|---|---|---|---|---|---|
| Ans | 100.0% | 48.8% | 56.7% | 1.016 | 24.8% | 86.1% | 43× | 1 / 1 | 50 / 10 | 11× |
| Geant2010 | 97.6% | 37.3% | 41.5% | 1.163 | 19.3% | 91.1% | 28× | 1 / 1 | 50 / 10 | 10× |
| Deltacom | 100.0% | 19.3% | 22.6% | 1.490 | 9.0% | 89.8% | 23× | 2 / 1 | 50 / 10 | 8× |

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
| Ans | baseline | 88.3% | 46.7% | – | 1 | 100 | 1 |
| Ans | alpha=0.5 | 92.8% | 61.7% | +15.0 p.p. [+6.3; +25.0] | 1 | 100 | 1 |
| Ans | alpha=2.0 | 80.3% | 34.2% | -12.5 p.p. [-22.3; -3.4] | 1 | 100 | 1 |
| Ans | beta=1.0 | 88.3% | 50.6% | +3.9 p.p. [-1.4; +10.3] | 1 | 100 | 1 |
| Ans | beta=4.0 | 88.3% | 42.5% | -4.2 p.p. [-9.4; -0.3] | 1 | 100 | 1 |
| Ans | rho=0.05 | 88.9% | 48.9% | +2.2 p.p. [+0.6; +4.3] | 1 | 100 | 1 |
| Ans | rho=0.3 | 82.5% | 35.8% | -10.8 p.p. [-20.6; -1.9] | 1 | 100 | 1 |
| Ans | reroute_ants=20 | 88.6% | 46.9% | +0.3 p.p. [-0.5; +1.3] | 1 | 100 | 2 |
| Ans | reroute_ants=40 | 88.6% | 47.8% | +1.1 p.p. [+0.0; +2.6] | 1 | 100 | 3 |
| Geant2010 | baseline | 91.5% | 39.7% | – | 1 | 100 | 2 |
| Geant2010 | alpha=0.5 | 99.1% | 60.0% | +20.3 p.p. [+7.9; +33.3] | 2 | 100 | 4 |
| Geant2010 | alpha=2.0 | 86.2% | 25.0% | -14.7 p.p. [-24.1; -5.2] | 1 | 100 | 2 |
| Geant2010 | beta=1.0 | 95.3% | 45.0% | +5.3 p.p. [-0.9; +11.2] | 1 | 100 | 2 |
| Geant2010 | beta=4.0 | 81.8% | 22.9% | -16.8 p.p. [-26.4; -7.5] | 1 | 100 | 2 |
| Geant2010 | rho=0.05 | 93.2% | 42.6% | +2.9 p.p. [+0.6; +5.6] | 1 | 100 | 2 |
| Geant2010 | rho=0.3 | 87.1% | 26.8% | -12.9 p.p. [-21.1; -5.5] | 1 | 100 | 2 |
| Geant2010 | reroute_ants=20 | 92.1% | 42.9% | +3.2 p.p. [+1.2; +5.4] | 1 | 100 | 3 |
| Geant2010 | reroute_ants=40 | 92.9% | 45.3% | +5.6 p.p. [+2.7; +8.9] | 1 | 100 | 5 |
| Deltacom | baseline | 89.5% | 8.0% | – | 1 | 100 | 3 |
| Deltacom | alpha=0.5 | 94.5% | 23.2% | +15.2 p.p. [+7.0; +25.0] | 12 | 100 | 27 |
| Deltacom | alpha=2.0 | 83.5% | 3.8% | -4.2 p.p. [-7.8; -1.2] | 1 | 100 | 3 |
| Deltacom | beta=1.0 | 89.0% | 11.2% | +3.2 p.p. [-0.2; +7.0] | 1 | 100 | 5 |
| Deltacom | beta=4.0 | 87.2% | 4.0% | -4.0 p.p. [-7.8; -0.8] | 1 | 100 | 7 |
| Deltacom | rho=0.05 | 89.5% | 10.2% | +2.2 p.p. [+0.0; +5.8] | 1 | 100 | 5 |
| Deltacom | rho=0.3 | 83.8% | 6.8% | -1.2 p.p. [-3.0; +0.2] | 1 | 100 | 4 |
| Deltacom | reroute_ants=20 | 90.0% | 8.0% | +0.0 p.p. [-0.8; +0.8] | 1 | 100 | 10 |
| Deltacom | reroute_ants=40 | 90.0% | 10.5% | +2.5 p.p. [+0.5; +5.0] | 1 | 100 | 19 |

![Efekt pojedynczych parametrów](04_parametry_pojedynczo.png)

## 4. Siatka parametrów (pary strojące)

Każda wartość to średnia z faz: przed awarią i po awarii (warm). `alpha=0` to mrówki bez feromonu. Wyniki z siatki są zawyżone przez sam wybór najlepszych, uczciwa ocena jest w punkcie 5.

### Najlepsze konfiguracje

| miejsce | konfiguracja | within_5 | optimum | trasa |
|---|---|---|---|---|
| 1 | alpha=0.5 beta=0.5 rho=0.1 q=0.01 | 88.3% | 82.6% | 100.0% |
| 2 | alpha=0.5 beta=0.5 rho=0.1 q=0.1 | 87.9% | 82.2% | 100.0% |
| 3 | alpha=0.25 beta=0.5 rho=0.05 q=1 | 87.8% | 81.6% | 100.0% |
| 4 | alpha=0.5 beta=0.5 rho=0.05 q=1 | 87.3% | 81.6% | 99.9% |
| 5 | alpha=0.25 beta=0.5 rho=0.3 q=0.01 | 86.9% | 81.3% | 100.0% |
| 6 | alpha=0.5 beta=0.5 rho=0.05 q=0.1 | 86.7% | 81.9% | 100.0% |
| 7 | alpha=0.25 beta=0.5 rho=0.1 q=1 | 86.4% | 81.8% | 100.0% |
| 8 | alpha=0.25 beta=0.5 rho=0.3 q=0.1 | 85.9% | 81.9% | 99.9% |
| 9 | alpha=0.25 beta=0.5 rho=0.1 q=0.01 | 85.9% | 81.4% | 100.0% |
| 10 | alpha=0.25 beta=0.5 rho=0.1 q=0.1 | 85.8% | 81.3% | 100.0% |

### Najlepsza konfiguracja w każdej topologii

| topologia | najlepsze z feromonem | within_5 | najlepsze bez feromonu | within_5  |
|---|---|---|---|---|
| Ans | alpha=0.25 beta=0.5 rho=0.05 q=0.1 | 100.0% | beta=0.5 | 100.0% |
| Geant2010 | alpha=0.25 beta=0.5 rho=0.05 q=1 | 100.0% | beta=0.5 | 98.5% |
| Deltacom | alpha=0.5 beta=0.5 rho=0.1 q=0.01 | 65.4% | beta=1 | 50.4% |

### Średni wpływ każdego parametru (uśredniony po pozostałych, alpha > 0)

| parametr | wartość | Ans | Geant2010 | Deltacom |
|---|---|---|---|---|
| alpha | 0.25 | 94.1% | 97.1% | 49.2% |
| alpha | 0.5 | 85.8% | 87.9% | 43.2% |
| alpha | 1 | 65.6% | 65.4% | 24.5% |
| alpha | 2 | 48.7% | 45.9% | 14.3% |
| beta | 0.5 | 81.5% | 78.8% | 39.2% |
| beta | 1 | 76.7% | 76.6% | 33.2% |
| beta | 2 | 62.5% | 66.8% | 26.0% |
| rho | 0.05 | 76.1% | 76.9% | 34.6% |
| rho | 0.1 | 74.5% | 75.2% | 34.0% |
| rho | 0.3 | 70.1% | 70.1% | 29.8% |
| q | 0.01 | 77.3% | 81.4% | 36.3% |
| q | 0.1 | 74.6% | 77.0% | 34.4% |
| q | 1 | 72.7% | 72.2% | 32.5% |
| q | 100 | 69.7% | 65.7% | 28.0% |

![Interakcje parametrów](05_siatka_interakcje.png)

## 5. Walidacja na nowych parach

| rola | konfiguracja |
|---|---|
| bazowa | alpha=1 beta=2 rho=0.1 q=100 |
| OFAT: alpha=0.5 | alpha=0.5 beta=2 rho=0.1 q=100 |
| nastrojone ACO | alpha=0.5 beta=0.5 rho=0.1 q=0.01 |
| bez feromonu | alpha=0 beta=1 rho=0.1 q=100 |
| bez feromonu, to samo beta | alpha=0 beta=0.5 rho=0.1 q=100 |

### within_5 i 95% przedział

| topologia | rola | przed awarią | po awarii, warm | po awarii, cold |
|---|---|---|---|---|
| Ans | bazowa | 52.0% [36.2%; 66.9%] | 32.5% [20.2%; 45.9%] | 45.8% [33.8%; 58.3%] |
| Ans | OFAT: alpha=0.5 | 66.0% [51.4%; 79.7%] | 53.8% [40.8%; 66.7%] | 61.2% [50.0%; 72.4%] |
| Ans | nastrojone ACO | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] |
| Ans | bez feromonu | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] |
| Ans | bez feromonu, to samo beta | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] |
| Geant2010 | bazowa | 46.0% [32.3%; 60.0%] | 43.7% [31.3%; 56.9%] | 48.7% [35.6%; 62.0%] |
| Geant2010 | OFAT: alpha=0.5 | 61.0% [48.3%; 74.7%] | 67.2% [54.4%; 79.4%] | 58.7% [47.1%; 70.8%] |
| Geant2010 | nastrojone ACO | 100.0% [100.0%; 100.0%] | 98.7% [96.0%; 100.0%] | 94.3% [88.0%; 99.1%] |
| Geant2010 | bez feromonu | 99.0% [97.3%; 100.0%] | 92.8% [84.6%; 98.7%] | 92.8% [84.6%; 98.7%] |
| Geant2010 | bez feromonu, to samo beta | 100.0% [100.0%; 100.0%] | 94.1% [88.0%; 98.4%] | 94.1% [88.0%; 98.4%] |
| Deltacom | bazowa | 19.3% [9.0%; 32.0%] | 10.2% [4.2%; 18.0%] | 10.2% [4.2%; 18.2%] |
| Deltacom | OFAT: alpha=0.5 | 39.3% [27.7%; 52.3%] | 29.2% [20.2%; 39.3%] | 21.5% [14.0%; 30.2%] |
| Deltacom | nastrojone ACO | 77.0% [64.0%; 88.3%] | 70.2% [57.8%; 81.8%] | 65.0% [53.5%; 76.5%] |
| Deltacom | bez feromonu | 62.7% [48.0%; 77.0%] | 55.3% [42.0%; 69.0%] | 55.3% [42.0%; 69.0%] |
| Deltacom | bez feromonu, to samo beta | 67.7% [54.3%; 80.3%] | 54.5% [41.3%; 67.7%] | 54.5% [41.3%; 67.7%] |

### Różnice na tych samych przebiegach

Jeśli przedział zawiera 0, dane nie rozstrzygają, która konfiguracja jest lepsza.

| topologia | faza | nastrojone − bazowa | nastrojone − bez feromonu | wpływ samego feromonu (to samo beta) |
|---|---|---|---|---|
| Ans | przed awarią | +48.0 p.p. [+33.1; +63.8] | +0.0 p.p. [+0.0; +0.0] | +0.0 p.p. [+0.0; +0.0] |
| Ans | po awarii, warm | +67.5 p.p. [+54.1; +79.8] | +0.0 p.p. [+0.0; +0.0] | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | przed awarią | +54.0 p.p. [+40.0; +67.7] | +1.0 p.p. [+0.0; +2.7] | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | po awarii, warm | +55.0 p.p. [+42.2; +67.0] | +5.9 p.p. [+1.1; +13.4] | +4.6 p.p. [+0.7; +10.7] |
| Deltacom | przed awarią | +57.7 p.p. [+45.0; +69.3] | +14.3 p.p. [+7.7; +21.7] | +9.3 p.p. [+3.7; +15.7] |
| Deltacom | po awarii, warm | +60.0 p.p. [+48.5; +71.2] | +14.8 p.p. [+9.2; +21.0] | +15.7 p.p. [+8.7; +22.8] |

### Czy pamięć feromonów pomaga? (within_5 po awarii)

| topologia | rola | warm − cold |
|---|---|---|
| Ans | bazowa | -13.3 p.p. [-20.9; -5.5] |
| Ans | OFAT: alpha=0.5 | -7.3 p.p. [-14.3; -0.2] |
| Ans | nastrojone ACO | +0.0 p.p. [+0.0; +0.0] |
| Ans | bez feromonu | +0.0 p.p. [+0.0; +0.0] |
| Ans | bez feromonu, to samo beta | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | bazowa | -5.0 p.p. [-11.3; +1.8] |
| Geant2010 | OFAT: alpha=0.5 | +8.5 p.p. [+3.2; +14.4] |
| Geant2010 | nastrojone ACO | +4.4 p.p. [+0.7; +9.8] |
| Geant2010 | bez feromonu | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | bez feromonu, to samo beta | +0.0 p.p. [+0.0; +0.0] |
| Deltacom | bazowa | +0.0 p.p. [-2.2; +2.3] |
| Deltacom | OFAT: alpha=0.5 | +7.7 p.p. [+3.7; +11.5] |
| Deltacom | nastrojone ACO | +5.2 p.p. [+1.2; +9.7] |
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
| Ans | przed awarią | bazowa | 0.00869 | 100.0% | 0.363 | 0.368 | 1 | 50 | 42× | 50.6% | 0.341 | 13.8 |
| Ans | przed awarią | OFAT: alpha=0.5 | 0.00869 | 100.0% | 0.359 | 0.379 | 1 | 50 | 44× | 62.1% | 0.358 | 14.6 |
| Ans | przed awarią | nastrojone ACO | 0.00869 | 100.0% | 0.369 | 0.399 | 1 | 50 | 46× | 100.0% | 0.393 | 15.6 |
| Ans | przed awarią | bez feromonu | 0.00869 | 100.0% | 0.359 | 0.403 | 1 | 50 | 46× | 100.0% | 0.39 | 16.8 |
| Ans | przed awarią | bez feromonu, to samo beta | 0.00869 | 100.0% | 0.354 | 0.371 | 1 | 50 | 43× | 100.0% | 0.367 | 16.5 |
| Geant2010 | przed awarią | bazowa | 0.0197 | 98.9% | 0.392 | 0.427 | 1 | 50 | 22× | 48.3% | 0.386 | 21 |
| Geant2010 | przed awarią | OFAT: alpha=0.5 | 0.0197 | 100.0% | 0.418 | 0.522 | 1 | 50 | 26× | 60.9% | 0.454 | 24.5 |
| Geant2010 | przed awarią | nastrojone ACO | 0.0197 | 100.0% | 0.445 | 0.595 | 2 | 50 | 30× | 100.0% | 0.561 | 20.2 |
| Geant2010 | przed awarią | bez feromonu | 0.0197 | 100.0% | 0.447 | 0.557 | 2 | 50 | 28× | 98.9% | 0.537 | 19.3 |
| Geant2010 | przed awarią | bez feromonu, to samo beta | 0.0197 | 100.0% | 0.431 | 0.812 | 2 | 50 | 41× | 100.0% | 0.77 | 20 |
| Deltacom | przed awarią | bazowa | 0.08 | 100.0% | 0.843 | 1.09 | 1 | 50 | 14× | 18.9% | 0.749 | 41.8 |
| Deltacom | przed awarią | OFAT: alpha=0.5 | 0.08 | 100.0% | 0.839 | 5.56 | 6.5 | 50 | 69× | 42.2% | 2.36 | 46 |
| Deltacom | przed awarią | nastrojone ACO | 0.08 | 100.0% | 0.841 | 8.76 | 11 | 50 | 109× | 73.3% | 3.13 | 37.7 |
| Deltacom | przed awarią | bez feromonu | 0.08 | 100.0% | 0.836 | 6.23 | 8 | 50 | 78× | 63.3% | 2.37 | 36.5 |
| Deltacom | przed awarią | bez feromonu, to samo beta | 0.08 | 100.0% | 0.807 | 6.4 | 8 | 50 | 80× | 67.8% | 2.05 | 37.2 |
| Ans | po awarii, warm | bazowa | 0.0363 | 90.8% | 0.562 | 0.588 | 1 | 50 | 16× | 33.3% | 0.421 | 19.8 |
| Ans | po awarii, warm | OFAT: alpha=0.5 | 0.0363 | 94.3% | 0.563 | 0.658 | 1 | 50 | 18× | 50.6% | 0.559 | 20.2 |
| Ans | po awarii, warm | nastrojone ACO | 0.0363 | 100.0% | 0.531 | 0.618 | 1 | 50 | 17× | 100.0% | 0.592 | 19.4 |
| Ans | po awarii, warm | bez feromonu | 0.0363 | 100.0% | 0.538 | 0.645 | 1 | 50 | 18× | 100.0% | 0.619 | 19.3 |
| Ans | po awarii, warm | bez feromonu, to samo beta | 0.0363 | 100.0% | 0.533 | 0.607 | 1 | 50 | 17× | 100.0% | 0.572 | 19.4 |
| Geant2010 | po awarii, warm | bazowa | 0.0721 | 93.1% | 0.812 | 0.86 | 1 | 50 | 12× | 42.5% | 0.569 | 28.3 |
| Geant2010 | po awarii, warm | OFAT: alpha=0.5 | 0.0721 | 98.9% | 0.814 | 1.03 | 1 | 50 | 14× | 60.9% | 0.758 | 29.6 |
| Geant2010 | po awarii, warm | nastrojone ACO | 0.0721 | 100.0% | 0.812 | 1.38 | 2 | 50 | 19× | 97.7% | 0.963 | 28.9 |
| Geant2010 | po awarii, warm | bez feromonu | 0.0721 | 100.0% | 0.75 | 2.28 | 4 | 50 | 32× | 90.8% | 1.84 | 22.6 |
| Geant2010 | po awarii, warm | bez feromonu, to samo beta | 0.0721 | 100.0% | 0.766 | 2.08 | 4 | 50 | 29× | 89.7% | 1.41 | 23.8 |
| Deltacom | po awarii, warm | bazowa | 0.225 | 88.9% | 1.6 | 1.81 | 1 | 50 | 8× | 11.1% | 1.14 | 51.9 |
| Deltacom | po awarii, warm | OFAT: alpha=0.5 | 0.225 | 97.8% | 1.66 | 7.31 | 9 | 50 | 32× | 35.6% | 2.46 | 54.9 |
| Deltacom | po awarii, warm | nastrojone ACO | 0.225 | 100.0% | 1.53 | 7.71 | 9 | 50 | 34× | 73.3% | 4.94 | 47.4 |
| Deltacom | po awarii, warm | bez feromonu | 0.225 | 100.0% | 1.64 | 13.9 | 15.5 | 50 | 62× | 54.4% | 5.78 | 42 |
| Deltacom | po awarii, warm | bez feromonu, to samo beta | 0.225 | 100.0% | 1.84 | 13.8 | 16 | 50 | 61× | 57.8% | 6.47 | 42.6 |

![Czas do trasy](08_czas.png)

## 7. Opłacalność ACO względem Dijkstry

Dijkstra to punkt odniesienia: czas 1× i zawsze optimum, także po awarii.

- **Stabilizacja / Dijkstra**: iloraz median czasu. Mediana ACO obejmuje tylko przebiegi z trasą.
- **Koszt jednej dobrej trasy**: łączny czas wszystkich przebiegów podzielony przez liczbę tych, które znalazły trasę do 5% od optimum, i odniesiony do średniego czasu Dijkstry. Udany przebieg liczy się do znalezienia takiej trasy, a nieudany jako cały budżet. To ocena korzystna dla ACO, bo w praktyce bez optimum nie wiadomo, kiedy można przerwać.
- **Dobra trasa szybciej niż Dijkstra**: odsetek wszystkich przebiegów, w których ACO znalazło trasę do 5% od optimum, zanim Dijkstra skończyłaby liczyć.

| topologia | faza | konfiguracja | przebiegi | trasa do 5% od optimum | stabilizacja / Dijkstra | koszt jednej dobrej trasy / Dijkstra | dobra trasa szybciej niż Dijkstra |
|---|---|---|---|---|---|---|---|
| Ans | przed awarią | bazowa | 87 | 50.6% [33.3%; 66.7%] | 42× | 1788× | 0.0% |
| Ans | przed awarią | OFAT: alpha=0.5 | 87 | 62.1% [46.0%; 77.4%] | 44× | 1279× | 0.0% |
| Ans | przed awarią | nastrojone ACO | 87 | 100.0% [100.0%; 100.0%] | 46× | 51× | 0.0% |
| Ans | przed awarią | bez feromonu | 87 | 100.0% [100.0%; 100.0%] | 46× | 53× | 0.0% |
| Ans | przed awarią | bez feromonu, to samo beta | 87 | 100.0% [100.0%; 100.0%] | 43× | 39× | 0.0% |
| Geant2010 | przed awarią | bazowa | 87 | 48.3% [33.3%; 63.2%] | 22× | 1346× | 0.0% |
| Geant2010 | przed awarią | OFAT: alpha=0.5 | 87 | 60.9% [47.1%; 74.7%] | 26× | 911× | 0.0% |
| Geant2010 | przed awarią | nastrojone ACO | 87 | 100.0% [100.0%; 100.0%] | 30× | 86× | 0.0% |
| Geant2010 | przed awarią | bez feromonu | 87 | 98.9% [96.6%; 100.0%] | 28× | 86× | 0.0% |
| Geant2010 | przed awarią | bez feromonu, to samo beta | 87 | 100.0% [100.0%; 100.0%] | 41× | 81× | 0.0% |
| Deltacom | przed awarią | bazowa | 90 | 18.9% [8.9%; 32.2%] | 14× | 3271× | 0.0% |
| Deltacom | przed awarią | OFAT: alpha=0.5 | 90 | 42.2% [30.0%; 56.7%] | 69× | 1134× | 0.0% |
| Deltacom | przed awarią | nastrojone ACO | 90 | 73.3% [58.9%; 86.7%] | 109× | 335× | 0.0% |
| Deltacom | przed awarią | bez feromonu | 90 | 63.3% [47.8%; 77.8%] | 78× | 426× | 0.0% |
| Deltacom | przed awarią | bez feromonu, to samo beta | 90 | 67.8% [52.2%; 82.2%] | 80× | 361× | 0.0% |
| Ans | po awarii, warm | bazowa | 87 | 33.3% [16.7%; 50.0%] | 16× | 1433× | 0.0% |
| Ans | po awarii, warm | OFAT: alpha=0.5 | 87 | 50.6% [34.5%; 65.6%] | 18× | 771× | 0.0% |
| Ans | po awarii, warm | nastrojone ACO | 87 | 100.0% [100.0%; 100.0%] | 17× | 28× | 0.0% |
| Ans | po awarii, warm | bez feromonu | 87 | 100.0% [100.0%; 100.0%] | 18× | 30× | 0.0% |
| Ans | po awarii, warm | bez feromonu, to samo beta | 87 | 100.0% [100.0%; 100.0%] | 17× | 30× | 0.0% |
| Geant2010 | po awarii, warm | bazowa | 87 | 42.5% [27.6%; 57.5%] | 12× | 724× | 0.0% |
| Geant2010 | po awarii, warm | OFAT: alpha=0.5 | 87 | 60.9% [46.0%; 75.9%] | 14× | 382× | 0.0% |
| Geant2010 | po awarii, warm | nastrojone ACO | 87 | 97.7% [93.1%; 100.0%] | 19× | 53× | 0.0% |
| Geant2010 | po awarii, warm | bez feromonu | 87 | 90.8% [81.6%; 97.7%] | 31× | 81× | 0.0% |
| Geant2010 | po awarii, warm | bez feromonu, to samo beta | 87 | 89.7% [79.3%; 97.7%] | 28× | 87× | 0.0% |
| Deltacom | po awarii, warm | bazowa | 90 | 11.1% [3.3%; 21.1%] | 8× | 2371× | 0.0% |
| Deltacom | po awarii, warm | OFAT: alpha=0.5 | 90 | 35.6% [21.1%; 51.1%] | 33× | 568× | 0.0% |
| Deltacom | po awarii, warm | nastrojone ACO | 90 | 73.3% [58.9%; 86.7%] | 34× | 138× | 0.0% |
| Deltacom | po awarii, warm | bez feromonu | 90 | 54.4% [38.9%; 70.0%] | 61× | 243× | 0.0% |
| Deltacom | po awarii, warm | bez feromonu, to samo beta | 90 | 57.8% [42.2%; 72.2%] | 61× | 211× | 0.0% |

![Opłacalność ACO względem Dijkstry](09_oplacalnosc.png)

## 8. Topologie

Wszystkie sieci po przetworzeniu przez `load_topology` (graf prosty, spójny, wagi w ms). Cogentco i Kdl są używane tylko w teście skalowalności (punkt 12).

| topologia | węzły | łącza | gęstość | stopień śr. / maks. | mosty | węzły bez współrzędnych | hyperedge | waga mediana / maks. [ms] | skoki optimum (pary walid.) mediana / maks. |
|---|---|---|---|---|---|---|---|---|---|
| Ans | 18 | 25 | 0.163 | 2.78 / 4 | 1 | 0 | 0 | 5.74 / 36.81 | 2 / 6 |
| Geant2010 | 37 | 56 | 0.084 | 3.03 / 9 | 6 | 0 | 0 | 4.19 / 25.72 | 3 / 6 |
| Deltacom | 113 | 161 | 0.025 | 2.85 / 9 | 10 | 12 | 0 | 1.22 / 3.26 | 7 / 15 |
| Cogentco | 197 | 243 | 0.013 | 2.47 / 9 | 32 | 11 | 11 | 1.92 / 44.82 | 9.5 / 22 |
| Kdl | 754 | 895 | 0.003 | 2.37 / 7 | 74 | 28 | 28 | 0.80 / 1.63 | 23.5 / 44 |

## 9. Nastrojone ACO na parach walidacyjnych

Konfiguracja α=0,5, β=0,5, ρ=0,1, Q=0,01, budżet 20×50 przed awarią i 10×50 po niej. Koszt to koszt trasy ACO podzielony przez optimum Dijkstry na tym samym grafie (mediana i 95. centyl tylko z przebiegów z trasą).

| topologia | faza | awaria | n | trasa | optimum | within_5 [95% CI] | mediana / 95. centyl kosztu |
|---|---|---|---|---|---|---|---|
| Ans | przed awarią | – | 300 | 100.0% | 100.0% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Ans | po awarii, warm | wszystkie | 520 | 100.0% | 99.8% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Ans | po awarii, warm | łącze | 290 | 100.0% | 100.0% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Ans | po awarii, warm | węzeł | 230 | 100.0% | 99.6% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Ans | po awarii, cold | wszystkie | 520 | 100.0% | 100.0% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Ans | po awarii, cold | łącze | 290 | 100.0% | 100.0% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Ans | po awarii, cold | węzeł | 230 | 100.0% | 100.0% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Geant2010 | przed awarią | – | 300 | 100.0% | 99.7% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Geant2010 | po awarii, warm | wszystkie | 540 | 100.0% | 96.3% | 98.7% [96.0%; 100.0%] | 1.000 / 1.000 |
| Geant2010 | po awarii, warm | łącze | 290 | 100.0% | 95.2% | 97.6% [92.8%; 100.0%] | 1.000 / 1.000 |
| Geant2010 | po awarii, warm | węzeł | 250 | 100.0% | 97.6% | 100.0% [100.0%; 100.0%] | 1.000 / 1.000 |
| Geant2010 | po awarii, cold | wszystkie | 540 | 100.0% | 91.3% | 94.3% [88.0%; 99.1%] | 1.000 / 1.099 |
| Geant2010 | po awarii, cold | łącze | 290 | 100.0% | 91.0% | 93.8% [85.5%; 99.7%] | 1.000 / 1.101 |
| Geant2010 | po awarii, cold | węzeł | 250 | 100.0% | 91.6% | 94.8% [88.4%; 99.6%] | 1.000 / 1.051 |
| Deltacom | przed awarią | – | 300 | 100.0% | 66.7% | 77.0% [64.0%; 88.3%] | 1.000 / 1.170 |
| Deltacom | po awarii, warm | wszystkie | 600 | 100.0% | 56.3% | 70.2% [57.8%; 81.8%] | 1.000 / 1.217 |
| Deltacom | po awarii, warm | łącze | 300 | 100.0% | 53.7% | 66.7% [53.0%; 78.7%] | 1.000 / 1.211 |
| Deltacom | po awarii, warm | węzeł | 300 | 100.0% | 59.0% | 73.7% [61.0%; 86.0%] | 1.000 / 1.224 |
| Deltacom | po awarii, cold | wszystkie | 600 | 100.0% | 53.8% | 65.0% [53.5%; 76.5%] | 1.000 / 1.278 |
| Deltacom | po awarii, cold | łącze | 300 | 100.0% | 51.0% | 60.3% [46.7%; 73.3%] | 1.000 / 1.283 |
| Deltacom | po awarii, cold | węzeł | 300 | 100.0% | 56.7% | 69.7% [57.0%; 81.0%] | 1.000 / 1.275 |

Awaria łącza a awaria węzła: różnica na tych samych parach i seedach (w parze, w której są oba scenariusze). Awaria węzła usuwa kilka łączy naraz, więc nowa trasa bywa dłuższa.

| topologia | par z obiema awariami | łącze − węzeł (warm, te same pary i seedy) |
|---|---|---|
| Ans | 23 | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | 25 | -2.8 p.p. [-8.4; +0.0] |
| Deltacom | 30 | -7.0 p.p. [-16.0; +2.0] |

![Rozkład odchylenia od optimum](10_jakosc_nastrojonego_aco.png)

## 10. Trzy kolejne awarie łączy

Każda awaria trafia w łącze aktualnej trasy Dijkstry (bez łączy odcinających cel). Warm zachowuje feromon z poprzedniej fazy, cold zaczyna od zera. Budżet po każdej awarii 10×50.

| topologia | awaria | sekwencje | optimum / optimum przed awarią | skoki optimum (mediana) | within_5 warm | within_5 cold | warm − cold |
|---|---|---|---|---|---|---|---|
| Ans | 1 | 29 | 1.28 | 4 | 100.0% [100.0%; 100.0%] | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | 2 | 29 | 2.63 | 6 | 96.2% [91.0%; 99.7%] | 100.0% [100.0%; 100.0%] | -3.8 p.p. [-9.0; -0.3] |
| Ans | 3 | 29 | 2.87 | 7 | 90.3% [80.7%; 98.2%] | 99.7% [98.9%; 100.0%] | -9.3 p.p. [-19.3; -1.4] |
| Geant2010 | 1 | 29 | 1.29 | 4 | 97.6% [92.8%; 100.0%] | 93.8% [85.5%; 99.7%] | +3.8 p.p. [+0.3; +8.3] |
| Geant2010 | 2 | 29 | 1.55 | 5 | 92.8% [86.9%; 97.6%] | 90.7% [81.0%; 98.3%] | +2.1 p.p. [-3.1; +7.6] |
| Geant2010 | 3 | 29 | 1.82 | 6 | 92.8% [84.8%; 98.6%] | 85.5% [74.5%; 94.5%] | +7.2 p.p. [+1.7; +14.5] |
| Deltacom | 1 | 30 | 1.10 | 9 | 66.7% [53.0%; 78.7%] | 60.3% [46.7%; 73.3%] | +6.3 p.p. [+2.0; +11.0] |
| Deltacom | 2 | 30 | 1.30 | 9.5 | 66.3% [54.0%; 78.7%] | 58.0% [43.7%; 71.7%] | +8.3 p.p. [+1.7; +15.3] |
| Deltacom | 3 | 30 | 1.51 | 11 | 64.0% [51.3%; 76.3%] | 51.3% [38.7%; 65.0%] | +12.7 p.p. [+5.3; +20.3] |

![Trzy kolejne awarie](11_kolejne_awarie.png)

## 11. Liczebność kolonii i stały budżet

Przed awarią zawsze 20×50. Różnice względem 10×50 na tych samych przebiegach (para, seed, awaria).

| topologia | wariant | budżet po awarii | konstrukcje | within_5 [95% CI] | względem 10×50 |
|---|---|---|---|---|---|
| Ans | warm | 5×50 | 250 | 99.8% [99.4%; 100.0%] | -0.2 p.p. [-0.6; +0.0] |
| Ans | warm | 10×50 | 500 | 100.0% [100.0%; 100.0%] | ref. |
| Ans | warm | 20×50 | 1000 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | warm | 40×50 | 2000 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | warm | 5×100 | 500 | 99.8% [99.4%; 100.0%] | -0.2 p.p. [-0.6; +0.0] |
| Ans | warm | 20×25 | 500 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | warm | 50×10 | 500 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | cold | 5×50 | 250 | 99.8% [99.4%; 100.0%] | -0.2 p.p. [-0.6; +0.0] |
| Ans | cold | 10×50 | 500 | 100.0% [100.0%; 100.0%] | ref. |
| Ans | cold | 20×50 | 1000 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | cold | 40×50 | 2000 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | cold | 5×100 | 500 | 99.8% [99.4%; 100.0%] | -0.2 p.p. [-0.6; +0.0] |
| Ans | cold | 20×25 | 500 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Ans | cold | 50×10 | 500 | 100.0% [100.0%; 100.0%] | +0.0 p.p. [+0.0; +0.0] |
| Geant2010 | warm | 5×50 | 250 | 95.4% [91.1%; 98.8%] | -3.3 p.p. [-6.3; -1.0] |
| Geant2010 | warm | 10×50 | 500 | 98.7% [96.0%; 100.0%] | ref. |
| Geant2010 | warm | 20×50 | 1000 | 99.4% [98.3%; 100.0%] | +0.7 p.p. [+0.0; +2.3] |
| Geant2010 | warm | 40×50 | 2000 | 99.8% [99.4%; 100.0%] | +1.1 p.p. [+0.0; +3.4] |
| Geant2010 | warm | 5×100 | 500 | 96.5% [93.1%; 99.1%] | -2.2 p.p. [-4.3; -0.5] |
| Geant2010 | warm | 20×25 | 500 | 97.8% [94.7%; 99.8%] | -0.9 p.p. [-2.1; +0.0] |
| Geant2010 | warm | 50×10 | 500 | 97.2% [94.1%; 99.8%] | -1.5 p.p. [-3.9; +0.2] |
| Geant2010 | cold | 5×50 | 250 | 90.4% [81.3%; 97.5%] | -3.9 p.p. [-7.5; -1.1] |
| Geant2010 | cold | 10×50 | 500 | 94.3% [88.0%; 99.1%] | ref. |
| Geant2010 | cold | 20×50 | 1000 | 98.5% [96.2%; 100.0%] | +4.3 p.p. [+0.8; +8.7] |
| Geant2010 | cold | 40×50 | 2000 | 99.4% [98.3%; 100.0%] | +5.2 p.p. [+0.9; +10.9] |
| Geant2010 | cold | 5×100 | 500 | 95.9% [91.4%; 99.6%] | +1.7 p.p. [+0.2; +4.0] |
| Geant2010 | cold | 20×25 | 500 | 95.0% [88.3%; 99.6%] | +0.7 p.p. [-0.8; +2.6] |
| Geant2010 | cold | 50×10 | 500 | 93.5% [85.7%; 99.0%] | -0.7 p.p. [-2.8; +0.8] |
| Deltacom | warm | 5×50 | 250 | 61.7% [48.5%; 74.2%] | -8.5 p.p. [-11.8; -5.5] |
| Deltacom | warm | 10×50 | 500 | 70.2% [57.8%; 81.8%] | ref. |
| Deltacom | warm | 20×50 | 1000 | 80.3% [69.3%; 90.2%] | +10.2 p.p. [+6.7; +13.8] |
| Deltacom | warm | 40×50 | 2000 | 85.3% [75.0%; 94.3%] | +15.2 p.p. [+10.2; +20.7] |
| Deltacom | warm | 5×100 | 500 | 71.2% [58.8%; 82.7%] | +1.0 p.p. [-1.2; +3.0] |
| Deltacom | warm | 20×25 | 500 | 71.2% [59.0%; 83.0%] | +1.0 p.p. [-1.8; +3.7] |
| Deltacom | warm | 50×10 | 500 | 73.0% [61.2%; 84.0%] | +2.8 p.p. [-0.5; +6.3] |
| Deltacom | cold | 5×50 | 250 | 51.8% [38.3%; 65.3%] | -13.2 p.p. [-18.3; -8.8] |
| Deltacom | cold | 10×50 | 500 | 65.0% [53.5%; 76.5%] | ref. |
| Deltacom | cold | 20×50 | 1000 | 75.3% [63.8%; 86.0%] | +10.3 p.p. [+6.2; +14.7] |
| Deltacom | cold | 40×50 | 2000 | 82.7% [71.7%; 92.2%] | +17.7 p.p. [+11.7; +24.0] |
| Deltacom | cold | 5×100 | 500 | 67.0% [54.0%; 79.2%] | +2.0 p.p. [-1.8; +5.7] |
| Deltacom | cold | 20×25 | 500 | 60.0% [47.0%; 72.3%] | -5.0 p.p. [-8.3; -1.8] |
| Deltacom | cold | 50×10 | 500 | 59.5% [46.5%; 72.3%] | -5.5 p.p. [-9.0; -1.8] |

![Liczebność kolonii i podział budżetu](12_kolonia_i_budzet.png)

## 12. Skalowalność: Cogentco i Kdl

Te same reguły co w walidacji (30 par, seedy 0–9, awaria łącza i węzła z trasy Dijkstry), konfiguracja bez ponownego strojenia. Budżet referencyjny jak w walidacji i zwiększony 4×.

| topologia | faza | budżet | n | trasa | within_5 [95% CI] | mediana kosztu | x4 − ref |
|---|---|---|---|---|---|---|---|
| Cogentco | przed awarią | 20×50 / 10×50 | 300 | 72.3% | 60.0% [43.3%; 76.3%] | 1.000 | ref. |
| Cogentco | przed awarią | 40×100 / 20×100 | 300 | 88.3% | 71.0% [55.7%; 85.7%] | 1.000 | +11.0 p.p. [+5.0; +18.0] |
| Cogentco | po awarii, warm | 20×50 / 10×50 | 600 | 69.0% | 55.5% [40.5%; 70.5%] | 1.000 | ref. |
| Cogentco | po awarii, warm | 40×100 / 20×100 | 600 | 89.3% | 66.8% [52.7%; 80.8%] | 1.000 | +11.3 p.p. [+5.3; +18.0] |
| Cogentco | po awarii, cold | 20×50 / 10×50 | 600 | 63.8% | 46.5% [31.5%; 62.0%] | 1.000 | ref. |
| Cogentco | po awarii, cold | 40×100 / 20×100 | 600 | 75.7% | 62.0% [46.8%; 76.5%] | 1.000 | +15.5 p.p. [+8.7; +23.0] |
| Kdl | przed awarią | 20×50 / 10×50 | 300 | 85.0% | 38.3% [24.0%; 53.0%] | 1.105 | ref. |
| Kdl | przed awarią | 40×100 / 20×100 | 300 | 98.3% | 59.0% [44.0%; 73.0%] | 1.017 | +20.7 p.p. [+12.3; +30.0] |
| Kdl | po awarii, warm | 20×50 / 10×50 | 590 | 76.1% | 32.4% [20.7%; 45.3%] | 1.091 | ref. |
| Kdl | po awarii, warm | 40×100 / 20×100 | 590 | 91.7% | 44.1% [30.2%; 58.5%] | 1.062 | +11.7 p.p. [+5.3; +18.8] |
| Kdl | po awarii, cold | 20×50 / 10×50 | 590 | 59.5% | 21.2% [10.7%; 32.9%] | 1.197 | ref. |
| Kdl | po awarii, cold | 40×100 / 20×100 | 590 | 84.4% | 37.8% [25.4%; 50.9%] | 1.078 | +16.6 p.p. [+10.8; +22.8] |

### Wrażliwość na węzły hyperedge (budżet referencyjny, wszystkie fazy)

| topologia | podzbiór | przebiegi | par | within_5 [95% CI] |
|---|---|---|---|---|
| Cogentco | wszystkie przebiegi | 1500 | 30 | 52.8% [38.3%; 67.7%] |
| Cogentco | bez hyperedge jako źródła lub celu | 1250 | 25 | 60.5% [44.5%; 75.4%] |
| Cogentco | bez hyperedge na trasie optymalnej | 840 | 25 | 66.4% [49.0%; 82.9%] |
| Cogentco | bez awarii hyperedge | 1360 | 30 | 56.5% [42.0%; 70.3%] |
| Cogentco | bez żadnego z powyższych | 690 | 20 | 75.5% [55.4%; 92.3%] |
| Kdl | wszystkie przebiegi | 1480 | 30 | 29.1% [18.0%; 41.1%] |
| Kdl | bez hyperedge jako źródła lub celu | 1380 | 28 | 28.4% [17.5%; 40.4%] |
| Kdl | bez hyperedge na trasie optymalnej | 430 | 14 | 40.7% [20.8%; 60.6%] |
| Kdl | bez awarii hyperedge | 1420 | 30 | 28.7% [17.7%; 40.8%] |
| Kdl | bez żadnego z powyższych | 430 | 14 | 40.7% [20.8%; 60.6%] |

### Czas obliczeń (mediany, serwer, jeden proces)

| topologia | budżet | faza | Dijkstra [ms] | pierwsza trasa [ms] | do 5% [ms]* | cały budżet [ms] | budżet / Dijkstra |
|---|---|---|---|---|---|---|---|
| Cogentco | 20×50 / 10×50 | przed awarią | 0.099 | 0.93 | 2.34 | 23.6 | 239× |
| Cogentco | 20×50 / 10×50 | po awarii, warm | 0.320 | 1.76 | 1.93 | 36.6 | 114× |
| Cogentco | 20×50 / 10×50 | po awarii, cold | 0.320 | 3.20 | 4.74 | 31.6 | 99× |
| Cogentco | 40×100 / 20×100 | przed awarią | 0.099 | 1.50 | 4.43 | 127.5 | 1292× |
| Cogentco | 40×100 / 20×100 | po awarii, warm | 0.320 | 2.85 | 3.00 | 197.4 | 617× |
| Cogentco | 40×100 / 20×100 | po awarii, cold | 0.320 | 4.77 | 8.86 | 143.8 | 449× |
| Kdl | 20×50 / 10×50 | przed awarią | 0.524 | 6.01 | 11.39 | 46.8 | 89× |
| Kdl | 20×50 / 10×50 | po awarii, warm | 1.472 | 5.72 | 9.41 | 86.6 | 59× |
| Kdl | 20×50 / 10×50 | po awarii, cold | 1.472 | 17.66 | 23.75 | 74.1 | 50× |
| Kdl | 40×100 / 20×100 | przed awarią | 0.524 | 8.30 | 38.26 | 209.8 | 400× |
| Kdl | 40×100 / 20×100 | po awarii, warm | 1.472 | 7.12 | 20.37 | 373.5 | 254× |
| Kdl | 40×100 / 20×100 | po awarii, cold | 1.472 | 28.35 | 65.50 | 305.9 | 208× |

\* tylko przebiegi, które osiągnęły trasę do 5% od optimum.

![within_5 a liczba skoków w pięciu sieciach](13_skalowanie_dlugosc_trasy.png)

![Czas a rozmiar sieci](14_skalowanie_czas.png)
