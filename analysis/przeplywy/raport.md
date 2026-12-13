# Routing wielu przepływów: Dijkstra a ACO

Optimum w zbiorze tras kandydackich pochodzi z zapisanych danych referencyjnych (data/multiflow/milp_reference.csv,
pochodzenie w data/multiflow/zrodlo.json). Luka = MLU / MLU_opt - 1; ACO uśrednione po 5 seedach w obrębie
instancji. Przedziały 95%: bootstrap po scenariuszach ruchu (poziomy, fazy i seedy jednego scenariusza są zależne).

## 1. Dane i instancje

| topologia | scenariusze | mnożniki poziomów | zapotrzebowanie łączne, bliskie [Mb/s] (mediana) | tras kandydackich / przepływ | podobieństwo tras kandydackich (Jaccard) | optimum potwierdzone |
|---|---|---|---|---|---|---|
| Geant2010 | 20 | 0.188 / 0.339 / 0.49 | 372 | 4.90 | 0.28 | 100% |
| Deltacom | 20 | 0.172 / 0.309 / 0.446 | 328 | 4.99 | 0.35 | 100% |

20 przepływów, przepustowość 100 Mb/s, awaria najbardziej obciążonego łącza routingu Dijkstrą, które nie rozłącza żadnej pary. Poziomy ruchu to wspólne przeskalowanie tych samych zapotrzebowań, więc optymalny przydział jest na każdym poziomie (prawie) ten sam; zmienia się wartość MLU i to, czy przeciążenia da się uniknąć. Nie są to trzy niezależne problemy.

## 2. Wyniki wszystkich sieci, poziomów i faz

D = Dijkstra (niezależne najkrótsze trasy), opt. = optimum w zbiorze tras kandydackich (dane referencyjne). Przeciążone łącza i nadmiar to średnie po scenariuszach; nadmiar to suma max(0, L_e − C_e). ACO = opt.: odsetek przebiegów z MLU równym optimum.

| sieć | poziom | faza | MLU med. D / ACO / opt | bez przeciążeń D / ACO / opt | przeciążone łącza D / ACO | nadmiar [Mb/s] D / ACO | koszt tras ACO wzgl. D | luka do opt. D / ACO | ACO = opt. |
|---|---|---|---|---|---|---|---|---|---|
| Geant2010 | niskie | przed awarią | 80% / 52% / 52% | 95% / 100% / 100% | 0.05 / 0.00 | 0.2 / 0.0 | +4.9% | 51.4% / 2.4% | 60% |
| Geant2010 | niskie | po awarii | 80% / 61% / 61% | 75% / 85% / 85% | 0.55 / 0.25 | 13.8 / 4.2 | +5.3% | 34.1% / 1.0% | 78% |
| Geant2010 | bliskie | przed awarią | 142% / 94% / 92% | 20% / 50% / 50% | 2.65 / 1.48 | 81.5 / 16.1 | +5.6% | 51.5% / 2.2% | 55% |
| Geant2010 | bliskie | po awarii | 145% / 108% / 108% | 20% / 39% / 40% | 3.15 / 2.04 | 130.6 / 66.3 | +5.4% | 34.2% / 1.0% | 74% |
| Geant2010 | wysokie | przed awarią | 205% / 138% / 134% | 0% / 20% / 25% | 5.90 / 4.89 | 289.1 / 146.6 | +5.4% | 51.6% / 2.4% | 52% |
| Geant2010 | wysokie | po awarii | 209% / 156% / 156% | 0% / 10% / 10% | 6.40 / 6.31 | 391.9 / 261.7 | +5.3% | 34.2% / 0.9% | 76% |
| Deltacom | niskie | przed awarią | 60% / 42% / 42% | 100% / 100% / 100% | 0.00 / 0.00 | 0.0 / 0.0 | +3.9% | 43.0% / 2.0% | 77% |
| Deltacom | niskie | po awarii | 68% / 50% / 50% | 90% / 100% / 100% | 0.30 / 0.00 | 4.0 / 0.0 | +3.3% | 46.0% / 0.9% | 90% |
| Deltacom | bliskie | przed awarią | 110% / 75% / 74% | 40% / 88% / 90% | 2.30 / 0.87 | 60.6 / 28.8 | +3.8% | 42.8% / 1.8% | 80% |
| Deltacom | bliskie | po awarii | 123% / 90% / 90% | 20% / 65% / 65% | 3.00 / 1.58 | 103.2 / 40.5 | +3.5% | 46.2% / 0.7% | 89% |
| Deltacom | wysokie | przed awarią | 160% / 108% / 107% | 0% / 39% / 45% | 6.85 / 4.36 | 266.2 / 153.7 | +4.0% | 43.1% / 1.9% | 72% |
| Deltacom | wysokie | po awarii | 176% / 130% / 130% | 0% / 20% / 20% | 8.30 / 6.74 | 395.1 / 229.1 | +3.6% | 46.2% / 0.8% | 87% |

### Różnice ACO − Dijkstra na tych samych instancjach (95% CI)

| sieć | poziom | faza | MLU: ACO − Dijkstra | bez przeciążeń: ACO − Dijkstra | nadmiar: ACO − Dijkstra [Mb/s] |
|---|---|---|---|---|---|
| Geant2010 | niskie | przed awarią | -22.5 p.p. [-28.3; -16.6] | +5.0 p.p. [+0.0; +15.0] | -0.2 [-0.6; +0.0] |
| Geant2010 | niskie | po awarii | -18.8 p.p. [-25.7; -12.3] | +10.0 p.p. [+0.0; +25.0] | -9.7 [-20.0; -1.1] |
| Geant2010 | bliskie | przed awarią | -40.8 p.p. [-51.1; -30.4] | +30.0 p.p. [+10.0; +50.0] | -65.3 [-99.6; -35.6] |
| Geant2010 | bliskie | po awarii | -34.1 p.p. [-46.4; -22.2] | +19.0 p.p. [+4.0; +38.0] | -64.2 [-94.5; -34.9] |
| Geant2010 | wysokie | przed awarią | -58.9 p.p. [-74.0; -43.7] | +20.0 p.p. [+5.0; +38.0] | -142.5 [-201.1; -94.0] |
| Geant2010 | wysokie | po awarii | -49.4 p.p. [-67.3; -32.4] | +10.0 p.p. [+0.0; +25.0] | -130.2 [-185.1; -77.8] |
| Deltacom | niskie | przed awarią | -16.6 p.p. [-21.1; -12.6] | +0.0 p.p. [+0.0; +0.0] | +0.0 [+0.0; +0.0] |
| Deltacom | niskie | po awarii | -21.0 p.p. [-28.5; -14.2] | +10.0 p.p. [+0.0; +25.0] | -4.0 [-11.2; +0.0] |
| Deltacom | bliskie | przed awarią | -29.8 p.p. [-37.9; -22.7] | +48.0 p.p. [+28.0; +68.0] | -31.8 [-65.6; -10.9] |
| Deltacom | bliskie | po awarii | -38.1 p.p. [-51.4; -26.0] | +45.0 p.p. [+25.0; +65.0] | -62.8 [-111.0; -25.7] |
| Deltacom | wysokie | przed awarią | -43.1 p.p. [-54.7; -32.8] | +39.0 p.p. [+20.0; +60.0] | -112.6 [-157.6; -69.3] |
| Deltacom | wysokie | po awarii | -54.9 p.p. [-74.3; -37.5] | +20.0 p.p. [+5.0; +40.0] | -165.9 [-230.1; -108.0] |

### Luka do optimum według tego, czy przeciążenia da się uniknąć (poziom bliskie)

| sieć | faza | optimum | instancje | luka Dijkstra | luka ACO |
|---|---|---|---|---|---|
| Geant2010 | przed awarią | > 100% (nieuniknione) | 10 | 34.5% | 0.5% |
| Geant2010 | przed awarią | ≤ 100% (da się uniknąć) | 10 | 68.5% | 4.0% |
| Geant2010 | po awarii | > 100% (nieuniknione) | 12 | 21.7% | 0.0% |
| Geant2010 | po awarii | ≤ 100% (da się uniknąć) | 8 | 52.9% | 2.6% |
| Deltacom | przed awarią | > 100% (nieuniknione) | 2 | 11.6% | 0.0% |
| Deltacom | przed awarią | ≤ 100% (da się uniknąć) | 18 | 46.2% | 2.0% |
| Deltacom | po awarii | > 100% (nieuniknione) | 7 | 32.7% | 0.1% |
| Deltacom | po awarii | ≤ 100% (da się uniknąć) | 13 | 53.4% | 1.0% |

### Wpływ awarii (poziom bliskie)

| sieć | metoda | MLU przed (mediana) | MLU po (mediana) | po / przed (mediana) |
|---|---|---|---|---|
| Geant2010 | Dijkstra | 142% | 145% | 1.14 |
| Geant2010 | ACO | 94% | 108% | 1.29 |
| Geant2010 | optimum | 92% | 108% | 1.30 |
| Deltacom | Dijkstra | 110% | 123% | 1.16 |
| Deltacom | ACO | 75% | 90% | 1.05 |
| Deltacom | optimum | 74% | 90% | 1.03 |

## 3. Czas obliczeń (mediany, poziom bliskie, serwer, jeden proces)

| sieć | faza | Dijkstra, 20 przepływów [ms] | trasy kandydackie (Yen) [ms] | ACO: optymalizacja [ms] | ACO: do końcowego najlepszego [ms] | ACO: całość [ms] | ACO / Dijkstra |
|---|---|---|---|---|---|---|---|
| Geant2010 | przed awarią | 0.62 | 13.7 | 44.7 | 40.5 | 58.2 | 93× |
| Geant2010 | po awarii | 0.62 | 14.0 | 45.3 | 41.8 | 59.2 | 95× |
| Deltacom | przed awarią | 1.60 | 37.2 | 56.4 | 53.4 | 94.0 | 59× |
| Deltacom | po awarii | 1.63 | 41.6 | 57.1 | 53.6 | 98.7 | 61× |

Czas do końcowego najlepszego rozwiązania jest znany dopiero po całym budżecie (500 przydziałów) i nie jest momentem, w którym ACO mogłoby się samo zatrzymać.

## 4. Zbieżność ACO (średnia luka najlepszego dotąd przydziału po k konstrukcjach, poziom bliskie)

| sieć | faza | 1 | 2 | 5 | 10 | 20 | 50 | 100 | 200 | 500 |
|---|---|---|---|---|---|---|---|---|---|---|
| Geant2010 | przed awarią | 50.8% | 36.6% | 25.6% | 20.7% | 16.2% | 12.1% | 8.5% | 4.7% | 2.2% |
| Geant2010 | po awarii | 34.0% | 24.5% | 16.2% | 11.6% | 8.6% | 5.2% | 3.7% | 2.1% | 1.0% |
| Deltacom | przed awarią | 27.4% | 21.6% | 16.6% | 13.3% | 10.0% | 6.1% | 4.4% | 2.5% | 1.8% |
| Deltacom | po awarii | 26.0% | 19.8% | 14.5% | 11.2% | 9.0% | 5.7% | 3.8% | 1.7% | 0.7% |

## 5. Metody porównawcze z pierwotnego przebiegu (archiwalnie)

Te same instancje, budżet wielokrotnej zachłannej 500 konstrukcji jak ACO. Metody nie są częścią końcowego kodu; liczby służą tylko dyskusji ograniczeń.

| sieć | faza | metoda | luka do optimum | optymalizacja [ms] (mediana) |
|---|---|---|---|---|
| Geant2010 | przed awarią | zachłanna | 11.9% | 0.07 |
| Geant2010 | przed awarią | wielokrotna zachłanna | 0.5% | 28.14 |
| Geant2010 | po awarii | zachłanna | 7.3% | 0.07 |
| Geant2010 | po awarii | wielokrotna zachłanna | 0.3% | 28.83 |
| Deltacom | przed awarią | zachłanna | 19.5% | 0.10 |
| Deltacom | przed awarią | wielokrotna zachłanna | 0.3% | 39.39 |
| Deltacom | po awarii | zachłanna | 14.4% | 0.10 |
| Deltacom | po awarii | wielokrotna zachłanna | 0.4% | 40.01 |

## 6. Wykresy

![MLU Dijkstry i ACO na trzech poziomach ruchu](m1_mlu.png)

![Odsetek instancji bez przeciążenia](m2_bez_przeciazen.png)

![Liczba i wielkość przeciążeń po awarii](m3_przeciazenia.png)

![Koszt tras i czas obliczeń](m4_koszt_i_czas.png)

![Zbieżność ACO](m5_zbieznosc.png)

![Przykładowy rozkład obciążenia łączy po awarii](m6_mapa_obciazen.png)

Przykład wybrano regułą: Deltacom, poziom bliskie, po awarii, scenariusz z medianą ilorazu MLU Dijkstry do MLU ACO (seed 0) — Deltacom/skupiony/4, profil skupiony. Przydziały odtworzono z zapisanego seeda i sprawdzono zgodność MLU z zapisanym wynikiem. Rysunek ilustruje wynik, nie zastępuje wyników zbiorczych.
