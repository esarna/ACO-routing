# Wnioski z eksperymentów: ACO i Dijkstra

## Najważniejsze wnioski

1. **Słabe wyniki ACO wynikały w dużej mierze z doboru parametrów.** Po dostrojeniu odsetek tras najwyżej
   5% droższych od optimum wzrósł o 48–69 p.p. względem konfiguracji bazowej.
2. **Najlepsza konfiguracja z siatki to α=0,25, β=0,5, ρ=0,05, Q=1.** Na Ans i Geant2010 prawie wszystkie
   trasy są najwyżej 5% droższe od optimum, a na Deltacom ok. 70%.
3. **Większość tej poprawy nie wymaga feromonu.** Przy tym samym β feromon daje mierzalny zysk tylko na
   Deltacom (+5,0 p.p. przed awarią, +8,5 p.p. po niej) i po awarii na Geant2010 (+2,2 p.p.).
4. **Nie wykazano, że po dostrojeniu pomaga pamięć feromonów sprzed awarii** (warm względem cold).
5. **Dijkstra pozostaje lepsza w tym zadaniu.** Zawsze znajduje optimum i jest ok. 400–2800 razy szybsza od
   nastrojonego ACO.

## Jak czytać wyniki

- **`within_5`** to główna miara: odsetek **wszystkich** przebiegów z trasą najwyżej 5% droższą od optimum
  Dijkstry. Brak trasy liczy się jako porażka. Sama mediana `cost_ratio` może wprowadzać w błąd, bo pomija
  przebiegi bez trasy. W eksperymencie z jednym zmienianym parametrem mediana na Ans wynosi 1,000 w 8 z 9
  konfiguracji, a `within_5` waha się od 42% do 64%.
- **Zakresy w nawiasach kwadratowych** to 95% przedziały z bootstrapu po parach źródło–cel. Przebiegi tej
  samej pary są zależne, dlatego losowane są całe pary. Różnice podano w punktach procentowych (p.p.). Jeśli
  przedział różnicy obejmuje 0, dane nie rozstrzygają, który wariant jest lepszy.
- **Warm** to ACO z feromonami sprzed awarii, a **cold** to ACO uruchomione po awarii od zera.
- **Konfiguracja bazowa** to α=1, β=2, ρ=0,1, Q=100.

| Eksperyment | Zakres (na każdą sieć) | Co jest uszkadzane |
|---|---|---|
| ACO bazowe i Dijkstra | 100 par, 10 seedów dla ACO | pierwsze łącze trasy Dijkstry |
| Warm i cold | 10 par, 10 seedów | łącze lub węzeł na trasie **ACO** |
| Jeden parametr naraz | 20 par, 10 seedów, 9 konfiguracji | łącze lub węzeł na trasie Dijkstry |
| Siatka | 20 par, 3 seedy, 147 konfiguracji | łącze lub węzeł na trasie Dijkstry |
| Walidacja | 30 nowych par, 10 seedów | łącze lub węzeł na trasie Dijkstry |

Wyniki po awarii z różnych eksperymentów **nie są wprost porównywalne**, bo różnią się sposobem wyboru
awarii i budżetem ACO. W siatce i walidacji budżet to 20 mrówek × 50 iteracji przed awarią
i 10 mrówek × 50 iteracji po niej.

## 1. Bazowe ACO na tle Dijkstry

Wyniki przed awarią:

| Sieć | Trasa znaleziona | Trasa optymalna | `within_5` | Mediana kosztu / optimum |
|---|---|---|---|---|
| Ans | 100% | 48,8% | 56,7% | 1,016 |
| Geant2010 | 97,6% | 37,3% | 41,5% | 1,163 |
| Deltacom | 100% | 19,3% | 22,6% | 1,490 |

- Przed awarią głównym problemem bazowego ACO jest jakość tras, a nie samo ich znalezienie.
- **Na Deltacom jakość spada wraz z długością trasy.** Mediana kosztu względem optimum rośnie z 1,00 przy
  1–2 skokach do 1,68 przy co najmniej 10. Na Ans takiej zależności nie widać, a na Geant2010 nie jest
  równomierna. Trzy sieci nie wystarczą, żeby oddzielić wpływ rozmiaru sieci od jej struktury.
- **Awaria trafia w trasę ACO tylko w 55–64% przypadków**, bo uszkadzane jest łącze z trasy Dijkstry.
  Przypadki z trafieniem i bez niego warto podawać osobno.

## 2. Zmiana jednego parametru naraz

Zmiana `within_5` po awarii względem konfiguracji bazowej, po 100 iteracjach (w p.p.):

| Zmiana | Ans (bazowo 51,5%) | Geant2010 (bazowo 33,9%) | Deltacom (bazowo 4,6%) |
|---|---|---|---|
| **α = 0,5** | **+12,1** [+3,5; +22,1] | **+27,4** [+12,4; +42,5] | **+10,0** [+2,0; +18,9] |
| α = 2 | −9,1 [−17,5; −1,8] | −7,4 [−16,0; −0,3] | −2,2 [−4,3; −0,5] |
| β = 1 | +0,9 [−3,8; +6,8] | +9,0 [+1,2; +16,3] | +2,2 [0,0; +5,0] |
| β = 4 | −2,4 [−5,9; +0,5] | −13,9 [−23,7; −5,6] | −3,0 [−6,1; −0,8] |
| ρ = 0,05 | +1,8 [0,0; +4,0] | +3,9 [+0,4; +7,8] | +1,6 [0,0; +5,0] |
| ρ = 0,3 | −5,9 [−13,3; −0,6] | −5,2 [−9,6; −1,3] | −1,4 [−2,9; −0,3] |
| 20 mrówek | −0,3 [−1,5; +1,0] | +1,9 [+0,3; +3,8] | +0,3 [−0,6; +1,2] |
| 40 mrówek | +0,6 [0,0; +1,5] | +4,2 [+1,4; +7,7] | +1,4 [0,0; +2,9] |

- Osłabienie wpływu feromonu (α=0,5) poprawia wyniki na wszystkich sieciach. α=2 i ρ=0,3 wszędzie je
  pogarszają.
- Czas rośnie prawie proporcjonalnie do liczby mrówek: 40 mrówek zamiast 10 to ok. 4 razy dłuższe
  obliczenia, a zysk jest niewielki.
- Zmiana jednego parametru nie wystarcza na Deltacom. Z α=0,5 `within_5` wynosi tam tylko 14,6%, choć jakaś
  trasa jest znajdowana w 94% przebiegów.

## 3. Siatka: jak parametry działają razem

Siatka obejmuje α ∈ {0,25; 0,5; 1; 2}, β ∈ {0,5; 1; 2}, ρ ∈ {0,05; 0,1; 0,3} i Q ∈ {0,01; 0,1; 1; 100}
oraz próbę bez feromonu (α=0). Liczby poniżej to średnie `within_5` z faz przed awarią i po niej (warm).
Wpływ α, β, ρ i Q uśredniono po pozostałych parametrach, bez konfiguracji z α=0.

- **α ma największy wpływ.** Zmiana z 2 na 0,25 daje 52 → 94% na Ans, 46 → 97% na Geant2010
  i 13 → 47% na Deltacom.
- **Najlepsze średnie wyniki na każdej sieci daje najniższe badane β (0,5).**
- **Wpływ Q zależy od α.** Na Geant2010 zmniejszenie Q ze 100 do 0,01 daje 53 → 78% przy α=1, ale tylko
  96 → 97% przy α=0,25. Małe Q ogranicza szkody przy dużym α. Przy zmianie jednego parametru naraz i stałym
  Q nie dało się tego wykryć.
- **ρ ma mniejszy wpływ.** Wartość 0,3 wypada średnio najgorzej na każdej sieci.
- **Dobrych ustawień jest wiele.** 10 najlepszych konfiguracji dzieli ok. 2 p.p. i wszystkie mają β=0,5
  oraz α ≤ 0,5.

**Możliwe wyjaśnienie:** w sprawdzonym przebiegu na Geant2010 przy Q=100 feromon startowy na łączu wynosił
najwyżej ok. 0,02, a po pierwszej iteracji na użytych łączach było go co najmniej ok. 7. Kolonia może więc
zbyt szybko utrwalać pierwsze znalezione trasy. Wyniki siatki do tego pasują, ale nie dowodzą takiej
przyczyny.

## 4. Walidacja na nowych parach

`within_5` **przed awarią / po awarii (warm)**:

| Konfiguracja | Ans | Geant2010 | Deltacom |
|---|---|---|---|
| bazowa | 52,0% / 30,8% | 46,0% / 41,2% | 19,3% / 6,8% |
| α=0,5, reszta bazowa | 66,0% / 54,1% | 61,0% / 66,8% | 39,3% / 30,5% |
| **nastrojone ACO** (α=0,25, β=0,5, ρ=0,05, Q=1) | **100% / 100%** | **100% / 99,2%** | **72,7% / 68,2%** |
| bez feromonu, β=1 (najlepsze α=0 z siatki) | 100% / 100% | 99,0% / 96,0% | 62,7% / 57,8% |
| bez feromonu, β=0,5 (próba dodatkowa) | 100% / 100% | 100% / 97,0% | 67,7% / 59,7% |

Przewaga nastrojonego ACO nad bazowym (w p.p.):

| Sieć | Przed awarią | Po awarii (warm) |
|---|---|---|
| Ans | +48,0 [+33,1; +63,8] | +69,2 [+56,6; +80,4] |
| Geant2010 | +54,0 [+40,0; +67,7] | +58,0 [+45,2; +70,4] |
| Deltacom | +53,3 [+40,3; +65,3] | +61,3 [+50,2; +71,7] |

### Czy feromon pomaga?

Wariant bez feromonu wybrany z siatki ma β=1, a nastrojone ACO β=0,5. Ich porównanie łączy więc wpływ
feromonu i β. Wpływ samego feromonu pokazuje próba dodatkowa z tym samym β=0,5. Tabela podaje przewagę
nastrojonego ACO nad tą próbą (w p.p.):

| Sieć | Przed awarią | Po awarii (warm) |
|---|---|---|
| Ans | 0,0 [0,0; 0,0] | 0,0 [0,0; 0,0] |
| Geant2010 | 0,0 [0,0; 0,0] | **+2,2** [+0,8; +3,8] |
| Deltacom | **+5,0** [+0,3; +10,7] | **+8,5** [+4,5; +13,0] |

Na Ans i Geant2010 wariant bez feromonu osiąga 97–100%, więc prawie nie ma tam czego poprawiać.

Przy dużym α feromon może szkodzić. W małej próbie przed awarią (20 par × 3 seedy, β=2) wyłączenie feromonu,
czyli zmiana α z 1 na 0, podniosło `within_5` z 58% do 100% na Ans, z 57% do 100% na Geant2010 i z 23%
do 42% na Deltacom.

### Ile iteracji potrzeba?

Bazowe ACO szybko przestaje się poprawiać. Nastrojone ACO na Deltacom przed awarią nadal się poprawia:
z ok. 51% w 10. iteracji do 73% w 50. Warto sprawdzić większy budżet, np. 100–200 iteracji.

## 5. Czy pomaga pamięć sprzed awarii?

**W eksperymencie z bazowymi parametrami i awarią na trasie ACO** cold częściej znajdowało trasę we
wszystkich 6 przypadkach. Przedział różnicy wyklucza 0 w trzech z nich. Różnica warm − cold
w odsetku znalezionych tras (w p.p.):

| Sieć | Awaria łącza | Awaria węzła |
|---|---|---|
| Ans | **−16,8** [−24,4; −9,0] | −6,5 [−15,2; 0,0] |
| Geant2010 | −4,5 [−15,2; +3,5] | −15,9 [−36,1; +4,5] |
| Deltacom | **−21,4** [−29,0; −12,8] | **−19,4** [−28,0; −10,6] |

Dla `within_5` przedział różnicy wyklucza 0 na niekorzyść warm na Ans (oba rodzaje awarii) i przy awarii
węzła na Geant2010. Na Deltacom oba warianty mają tylko 1–3%, więc ta miara prawie ich nie rozróżnia.

**W walidacji**, gdzie awaria dotyczy trasy Dijkstry, różnica warm − cold w `within_5` zależy od parametrów
(w p.p.):

| Konfiguracja | Ans | Geant2010 | Deltacom |
|---|---|---|---|
| bazowa | **−13,3** [−19,4; −7,6] | −5,8 [−12,6; 0,0] | −2,8 [−6,0; +0,2] |
| α=0,5, reszta bazowa | −4,1 [−9,6; +2,1] | **+7,8** [+0,8; +15,3] | **+10,2** [+5,2; +15,3] |
| nastrojone ACO | 0,0 [0,0; 0,0] | +0,8 [−0,2; +1,9] | +1,8 [−1,0; +5,2] |

Przy bazowych parametrach pamięć szkodzi na Ans, a przy α=0,5 pomaga na Geant2010 i Deltacom. Po dostrojeniu
dane nie pokazują, że pomaga. Nie jest to sprzeczne z częścią 4, bo feromon może być przydatny także wtedy,
gdy odkłada się dopiero po awarii.

## 6. Czas obliczeń

Mediana czasu wyznaczenia trasy przed awarią. Pomiar w jednym procesie: 10 par na sieć, 3 seedy dla ACO
(20 mrówek × 50 iteracji), a dla Dijkstry mediana z 5 powtórzeń na parę:

| Sieć | Dijkstra | Bazowe ACO | Nastrojone ACO | Nastrojone ACO / Dijkstra |
|---|---|---|---|---|
| Ans | 0,0046 ms | 9,3 ms | 13,0 ms | ok. 2800× |
| Geant2010 | 0,014 ms | 14,5 ms | 19,5 ms | ok. 1350× |
| Deltacom | 0,082 ms | 30,8 ms | 33,8 ms | ok. 410× |

Mniejsza krotność na Deltacom nie oznacza, że ACO opłaca się na dużych sieciach, bo nadal jest tam setki
razy wolniejsze. Czasy zależą od komputera i implementacji.

W tym zadaniu ACO nie może znaleźć trasy tańszej niż Dijkstra, bo Dijkstra wyznacza optimum. Możliwe, że ACO
lepiej sprawdziłoby się przy zmiennym obciążeniu i decyzjach podejmowanych lokalnie, ale projekt tego nie
modeluje.

## 7. Co zmienić w `etap3.pdf`

**Odtworzone wyniki.** Sprawdzone `found_rate` i mediany się zgadzają. Jedyna różnica to mediana warm dla
Geant2010: 1,20 zamiast 1,21 (przyczyny nie sprawdzono). Zgadzają się też liczby scenariuszy oraz odsetki
przebiegów poprawionych w iteracjach 11–100: 2,4%, 8,9% i 12,9%. Warto dopisać, że te odsetki dotyczą
**wszystkich 9 konfiguracji razem**. Czasy bezwzględne są inne, ale nadal rosną prawie proporcjonalnie do
liczby mrówek.

| W PDF-ie | Proponowana zmiana |
|---|---|
| Mediana `cost_ratio` i `found_rate` jako główne miary | Dodać `within_5` i przedziały z bootstrapu po parach. |
| Cold ma wyższy `found_rate` we wszystkich 6 przypadkach | Zaznaczyć, że dotyczy to bazowych parametrów, a przedział wyklucza 0 w 3 przypadkach. Dodać wyniki z walidacji. |
| α=0,5 daje najlepsze wyniki | Dodać wyniki siatki. PDF słusznie zaznaczał, że niższe α może być lepsze. |
| Q nie jest badane | Dodać zależność między Q i α. |
| Większość poprawy następuje w pierwszych 10 iteracjach | Zaznaczyć, że nie dotyczy to nastrojonego ACO, szczególnie na Deltacom. |
| Brak próby bez feromonu | Dodać wariant α=0, także z tym samym β co w nastrojonym ACO. |
| 43 testy, wykresy i wizualizacja tras do zrobienia | Zaktualizować: 68 testów, gotowe wykresy i wizualizacja w pygame. |

**Propozycja tekstu do podsumowania:**

> Słabsze wyniki ACO wynikały w dużej mierze z doboru parametrów. Po dostrojeniu na sieciach Ans i Geant2010
> prawie wszystkie trasy są najwyżej 5% droższe od optimum, a na Deltacom ok. 70%. Względem mrówek bez
> feromonu, przy tym samym β, feromon daje mierzalny zysk na Deltacom i po awarii na Geant2010. Nie wykazano
> natomiast, że po dostrojeniu pomaga pamięć sprzed awarii. Dijkstra pozostaje dokładniejsza i setki do
> tysięcy razy szybsza.

## 8. Ograniczenia

- Pary w walidacji są nowe, ale **sieci są te same**. Nie wiadomo, czy wybrane parametry sprawdzą się na
  innych topologiach.
- Najlepsze α (najniższe niezerowe) i β leżą **na skraju siatki**, więc lepsze wartości mogą być poza nią.
- Próbę bez feromonu z β=0,5 dodano **po obejrzeniu wyników walidacji**. Przedziały nie mają poprawki na
  liczbę porównań. Szczególnie ostrożnie trzeba traktować zysk z feromonu na Deltacom przed awarią, bo dolna
  granica przedziału to tylko +0,3 p.p.
- Eksperyment warm/cold obejmuje tylko 10 par na sieć, dlatego jego przedziały są szerokie.
- Przedział [100%; 100%] lub [0,0; 0,0] oznacza, że w próbie nie było zmienności między parami. Nie
  gwarantuje takiego samego wyniku na innych parach.
- Nie wykonano planowanych testów Wilcoxona i McNemara. Zależność między przebiegami tej samej pary
  uwzględnia bootstrap.
- Koszt łącza to opóźnienie oszacowane z odległości. Projekt nie modeluje ruchu ani obciążenia sieci.

## 9. Wykresy

Wykresy i pełne tabele (`raport.md`) są w `results/analysis/`. **Próby bez feromonu z β=0,5 nie ma jeszcze
w raporcie ani na wykresach.** Była to jednorazowa próba, a skryptu nie ma w repozytorium.

| Plik | Co pokazuje | Gdzie użyć |
|---|---|---|
| `06_walidacja.png` | porównanie konfiguracji na nowych parach | główny wynik |
| `07_zbieznosc.png` | jakość w kolejnych iteracjach | bazowe ACO przestaje się poprawiać, nastrojone nie |
| `05_siatka_interakcje.png` | pary parametrów: α×Q, α×β i Q×ρ | dobór parametrów |
| `08_czas.png` | czas ACO i Dijkstry (skala logarytmiczna) | koszt obliczeń |
| `03_warm_vs_cold.png` | warm i cold przy bazowych parametrach | pamięć, razem z wynikami walidacji |
| `01_odleglosc_od_optimum.png` | o ile trasy bazowego ACO są droższe od optimum | bazowe ACO |
| `02_jakosc_a_dlugosc_trasy.png` | `within_5` a liczba skoków | bazowe ACO |
| `04_parametry_pojedynczo.png` | wpływ pojedynczych parametrów | eksperyment z jednym parametrem |

Wykresy można uzupełnić zrzutami tego samego scenariusza z ustawieniami bazowymi i nastrojonymi: po
1. iteracji, tuż przed awarią i po adaptacji. Pojedynczy scenariusz to ilustracja, a nie dowód. Skala kolorów
jest osobna dla każdego przebiegu, więc między zrzutami można porównywać układ śladów, ale nie ilość feromonu.

```bash
python run_visualization.py Deltacom 0 50 --reroute-iterations 50
python run_visualization.py Deltacom 0 50 --reroute-iterations 50 --alpha 0.25 --beta 0.5 --rho 0.05 --q 1
```

## 10. Następne kroki

1. Dodać na stałe próbę bez feromonu z tym samym β, w tym do raportu i wykresów.
2. Poszerzyć siatkę o niższe wartości, np. α=0,1 oraz β=0 i 0,25.
3. Sprawdzić wybrane parametry na 2–3 nowych sieciach.
4. Sprawdzić większy budżet iteracji na Deltacom.
5. Dopiero potem zmieniać algorytm, np. sprawdzić MAX-MIN Ant System i backtracking.

## Jak odtworzyć wyniki

```bash
python run_experiments.py                  # wszystkie eksperymenty i analiza
python run_experiments.py --skip-existing  # tylko brakujące wyniki i analiza
python run_experiments.py --only analysis  # same wykresy i raport
```

Te polecenia nie odtwarzają próby bez feromonu z β=0,5 (część 4) ani małej próby z wyłączeniem feromonu przy
β=2. Obie były jednorazowe. Wyniki dla ustalonych seedów są powtarzalne, ale zmierzone czasy mogą się różnić.
