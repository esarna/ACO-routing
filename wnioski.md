# Wnioski z eksperymentów: ACO i Dijkstra

Wyniki pochodzą z pełnego przeliczenia 30.11.2026, już z nowymi regułami wyboru awarii i pomiaru czasu.

## Najważniejsze wnioski

1. **W tym zadaniu ACO nie opłaca się bardziej niż Dijkstra.** Dijkstra zawsze znajduje optimum. Trasa
   nastrojonego ACO stabilizuje się po czasie **32–104 razy dłuższym niż czas Dijkstry przed awarią
   i 14–38 razy dłuższym po niej**. Na Deltacom mimo to ok. 1/4–1/3 przebiegów nie znajduje trasy do 5% od optimum.
2. **Słabe wyniki bazowego ACO wynikają w dużej mierze z parametrów.** Strojenie zwiększa odsetek tras do 5%
   od optimum o **48–73 p.p.** Na Ans i Geant2010 wynosi on potem 99–100%, a na Deltacom 77% przed awarią
   i 68% po niej.
3. **Najlepsza konfiguracja z siatki to α=0,5, β=0,5, ρ=0,1, Q=0,01.** Druga jest gorsza tylko o 0,4 p.p.,
   więc ważniejszy jest wspólny wzór: w całej pierwszej dziesiątce β=0,5 i α ≤ 0,5.
4. **Feromon pomaga, ale większość poprawy nie wymaga jego użycia.** Przy tym samym β daje na Deltacom
   +9,3 p.p. przed awarią i +15,5 p.p. po niej, a na Geant2010 +4,4 p.p. po awarii. Na Ans nie ma różnicy,
   bo oba warianty mają 100%.
5. **Pamięć sprzed awarii pomaga po dostrojeniu, a przy bazowych parametrach może szkodzić.** Po dostrojeniu
   warm ma przewagę nad cold na Geant2010 (+4,4 p.p.) i Deltacom (+5,0 p.p.). Przy bazowych parametrach warm
   w walidacji wypada gorzej na Ans i Deltacom.
6. **Szybka stabilizacja nie oznacza dobrego wyniku.** Bazowe ACO zwykle znajduje swoją końcową trasę w 1.–2.
   iteracji, ale często jest to zła trasa. Iterację i czas trzeba podawać razem z jakością.

**Co zmieniło się względem poprzedniej wersji wniosków:**

| Temat | Poprzednio | Teraz |
|---|---|---|
| Najlepsze parametry | α=0,25, β=0,5, ρ=0,05, Q=1 | α=0,5, β=0,5, ρ=0,1, Q=0,01 (poprzednie są na 2. miejscu) |
| Pamięć po dostrojeniu | nie wykazano korzyści | pomaga na Geant2010 i Deltacom |
| Wpływ feromonu po awarii | +2,2 p.p. (Geant2010), +8,5 p.p. (Deltacom) | +4,4 p.p. i +15,5 p.p. |
| Czas ACO | cały budżet: 410–2800× czasu Dijkstry (przed awarią) | do stabilizacji trasy: 32–104× przed awarią, 14–38× po niej |

Zmieniły się jednocześnie reguły awarii i wybrana konfiguracja, więc nie da się przypisać różnic w wynikach
tylko jednej z tych zmian. Czasy mierzą co innego, więc mniejsza krotność **nie oznacza, że ACO przyspieszyło**.

## Jak czytać wyniki

- **`within_5`** to główna miara: odsetek **wszystkich** przebiegów z trasą najwyżej 5% droższą od optimum
  Dijkstry. Brak trasy liczy się jako porażka. Sama mediana `cost_ratio` może wprowadzać w błąd, bo pomija
  przebiegi bez trasy. Przykład z eksperymentu pamięci (Deltacom, awaria łącza): mediana warm (1,89) jest lepsza
  niż cold (1,98), ale warm znajduje trasę tylko w 71% przebiegów, a cold w 85%.
- **Zakresy w nawiasach kwadratowych** to 95% przedziały z bootstrapu po parach źródło–cel. Przebiegi tej
  samej pary są zależne, dlatego losowane są całe pary. Różnice podano w punktach procentowych (p.p.). Jeśli
  przedział różnicy obejmuje 0, dane nie rozstrzygają, który wariant jest lepszy. **Pogrubione** różnice
  w tabelach z przedziałami mają przedział bez 0.
- **Warm** to ACO z feromonami sprzed awarii, a **cold** to ACO uruchomione po awarii od zera.
- **Konfiguracja bazowa** to α=1, β=2, ρ=0,1, Q=100.
- **Czas i iteracja ACO** dotyczą chwili znalezienia końcowej trasy, czyli takiej, która już się potem nie
  zmieniła. Czas jest liczony do końca tej iteracji. Maksymalna liczba iteracji jest podawana osobno.
  Mediany czasu i iteracji obejmują tylko przebiegi, w których ACO znalazło trasę.

**Wybór awarii.** Psuje się element wspólny dla tras ACO i Dijkstry. Jeśli takiego nie ma, psuje się element
trasy ACO, a element trasy Dijkstry tylko wtedy, gdy na trasie ACO nie ma czego uszkodzić. Optimum liczymy
dla tej samej awarii.

| Eksperyment | Zakres (na każdą sieć) | Awaria | ACO po awarii (mrówki × iteracje) |
|---|---|---|---|
| ACO bazowe | 100 par, 10 seedów | łącze | 10 × 10 |
| Warm i cold | 10 par, 10 seedów | łącze lub węzeł | 10 × 10 |
| Jeden parametr naraz | 20 par, 10 seedów, 9 konfiguracji | łącze lub węzeł | 10 × 100, w dwóch wariantach 20 i 40 mrówek |
| Siatka | 20 par, 3 seedy, 147 konfiguracji | łącze lub węzeł | 10 × 50 |
| Walidacja | 30 nowych par, 10 seedów | łącze lub węzeł | 10 × 50 |
| Czas i opłacalność | pary z walidacji: 29, 29 i 30 (Ans, Geant2010, Deltacom), 3 seedy | łącze | 10 × 50 |

Budżet przed awarią to zawsze 20 mrówek × 50 iteracji. Wyniki po awarii z różnych eksperymentów **nie są
wprost porównywalne**, bo różnią się parami i budżetem. W częściach 1 i 5 (eksperyment pamięci) awarie, które
odcięły cel, odrzucono po ich wybraniu. Pozostałe eksperymenty od razu wybierają awarię, która nie odcina celu.

## 1. Bazowe ACO na tle Dijkstry

| Sieć | Trasa przed awarią | Optimum przed awarią | `within_5` przed awarią | Mediana kosztu / optimum przed awarią | Trasa po awarii łącza | `within_5` po awarii łącza |
|---|---|---|---|---|---|---|
| Ans | 100% | 48,8% | 56,7% | 1,016 | 80,1% | 24,8% |
| Geant2010 | 97,6% | 37,3% | 41,5% | 1,163 | 81,2% | 19,3% |
| Deltacom | 100% | 19,3% | 22,6% | 1,490 | 72,9% | 9,0% |

Wyniki po awarii obejmują przebiegi, w których ACO miało trasę przed awarią, a cel po awarii był osiągalny.
Awarie odcięły cel w 59, 104 i 140 przebiegach (Ans, Geant2010, Deltacom).

- **Przed awarią głównym problemem jest jakość tras, a po awarii także ich znalezienie.** Po awarii bazowe ACO
  nie znajduje trasy w 19–27% przebiegów, mimo że cel jest osiągalny.
- **Awaria trafia w łącze wspólne dla obu tras w 86–91% przebiegów**, a w pozostałych w łącze trasy ACO.
  Każda awaria w tym eksperymencie wymusza więc na ACO szukanie nowej trasy.
- **Bazowe ACO szybko przestaje się poprawiać.** Mediana iteracji, w której znalazło końcową trasę, to 1
  na Ans i Geant2010 oraz 2 na Deltacom (z 50). Po awarii na każdej sieci wynosi 1 (z 10).
- **Na Deltacom jakość spada wraz z długością trasy.** Mediana kosztu względem optimum przed awarią rośnie
  z 1,00 przy 1–2 skokach do 1,67 przy co najmniej 10. Na Ans i Geant2010 nie ma równomiernego wzrostu. Trzy
  sieci nie wystarczą, żeby oddzielić wpływ rozmiaru sieci od jej struktury.

## 2. Zmiana jednego parametru naraz

Zmiana `within_5` po awarii względem konfiguracji bazowej, po 100 iteracjach (w p.p.):

| Zmiana | Ans (bazowo 36,4%) | Geant2010 (bazowo 29,7%) | Deltacom (bazowo 5,2%) |
|---|---|---|---|
| α = 0,5 | **+13,1** [+5,6; +21,5] | **+25,0** [+12,9; +37,6] | **+8,2** [+1,2; +17,8] |
| α = 2 | −6,7 [−16,1; +2,1] | **−11,5** [−18,7; −3,6] | **−2,5** [−5,0; −0,8] |
| β = 1 | **+8,3** [+2,5; +15,1] | **+6,8** [+0,9; +12,6] | +2,5 [−0,5; +5,8] |
| β = 4 | −1,1 [−8,1; +7,0] | **−12,9** [−19,7; −6,2] | **−2,2** [−4,5; −0,5] |
| ρ = 0,05 | **+3,1** [+1,1; +5,5] | **+2,9** [+0,3; +5,7] | +1,2 [−1,0; +4,8] |
| ρ = 0,3 | **−5,6** [−12,3; −0,3] | **−9,4** [−16,0; −3,4] | −1,2 [−3,0; 0,0] |
| 20 mrówek po awarii | +0,6 [−0,5; +1,8] | **+3,8** [+1,7; +6,1] | +0,2 [−0,5; +1,2] |
| 40 mrówek po awarii | **+1,7** [+0,5; +3,2] | **+6,5** [+3,5; +9,7] | **+2,2** [+0,5; +4,8] |

- **α=0,5 jako jedyna z 8 zmian daje wyraźną poprawę na wszystkich sieciach** (+8 do +25 p.p.). 40 mrówek też
  pomaga wszędzie, ale słabiej (+2 do +7 p.p.).
- Wyższe α, β i ρ wypadają gorzej od bazowych na każdej sieci, ale dla każdego z nich na jednej sieci
  przedział obejmuje 0: dla α=2 i β=4 na Ans, a dla ρ=0,3 na Deltacom.
- **Więcej mrówek kosztuje dużo czasu.** Przy 40 mrówkach zamiast 10 cały budżet trwa ok. 4 razy dłużej,
  a stabilizacja ok. 3 razy dłużej (np. na Deltacom 5,5 ms zamiast 1,9 ms).
- **Na Deltacom zmiana jednego parametru nie wystarcza.** Przy α=0,5 ACO znajduje trasę w 90% przebiegów,
  ale `within_5` wynosi tylko 13,5%. Rośnie też mediana iteracji końcowej trasy: z 1 do 12 (z 100).
- Po 10. iteracji wynik poprawia się w 4,4% (Ans), 9,5% (Geant2010) i 13,9% (Deltacom) przebiegów, licząc
  wszystkie 9 konfiguracji razem. Wliczają się też przebiegi, które znalazły wtedy pierwszą trasę.

Awaria zależy od trasy ACO, więc różne konfiguracje mogły dostać różne awarie dla tej samej pary i seeda.
Porównanie dotyczy całej konfiguracji: trasy przed awarią, wynikającej z niej awarii i szukania nowej trasy.

## 3. Siatka: jak parametry działają razem

Siatka obejmuje α ∈ {0,25; 0,5; 1; 2}, β ∈ {0,5; 1; 2}, ρ ∈ {0,05; 0,1; 0,3} i Q ∈ {0,01; 0,1; 1; 100}
oraz próbę bez feromonu (α=0). Liczby poniżej to średnie `within_5` z faz przed awarią i po niej (warm).
Średnie dla wartości parametru uśredniono po pozostałych parametrach, bez konfiguracji z α=0.

| Miejsce | Konfiguracja | Średnie `within_5` z trzech sieci |
|---|---|---|
| 1 | **α=0,5, β=0,5, ρ=0,1, Q=0,01** | **87,9%** |
| 2 | α=0,25, β=0,5, ρ=0,05, Q=1 | 87,5% |
| 3 | α=0,25, β=0,5, ρ=0,3, Q=0,01 | 87,1% |
| 10 | α=0,25, β=0,5, ρ=0,3, Q=0,1 | 85,3% |

- **α ma największy wpływ.** Średni wynik przy zmianie z 2 na 0,25 rośnie: 47 → 93% na Ans, 42 → 97%
  na Geant2010 i 13 → 47% na Deltacom.
- **Najniższe badane β (0,5) daje najlepszą średnią na każdej sieci.** Przy zmianie z 2 na 0,5 wynik rośnie:
  59 → 81%, 65 → 78% i 24 → 37% (Ans, Geant2010, Deltacom).
- **Wpływ Q zależy od α.** Na Geant2010 zmniejszenie Q ze 100 do 0,01 daje 49 → 78% przy α=1 i 70 → 95%
  przy α=0,5, ale tylko 96 → 97% przy α=0,25. Na Deltacom przy α=0,5 wynik rośnie z 29 do 45%. Przy zmianie
  jednego parametru naraz i stałym Q nie dało się tego wykryć.
- **ρ ma mniejszy wpływ.** Wartość 0,3 wypada średnio najgorzej na każdej sieci, ale przy małych α i Q też
  może działać dobrze (3. miejsce w rankingu).
- **Dobrych ustawień jest wiele.** 10 najlepszych konfiguracji dzieli 2,6 p.p. i wszystkie mają β=0,5
  oraz α ≤ 0,5. Nie można uznać pierwszej za wyraźnie najlepszą.

**Możliwe wyjaśnienie:** w sprawdzonym przebiegu na Geant2010 przy Q=100 feromon startowy na łączu wynosił
najwyżej ok. 0,02, a po pierwszej iteracji na użytych łączach było go co najmniej ok. 7. Kolonia może więc
zbyt szybko utrwalać pierwsze znalezione trasy. Wyniki siatki do tego pasują, ale nie dowodzą takiej
przyczyny. Wyniki z siatki są zawyżone przez sam wybór najlepszych, dlatego ocena jest w części 4.

## 4. Walidacja na nowych parach

`within_5` **przed awarią / po awarii (warm)**:

| Konfiguracja | Ans | Geant2010 | Deltacom |
|---|---|---|---|
| bazowa | 52,0% / 26,9% | 46,0% / 37,6% | 19,3% / 5,7% |
| α=0,5, reszta bazowa | 66,0% / 45,8% | 61,0% / 59,4% | 39,3% / 22,2% |
| **nastrojone ACO** (α=0,5, β=0,5, ρ=0,1, Q=0,01) | **100% / 100%** | **100% / 98,7%** | **77,0% / 67,7%** |
| bez feromonu, β=1 (najlepsze α=0 z siatki) | 100% / 100% | 99,0% / 92,6% | 62,7% / 50,5% |
| bez feromonu, β=0,5 (to samo β co nastrojone) | 100% / 100% | 100% / 94,3% | 67,7% / 52,2% |

Przewaga nastrojonego ACO nad bazowym (w p.p.):

| Sieć | Przed awarią | Po awarii (warm) |
|---|---|---|
| Ans | **+48,0** [+33,1; +63,8] | **+73,1** [+60,8; +83,8] |
| Geant2010 | **+54,0** [+40,0; +67,7] | **+61,1** [+50,0; +72,4] |
| Deltacom | **+57,7** [+45,0; +69,3] | **+62,0** [+51,2; +72,3] |

### Czy feromon pomaga?

Najlepszy w siatce wariant bez feromonu ma β=1, a nastrojone ACO β=0,5. Ich porównanie łączy więc wpływ
feromonu i β. Wpływ samego feromonu pokazuje porównanie z wariantem bez feromonu i z **tym samym β=0,5**.
Przewaga nastrojonego ACO (w p.p.):

| Sieć | Przed awarią | Po awarii (warm) | Po awarii, tylko przebiegi z tą samą awarią |
|---|---|---|---|
| Ans | 0,0 [0,0; 0,0] | 0,0 [0,0; 0,0] | 0,0 [0,0; 0,0] (100% przebiegów) |
| Geant2010 | 0,0 [0,0; 0,0] | **+4,4** [+0,6; +10,5] | **+4,6** [+0,6; +10,8] (97% przebiegów) |
| Deltacom | **+9,3** [+3,7; +15,7] | **+15,5** [+9,0; +22,5] | **+11,7** [+6,1; +17,6] (85% przebiegów) |

- **Różnice po awarii nie wynikają tylko z tego, że konfiguracje dostały różne awarie.** Przy tej samej awarii
  przedziały na Geant2010 i Deltacom nadal nie obejmują 0. Na Deltacom część przewagi może jednak wynikać
  z różnych awarii. To sprawdzenie dodatkowe: przebiegi z tą samą awarią nie są losową próbą wszystkich.
- **Dla przewagi strojenia nad bazowym ACO wniosek jest taki sam.** Tę samą awarię miało 60–70% przebiegów.
  Przewaga po awarii wynosi w nich +69,4 p.p. [+55,7; +83,3] na Ans, +52,4 p.p. [+38,3; +66,0] na Geant2010
  i +56,6 p.p. [+43,3; +69,9] na Deltacom.
- **Większość poprawy nie wymaga feromonu.** Nawet na Deltacom, gdzie feromon pomaga najbardziej, wpływ
  samego feromonu to ok. 16% całej poprawy względem bazowego ACO przed awarią i ok. 25% po niej. Po awarii
  to przybliżenie, bo awarie mogły się różnić.
- Na Ans i Geant2010 wariant bez feromonu osiąga 94–100%, więc prawie nie ma tam czego poprawiać.

**Przy bazowym α=1 użycie feromonu szkodzi na parach z siatki.** Jego wyłączenie (zmiana α z 1 na 0, β=2)
podnosi `within_5` przed awarią z 58% do 100% na Ans, z 57% do 100% na Geant2010 i z 23% do 42% na Deltacom
(20 par × 3 seedy, bez przedziałów ufności).

### Ile iteracji potrzeba?

Mediana iteracji, w której znaleziono końcową trasę, w walidacji (**zawsze z maksymalnie 50**):

| Konfiguracja, faza | Ans | Geant2010 | Deltacom |
|---|---|---|---|
| bazowa, przed awarią | 1 | 1 | 2 |
| bazowa, po awarii (warm) | 1 | 1 | 1 |
| nastrojone ACO, przed awarią | 1 | 2 | 10 |
| nastrojone ACO, po awarii (warm) | 1 | 1 | 11 |
| nastrojone ACO, po awarii (cold) | 1 | 3 | 20 |

- **Niska iteracja nie oznacza dobrego wyniku.** Bazowe ACO na Deltacom szybko kończy poszukiwania, ale
  na słabych trasach: przed awarią `within_5` rośnie tylko z 18,7% w 10. iteracji do 19,3% w 50.
- **Nastrojone ACO na Deltacom dłużej się poprawia.** Od 10. do 50. iteracji `within_5` rośnie z 49,0%
  do 77,0% przed awarią i z 43,7% do 67,7% po niej (warm). W 50. iteracji nadal może się poprawiać, więc
  warto sprawdzić budżet 100–200 iteracji. Iteracja końcowej trasy może wtedy wzrosnąć.

## 5. Czy pomaga pamięć sprzed awarii?

**Zależy od parametrów.** W walidacji warm i cold mają w każdym przebiegu tę samą awarię, więc różnica między
nimi pokazuje wpływ pamięci. Różnica warm − cold w `within_5` (w p.p.):

| Konfiguracja | Ans | Geant2010 | Deltacom |
|---|---|---|---|
| bazowa | **−15,2** [−23,5; −7,4] | −5,0 [−12,1; +2,7] | **−3,2** [−6,0; −0,3] |
| α=0,5, reszta bazowa | **−11,3** [−18,5; −3,8] | +5,4 [−0,7; +12,0] | +3,8 [−0,5; +8,2] |
| **nastrojone ACO** | 0,0 [0,0; 0,0] | **+4,4** [+0,7; +9,8] | **+5,0** [+0,8; +9,8] |

- **Przy bazowych parametrach pamięć szkodzi na Ans i Deltacom.** Na Geant2010 wynik jest nierozstrzygnięty.
- **Samo α=0,5 nie wystarcza.** Na Ans pamięć nadal szkodzi, a na pozostałych sieciach wynik jest
  nierozstrzygnięty.
- **Po dostrojeniu pamięć pomaga na Geant2010 i Deltacom.** Na Ans oba warianty mają 100%. Osobno dla
  rodzajów awarii przedział obejmuje 0 tylko dla awarii węzła na Deltacom: +3,3 p.p. [−1,7; +9,0].
- **Pamięć po dostrojeniu daje największą przewagę na początku szukania.** Po 10 iteracjach warm i cold mają
  odpowiednio 89% i 77% na Geant2010 oraz 44% i 32% na Deltacom. Po 50 iteracjach różnica jest mniejsza:
  99% i 94% oraz 68% i 63%. Dla tych punktów pośrednich nie policzono przedziałów.
- **Na Geant2010 zysk z feromonu po awarii pochodzi prawdopodobnie głównie z pamięci.** Nastrojone cold
  i wariant bez feromonu z tym samym β mają po 94,3%, a warm 98,7%.

**Osobny eksperyment pamięci z bazowymi parametrami** (tylko 10 par na sieć, 10 iteracji po awarii) daje
podobny obraz. Różnica warm − cold w odsetku znalezionych tras (w p.p.):

| Sieć | Awaria łącza | Awaria węzła |
|---|---|---|
| Ans | **−13,7** [−20,9; −8,0] | **−19,5** [−34,3; −7,4] |
| Geant2010 | 0,0 [−4,5; +3,9] | −6,0 [−20,0; +4,0] |
| Deltacom | **−14,0** [−22,1; −5,0] | **−15,8** [−24,4; −7,1] |

Cold częściej znajduje trasę w 5 z 6 przypadków, a przy awarii łącza na Geant2010 jest remis. Przedział nie
obejmuje 0 w czterech przypadkach. Dla `within_5` żadna z sześciu różnic nie jest rozstrzygnięta.

## 6. Czas i opłacalność względem Dijkstry

Pomiar w jednym procesie, awaria łącza, po awarii wariant warm. Wszystkie wartości czasu to mediany. Dla
Dijkstry najpierw liczona jest mediana z 5 powtórzeń w każdym przebiegu. Na Ans i Geant2010 jest po
87 przebiegów na konfigurację i fazę, a na Deltacom 90.

### Czas

| Sieć, faza | Dijkstra | Nastrojone ACO: stabilizacja | Stabilizacja / Dijkstra | Nastrojone ACO: cały budżet |
|---|---|---|---|---|
| Ans, przed awarią | 0,0077 ms | 0,35 ms | 45× | 14,8 ms |
| Geant2010, przed awarią | 0,0193 ms | 0,62 ms | 32× | 17,8 ms |
| Deltacom, przed awarią | 0,0699 ms | 7,26 ms | 104× | 32,9 ms |
| Ans, po awarii | 0,0347 ms | 0,55 ms | 16× | 18,4 ms |
| Geant2010, po awarii | 0,0699 ms | 0,97 ms | 14× | 27,2 ms |
| Deltacom, po awarii | 0,221 ms | 8,50 ms | 38× | 44,6 ms |

Stabilizację można rozpoznać dopiero po wykonaniu wszystkich iteracji. **Bez reguły stopu ACO potrzebuje
w praktyce całego budżetu**, a czas stabilizacji to ocena po fakcie, korzystna dla ACO.

Po awarii nastrojone ACO znajduje jakąkolwiek działającą trasę po 0,46 ms, 0,73 ms i 1,39 ms (Ans, Geant2010,
Deltacom), czyli po 13, 10 i 6 razy dłuższym czasie, niż potrzebuje Dijkstra. Trasę do 5% od optimum znajduje
po 0,51 ms, 0,82 ms i 5,27 ms, ale na Deltacom udaje się to tylko w 73% przebiegów. Czas trasy do 5%
od optimum obejmuje tylko udane przebiegi.

**Mniejsza krotność po awarii nie znaczy, że ACO staje się wtedy bardziej opłacalne.** Po awarii obniża ją
m.in. wolniejsza Dijkstra. W dodatkowym pomiarze na grafie po awarii z ukrytymi elementami (`restricted_view`)
Dijkstra liczyła **ok. 2,6–2,7 razy dłużej** niż na jego zwykłej kopii. ACO używa tego samego widoku, ale
nie sprawdzano, o ile go to spowalnia. Poza tym po awarii ACO ma 10 mrówek na iterację zamiast 20, a trasy są inne.

### Opłacalność

Dijkstra zawsze znajduje optimum, więc ACO nie może wygrać kosztem trasy. Mogłoby się opłacać tylko wtedy,
gdyby **dobrą trasę znajdowało szybciej**.

**Koszt jednej dobrej trasy** to łączny czas wszystkich przebiegów na jeden przebieg z trasą do 5% od optimum,
podzielony przez średni czas Dijkstry. Udany przebieg liczy się do znalezienia takiej trasy, a nieudany jako
cały budżet. Ta miara też jest korzystna dla ACO, bo bez znajomości optimum nie wiadomo, kiedy można przerwać.
Wyniki **po awarii**:

| Konfiguracja | Ans: do 5% / koszt | Geant2010: do 5% / koszt | Deltacom: do 5% / koszt |
|---|---|---|---|
| bazowa | 25% / 2184× | 37% / 922× | 7% / 3904× |
| α=0,5, reszta bazowa | 44% / 1046× | 51% / 540× | 27% / 810× |
| **nastrojone ACO** | 100% / 26× | 98% / 37× | 73% / 152× |
| bez feromonu, β=1 | 100% / 29× | 92% / 72× | 48% / 267× |
| bez feromonu, β=0,5 | 100% / 25× | 97% / 68× | 52% / 250× |

- **Strojenie bardzo obniża koszt, ale Dijkstra nadal jest dużo tańsza.** Jedna dobra trasa z nastrojonego ACO
  kosztuje **26–152 razy więcej czasu** po awarii, a przed awarią 48, 79 i 312 razy więcej (Ans, Geant2010,
  Deltacom). Przed awarią dla bazowego ACO jest to 1782, 1308 i 3177 razy więcej.
- **Sam czas stabilizacji dałby zły wniosek.** Po awarii na Deltacom bazowe ACO stabilizuje się szybciej niż
  nastrojone (9× zamiast 38× czasu Dijkstry), ale dobrą trasę znajduje w 7% zamiast 73% przebiegów. Koszt jednej
  dobrej trasy jest więc dla bazowego ACO ok. 26 razy większy.
- **Na Geant2010 i Deltacom po awarii koszt nastrojonego ACO jest niższy niż bez feromonu przy tym samym β**
  (37× zamiast 68× i 152× zamiast 250×). Na Ans jest prawie taki sam (26× i 25×). Dla kosztów nie policzono
  przedziałów ufności.
- **W zapisanych czasach ACO nigdy nie znalazło dobrej trasy szybciej, niż Dijkstra kończyła liczyć (0%), ale
  czas ACO zapisuje się dopiero po całej iteracji.** Dlatego zmierzono też osobno czas po każdej mrówce
  w 1. iteracji po awarii, bez czasu przygotowania feromonów (nastrojone ACO, te same pary i seedy). Mrówka
  znalazła trasę do 5% od optimum, zanim Dijkstra skończyłaby liczyć, w 4 z 87 przebiegów na Ans (4,6%), 9 z 87
  na Geant2010 (10,3%) i 6 z 90 na Deltacom (6,7%). Czas Dijkstry mierzono na widoku grafu, który ją spowalnia.
  Takie przypadki się więc zdarzają, ale ACO nie wie wtedy, że trasa jest dobra, i nie może przerwać.

**Wniosek:** przy jednej parze, stałych wagach i pełnej wiedzy o sieci lepiej wybrać Dijkstrę. Możliwe, że
ACO lepiej sprawdziłoby się przy zmiennym obciążeniu i decyzjach podejmowanych lokalnie, ale projekt tego nie
modeluje. Czasy zależą od komputera i implementacji.

## 7. Co zmienić w `etap3.pdf`

**PDF opisuje stare reguły awarii, więc wszystkie wyniki po awarii trzeba wymienić na nowe.** Bez tego metoda
i liczby nie będą do siebie pasować. Na danych z `results_stare/` udało się odtworzyć sprawdzone liczby z PDF-a.
Wyjątkiem są dwie mediany warm dla Geant2010 (1,20 zamiast 1,21), a czasów nie sprawdzano. Różnice wobec nowych
wyników nie oznaczają więc, że w PDF-ie był błąd.

### Opis metody

| Miejsce w PDF-ie | Zmiana |
|---|---|
| 10.2 i opis scenariuszy przed częścią 14 | Awaria trafia w element wspólny, potem w element trasy ACO, a w element trasy Dijkstry tylko w ostateczności. **Usunąć stwierdzenie, że wszystkie konfiguracje rozwiązują dokładnie ten sam problem.** Porównujemy te same pary, seedy i rodzaje awarii, ale sama awaria może być inna. To samo poprawić na początku części 19. |
| 10.3 | `route_survived` jest możliwe tylko wtedy, gdy awaria nie trafia w trasę ACO. |
| 14.7 | `time_ms` to czas do stabilizacji. Dodać `stable_iteration`, `max_iterations`, czas pierwszej trasy, czas trasy do 5% od optimum i cały budżet. |
| Część 14 | Dodać `within_5`, przedziały z bootstrapu po parach i koszt jednej dobrej trasy. |
| Część 15, 17 i tabela stanu prac | Zamiast 43 testów wpisać 88. Wykresy i wizualizacja w pygame są gotowe. |

### Tabela 4: warm i cold

| Sieć | Awaria | found warm | found cold | mediana warm | mediana cold |
|---|---|---|---|---|---|
| Ans | krawędź | 0,80 | 0,94 | 1,37 | 1,37 |
| Ans | węzeł | 0,69 | 0,88 | 1,27 | 1,27 |
| Geant2010 | krawędź | 0,85 | 0,85 | 1,12 | 1,07 |
| Geant2010 | węzeł | 0,76 | 0,82 | 1,15 | 1,12 |
| Deltacom | krawędź | 0,71 | 0,85 | 1,89 | 1,98 |
| Deltacom | węzeł | 0,68 | 0,84 | 1,75 | 1,77 |

Zdanie „cold ma wyższy `found_rate` we wszystkich sześciu kombinacjach” zmienić na: **w pięciu z sześciu,
a w jednej jest remis**. Dodać, że dotyczy to bazowych parametrów, a po dostrojeniu pamięć pomaga na dwóch sieciach.

### Tabela 5 i część 19: parametry

Nowe rozmiary w tabeli 5 (scenariusze / wiersze surowe): Ans 36 / 3240, Geant2010 34 / 3060 i Deltacom
40 / 3600. Nadal jest 9 konfiguracji. Scenariusz oznacza teraz parę i rodzaj awarii, a nie konkretny
uszkodzony element.

| Wynik w PDF-ie | Stara wartość | Nowa wartość |
|---|---|---|
| Geant2010, α 1 → 0,5: `found_rate` | 0,939 → 0,997 | 0,832 → 0,962 |
| Geant2010, α 1 → 0,5: mediana `cost_ratio` | 1,288 → 1,000 | 1,290 → 1,022 |
| Deltacom, α 1 → 0,5: `found_rate` | 0,851 → 0,943 | 0,770 → 0,900 |
| Deltacom, α 1 → 0,5: mediana `cost_ratio` | 1,641 → 1,259 | 1,681 → 1,299 |
| Deltacom przed awarią, α 1 → 0,5: mediana | 1,584 → 1,244 | 1,584 → 1,281 |
| Deltacom, α=2: `found_rate` / mediana | 0,770 / 1,886 | 0,642 / 1,788 |
| Geant2010, β=1: `found_rate` / mediana | 0,987 / 1,116 | 0,912 / 1,183 |
| Geant2010, β=4: `found_rate` / mediana | 0,835 / 1,465 | 0,732 / 1,597 |
| ρ=0,05 lepsze od bazowego (Ans / Geant2010 / Deltacom) | 8 / 37 / 57 | 19 / 37 / 60 |
| ρ=0,05 gorsze od bazowego | 0 / 3 / 9 | 0 / 4 / 17 |
| ρ=0,3: `found_rate` (w nawiasie bazowe), Ans | 0,838 (0,876) | 0,778 (0,836) |
| ρ=0,3: `found_rate`, Geant2010 | 0,877 (0,939) | 0,794 (0,832) |
| ρ=0,3: `found_rate`, Deltacom | 0,770 (0,851) | 0,695 (0,770) |
| Ans, 10 / 20 / 40 mrówek: `found_rate` | 0,876 / 0,882 / 0,882 | 0,836 / 0,844 / 0,850 |
| Ans, 10 / 20 / 40 mrówek: czas **całego budżetu** | 83 / 157 / 310 ms | 34 / 71 / 139 ms |
| Ans, 10 / 20 / 40 mrówek: czas **stabilizacji** | nie było | 0,49 / 0,89 / 1,60 ms |
| Poprawa w iteracjach 11–100 (wszystkie 9 konfiguracji) | 2,4 / 8,9 / 12,9% | 4,4 / 9,5 / 13,9% |
| Bazowe `found_rate`, iteracja 10 → 100, Ans | 0,868 → 0,876 | 0,803 → 0,836 |
| Bazowe `found_rate`, iteracja 10 → 100, Geant2010 | 0,903 → 0,939 | 0,797 → 0,832 |
| Bazowe `found_rate`, iteracja 10 → 100, Deltacom | 0,819 → 0,851 | 0,720 → 0,770 |
| α=0,5, mediana w iteracji 10 → 100, Geant2010 | 1,044 → 1,000 | 1,044 → 1,022 |
| α=0,5, mediana w iteracji 10 → 100, Deltacom | 1,345 → 1,259 | 1,464 → 1,299 |
| Deltacom bazowo: mediana / trasa optymalna | 1,641 / 4,6% | 1,681 / 4,5% |

W porównaniu ρ=0,05 uwzględniono tylko przebiegi, w których obie konfiguracje znalazły trasę.

**Zdania do zmiany:**
- **19.6:** usunąć „dla większości konfiguracji mediana na Ans wynosiła 1,000”. Teraz nie wynosi tyle
  w żadnej z 9 konfiguracji, a bazowo jest to 1,194.
- **19.2:** na Ans β=1 ma teraz `within_5` o 8,3 p.p. wyższe niż bazowe, a przedział nie obejmuje 0.
- **19.3:** ρ=0,05 pomaga na Ans i Geant2010, a ρ=0,3 tam szkodzi (`within_5`). Na Deltacom oba
  wyniki są nierozstrzygnięte.
- **19.4:** 40 mrówek pomaga na wszystkich sieciach (+1,7 do +6,5 p.p. `within_5`), ale cały budżet trwa
  wtedy ok. 4 razy dłużej.
- **19.5:** dodać, że w walidacji nastrojone ACO na Deltacom wyraźnie poprawia się także po 10. iteracji.
- **19.7:** przy opisie zmian pojedynczych parametrów odesłać do nowej siatki, która obejmuje interakcje,
  niższe α i różne Q.

**Dodać nowe części:** siatkę, walidację z próbą bez feromonu i tym samym β, pamięć po dostrojeniu oraz
opłacalność.

**Propozycja tekstu do podsumowania:**

> Słabe wyniki bazowego ACO wynikały w dużej mierze z doboru parametrów. Po dostrojeniu (α=0,5, β=0,5, ρ=0,1,
> Q=0,01) na nowych parach na sieciach Ans i Geant2010 co najmniej 98,7% tras było najwyżej o 5% droższych od
> optimum. Na Deltacom było to 77,0% przed awarią i 67,7% po niej. Większość poprawy nie wymagała feromonu, ale
> przy tym samym β feromon poprawiał wyniki na Deltacom oraz po awarii na Geant2010. Wpływ pamięci sprzed awarii
> zależał od parametrów: przy bazowych pogarszała wyniki na Ans i Deltacom, a po dostrojeniu poprawiała je na
> Geant2010 i Deltacom. W badanym zadaniu Dijkstra pozostaje bardziej opłacalna, bo zawsze znajduje optimum.
> Nastrojone ACO potrzebowało do ustabilizowania trasy 32–104 razy więcej czasu niż Dijkstra przed awarią
> i 14–38 razy więcej po niej, a stabilizację można rozpoznać dopiero po wykonaniu wszystkich iteracji.

## 8. Ograniczenia

- **Te same sieci.** Pary w walidacji są nowe, ale sieci są te same. Nie wiadomo, czy wybrane parametry
  sprawdzą się na innych topologiach.
- **Skraj siatki.** Najlepsze β=0,5 i Q=0,01 to najniższe badane wartości, więc lepsze mogą być poza siatką.
- **Ponownie użyte pary walidacyjne.** Konfigurację automatycznie wybrano na parach strojących. Porównanie
  bez feromonu z tym samym β dodano jednak po obejrzeniu wcześniejszych wyników na tych samych parach
  walidacyjnych. Przedziały nie mają poprawki na liczbę porównań. Szczególnie ostrożnie trzeba traktować te
  blisko 0, np. wpływ feromonu na Geant2010 (od +0,6 p.p.) i pamięci po dostrojeniu (od +0,7 i +0,8 p.p.).
- **Różne awarie.** Awaria zależy od trasy ACO, więc porównania konfiguracji po awarii obejmują też różnice
  w awariach. W walidacji sprawdzono przebiegi z tą samą awarią dla wpływu feromonu i strojenia (część 4).
  Dla pojedynczych parametrów i siatki tego nie zrobiono. Porównanie warm i cold nie ma tego problemu.
- **Ostatnia reguła awarii.** Awarię na trasie Dijkstry, gdy na trasie ACO nie było czego uszkodzić,
  zastosowano rzadko. W walidacji dotyczy to tylko Geant2010: 3,0% przebiegów bazowych i 1,9% z α=0,5.
- **Czas.** Zapisuje się go po całej iteracji, stabilizację widać dopiero po całym budżecie, a Dijkstrę
  po awarii spowalnia widok grafu. Dłuższy budżet może przesunąć stabilizację. Czasy pochodzą z jednego
  komputera.
- **Mała próba pamięci.** Osobny eksperyment warm/cold obejmuje tylko 10 par na sieć.
- **Przedział [100%; 100%] lub [0,0; 0,0]** oznacza, że w próbie nie było zmienności między parami. Nie
  gwarantuje takiego samego wyniku na innych parach.
- **Testy statystyczne.** Nie wykonano planowanych testów Wilcoxona i McNemara. Zależność między
  przebiegami tej samej pary uwzględnia bootstrap.
- **Uproszczony model.** Koszt łącza to opóźnienie oszacowane z odległości. Projekt nie modeluje ruchu
  ani obciążenia sieci.

## 9. Wykresy

Wykresy i pełne tabele (`raport.md`) są w `results/analysis/`.

| Plik | Co pokazuje | Gdzie użyć |
|---|---|---|
| `06_walidacja.png` | porównanie konfiguracji na nowych parach | główny wynik: strojenie, feromon i pamięć |
| `09_oplacalnosc.png` | odsetek dobrych tras i czas stabilizacji względem Dijkstry | główny wynik: opłacalność |
| `07_zbieznosc.png` | jakość w kolejnych iteracjach (po awarii tylko warm) | bazowe ACO szybko przestaje się poprawiać, nastrojone na Deltacom nie |
| `05_siatka_interakcje.png` | pary parametrów: α×Q, α×β i Q×ρ | dobór parametrów |
| `08_czas.png` | czas do pierwszej i ustabilizowanej trasy ACO oraz czas Dijkstry | szczegóły czasu, razem z jakością |
| `03_warm_vs_cold.png` | warm i cold przy bazowych parametrach | pamięć, razem z walidacją, bo sam nie pokazuje nastrojonego ACO |
| `04_parametry_pojedynczo.png` | wpływ pojedynczych parametrów | eksperyment z jednym parametrem |
| `01_odleglosc_od_optimum.png` | o ile trasy bazowego ACO są droższe od optimum | bazowe ACO |
| `02_jakosc_a_dlugosc_trasy.png` | `within_5` a liczba skoków | bazowe ACO |

Na wykresie 09 czas stabilizacji bazowego ACO może wyglądać korzystnie, dlatego trzeba czytać go razem z osią
jakości. Koszt jednej dobrej trasy jest tylko w tabelach (część 6 i `raport.md`).

Wykresy można uzupełnić zrzutami ze scenariuszy z części 10: po 1. iteracji, tuż przed awarią i na końcu.
Pojedynczy scenariusz to ilustracja, a nie dowód.

## 10. Porównania parametrów w wizualizacji

Każde porównanie zmienia **jeden parametr** względem punktu odniesienia: **α=0,5, β=0,5, ρ=0,1, Q=0,01**.
To najlepsza konfiguracja z siatki (część 3). Punktem wyjścia nie są ustawienia
bazowe, bo przy α=1 i Q=100 mrówki szybko trzymają się jednej trasy. Zmiana ρ zwykle prawie nic wtedy nie
daje, a wpływ Q jest ograniczony.

**Jak oglądać:** uruchom polecenie odniesienia i jeden wariant w dwóch terminalach. `F` przenosi do awarii,
`End` na koniec. Porównaj trasę ACO, wykres kosztu i kolumnę „vs optimum”. Przy domyślnym seedzie 0
w każdym porównaniu psuje się to samo łącze, wspólne dla obu tras. Tabela pokazuje też iterację, w której ACO znalazło końcową
trasę („kroki / it.”), a osobno maksymalną liczbę iteracji („maks. it.”).

Kolor łącza pokazuje feromon zostawiony przez mrówki, bez wartości startowej. Słabe ślady widać także przy
małym Q. **Skala kolorów jest osobna dla każdego okna**, więc można porównywać, po których łączach chodzą
mrówki i gdzie ślad jest w danym oknie najsilniejszy, ale nie ilość feromonu. Szare łącze nie ma śladu albo
ślad prawie wyparował.

### Co robi każdy parametr

Odsetek przebiegów z trasą do 5% od optimum, **przed awarią / po awarii łącza**. 25 par × 10 seedów na sieć,
`StableAntColony`, budżet 20×50 przed awarią i 10×50 po niej. Pominięto przebiegi, w których awaria odcięła cel:

| Konfiguracja | Ans | Geant2010 | Deltacom | Na co patrzeć i prawdopodobna przyczyna |
|---|---|---|---|---|
| odniesienie | 100 / 100% | 100 / 99% | 67 / 53% | ACO sprawdza różne trasy i po awarii zwykle znajduje dobrą |
| α = 2 | 75 / 32% | 89 / 36% | 37 / 8% | Feromon ma dużą wagę: mrówki szybko trzymają się jednej trasy i trudno im znaleźć objazd |
| β = 4 | 67 / 42% | 78 / 42% | 39 / 14% | Mrówki wybierają najkrótsze najbliższe łącza, nawet gdy cała trasa wychodzi dłuższa |
| ρ = 0,5 | 100 / 86% | 100 / 79% | 60 / 29% | Ślady szybko znikają i przewagę mają ostatnio używane trasy; szkodzi głównie po awarii |
| Q = 100 | 96 / 86% | 90 / 73% | 48 / 27% | Pierwsze trasy dostają bardzo silny ślad, który trudno później przebić |
| ustawienia bazowe | 60 / 28% | 64 / 20% | 28 / 8% | Wysokie α, β i Q jednocześnie |

W tej próbie każda z czterech zmian pogarsza wyniki po awarii na wszystkich sieciach. Nie policzono dla niej
przedziałów ufności. Przyczyny w ostatniej kolumnie wynikają z zasady działania ACO i obserwacji przebiegów,
nie z osobnego testu.

### Wybrane scenariusze

Pary wybrano z 25 dlatego, że **wyraźnie widać na nich efekt**. Są ilustracją, a ocenę opieraj na tabeli wyżej
i przedziałach z eksperymentów. Wyniki po awarii w tabelach niżej (`+n%` to różnica względem optimum) dotyczą
seeda 0. Ostatnia kolumna pokazuje, jak często efekt powtarza się na innych seedach. W pozostałych
seedach awaria może trafić w inne łącze.

#### Ans: 3 porównania (4 → 17)

Przed awarią ACO w każdym wariancie znajduje optimum. Różnice widać dopiero po awarii.

| Zmiana | Po awarii: odniesienie | Po awarii: po zmianie | Trasa do 5% po awarii (10 seedów): odniesienie → po zmianie |
|---|---|---|---|
| α: 0,5 → 2 | optimum | brak trasy | 10/10 → 0/10 |
| β: 0,5 → 4 | optimum | +51,8% | 10/10 → 0/10 |
| ρ: 0,1 → 0,5 | optimum | +51,8% | 10/10 → 2/10 |

```bash
# punkt odniesienia
python run_visualization.py Ans 4 17 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 0.01
# α: 0,5 → 2
python run_visualization.py Ans 4 17 --reroute-iterations 50 --alpha 2 --beta 0.5 --rho 0.1 --q 0.01
# β: 0,5 → 4
python run_visualization.py Ans 4 17 --reroute-iterations 50 --alpha 0.5 --beta 4 --rho 0.1 --q 0.01
# ρ: 0,1 → 0,5
python run_visualization.py Ans 4 17 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.5 --q 0.01
```

#### Geant2010: 4 porównania (8 → 36, a dla ρ 0 → 4)

Na parze 8 → 36 różnice widać też przed awarią: ACO jest o 8,0% (α=2), 8,0% (β=4) i 33,9% (Q=100) od
optimum, a odniesienie je znajduje. Dla ρ jest inna para, bo na 8 → 36 przy seedzie 0 nie widać różnicy w koszcie.

| Zmiana | Po awarii: odniesienie | Po awarii: po zmianie | Trasa do 5% po awarii (10 seedów): odniesienie → po zmianie |
|---|---|---|---|
| α: 0,5 → 2 | optimum | brak trasy | 10/10 → 2/10 |
| β: 0,5 → 4 | optimum | +44,1% | 10/10 → 1/10 |
| Q: 0,01 → 100 | optimum | +44,1% | 10/10 → 5/10 |
| ρ: 0,1 → 0,5 (0 → 4) | optimum | +16,7% | 10/10 → 5/10 |

```bash
# punkt odniesienia
python run_visualization.py Geant2010 8 36 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 0.01
# α: 0,5 → 2
python run_visualization.py Geant2010 8 36 --reroute-iterations 50 --alpha 2 --beta 0.5 --rho 0.1 --q 0.01
# β: 0,5 → 4
python run_visualization.py Geant2010 8 36 --reroute-iterations 50 --alpha 0.5 --beta 4 --rho 0.1 --q 0.01
# Q: 0,01 → 100
python run_visualization.py Geant2010 8 36 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 100
```

```bash
# punkt odniesienia
python run_visualization.py Geant2010 0 4 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 0.01
# ρ: 0,1 → 0,5
python run_visualization.py Geant2010 0 4 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.5 --q 0.01
```

#### Deltacom: 4 porównania (69 → 9, a dla Q 60 → 52)

Przed awarią ACO w każdym z tych wariantów znajduje optimum. Dla Q jest inna para, bo na 69 → 9 przy seedzie 0
nie widać różnicy w koszcie. Na 60 → 52 przewaga odniesienia na 10 seedach jest mniejsza (9 z 10 i 6 z 10).

| Zmiana | Po awarii: odniesienie | Po awarii: po zmianie | Trasa do 5% po awarii (10 seedów): odniesienie → po zmianie |
|---|---|---|---|
| α: 0,5 → 2 | optimum | brak trasy | 10/10 → 0/10 |
| β: 0,5 → 4 | optimum | +44,9% | 10/10 → 1/10 |
| ρ: 0,1 → 0,5 | optimum | +10,5% | 10/10 → 6/10 |
| Q: 0,01 → 100 (60 → 52) | optimum | brak trasy | 9/10 → 6/10 |

```bash
# punkt odniesienia
python run_visualization.py Deltacom 69 9 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 0.01
# α: 0,5 → 2
python run_visualization.py Deltacom 69 9 --reroute-iterations 50 --alpha 2 --beta 0.5 --rho 0.1 --q 0.01
# β: 0,5 → 4
python run_visualization.py Deltacom 69 9 --reroute-iterations 50 --alpha 0.5 --beta 4 --rho 0.1 --q 0.01
# ρ: 0,1 → 0,5
python run_visualization.py Deltacom 69 9 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.5 --q 0.01
```

```bash
# punkt odniesienia
python run_visualization.py Deltacom 60 52 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 0.01
# Q: 0,01 → 100
python run_visualization.py Deltacom 60 52 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 100
```

#### Dodatkowo: ustawienia bazowe i odniesienie

Tu zmieniają się α, β i Q jednocześnie (ρ w obu wynosi 0,1), więc widać łączny efekt strojenia, a nie
wpływ jednego parametru. Na tej parze ustawienia bazowe dają +35,2% przed awarią i brak trasy po niej,
a odniesienie w obu fazach znajduje optimum:

```bash
python run_visualization.py Geant2010 8 36 --reroute-iterations 50 --alpha 1 --beta 2 --rho 0.1 --q 100
python run_visualization.py Geant2010 8 36 --reroute-iterations 50 --alpha 0.5 --beta 0.5 --rho 0.1 --q 0.01
```

## 11. Następne kroki

1. Zaktualizować `etap3.pdf` według części 7.
2. Sprawdzić wybrane parametry na 2–3 nowych sieciach i nowych parach walidacyjnych.
3. Poszerzyć siatkę o niższe wartości, np. β=0 i 0,25 oraz Q=0,001.
4. Sprawdzić większy budżet iteracji na Deltacom (100–200).
5. Dodać do ACO regułę stopu, np. koniec po określonej liczbie iteracji bez poprawy, i zmierzyć jej
   rzeczywisty czas oraz jakość tras.
6. Zmierzyć Dijkstrę i ACO na zwykłej kopii grafu po awarii zamiast na widoku.
7. Dopiero potem zmieniać algorytm, np. sprawdzić MAX-MIN Ant System i backtracking.

## Jak odtworzyć wyniki

```bash
python run_experiments.py                         # wszystkie eksperymenty i analiza, ok. 30 min
python run_experiments.py --only tuning analysis  # strojenie, czas i opłacalność, ok. 10 min
python run_experiments.py --only analysis         # same wykresy i raport z gotowych CSV
```

Po zmianie kodu nie używaj `--skip-existing`, bo zostawi stare wyniki. Wyniki tras dla ustalonych seedów są
powtarzalne, ale zmierzone czasy mogą się różnić. Najlepiej nie obciążać wtedy komputera. Te polecenia tworzą pliki CSV,
`raport.md` i wykresy. Część podsumowań (m.in. porównania z tą samą awarią, mediany iteracji w walidacji,
pamięć według rodzaju awarii i liczby do PDF-a) policzono dodatkowo z tych CSV. Osobno, jednorazowo wykonano
tabele z części 10, obserwację ilości feromonu z części 3 oraz dwa pomiary z części 6: czas po każdej mrówce
i Dijkstrę na kopii grafu. Skryptów do tych dodatkowych obliczeń nie ma w repozytorium. Pojedyncze scenariusze
z części 10 odtwarzają podane tam polecenia, a inne seedy można sprawdzić przez `--seed 0` do `--seed 9`.
