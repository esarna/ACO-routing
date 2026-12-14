# ACO-routing

Porównanie algorytmu mrówkowego (ACO) z algorytmem Dijkstry w routingu w sieciach
komputerowych, na prawdziwych topologiach z [Internet Topology Zoo](https://topology-zoo.org/).
Sprawdzamy koszt znalezionych tras, czas obliczeń i reakcję na awarię łącza lub węzła.

Projekt ma dwie części. Część I to klasyczny problem pojedynczej trasy i jej odbudowy po awarii.
Część II to routing wielu przepływów: łącza mają przepustowość 100 Mb/s, a ACO wybiera trasy wszystkich
przepływów wspólnie, żeby ograniczyć przeciążenia (MLU). Porównujemy to z niezależnym routingiem
najkrótszymi trasami (Dijkstra), przed awarią i po niej.

## Stan prac

| Część | Stan |
|---|---|
| Dane i model sieci (graf ważony) | `src/structures_and_data/topology.py` |
| Dijkstra + ponowne wyznaczanie trasy po awarii | `src/algorithms/dijkstra/dijkstra.py` |
| Eksperymenty bazowe dla Dijkstry | `src/experiments/dijkstra_baseline.py` |
| Eksperymenty bazowe dla ACO (ten sam format co Dijkstra) | `src/experiments/aco_baseline.py` |
| Algorytm ACO | `src/algorithms/aco/aco.py` |
| Eksperyment ACO po awarii: z feromonami vs od zera (warm vs cold) | `src/experiments/aco_memory.py` |
| Eksperymenty parametrów ACO (jeden parametr naraz) | `src/experiments/aco_parameters.py` |
| Strojenie ACO: siatka parametrów i walidacja na nowych parach | `src/experiments/aco_tuning.py` |
| Trzy kolejne awarie łączy (nastrojone ACO, warm i cold) | `src/experiments/aco_multi_failure.py` |
| Liczebność kolonii i podział budżetu po awarii | `src/experiments/aco_colony.py` |
| Skalowalność na większych sieciach (Cogentco, Kdl) | `src/experiments/aco_scaling.py` |
| Część II: wiele przepływów, ACO dla wspólnego przydziału tras | `src/multiflow/`, `src/experiments/multiflow.py` |
| Część II: wykresy i raport | `src/experiments/multiflow_analysis.py`, `analysis/przeplywy/` |
| Dokumentacja końcowa | `doc.tex`, `doc.pdf` |
| Uruchamianie eksperymentów, wykresy i raport | `run_experiments.py`, `src/experiments/analysis.py` |
| Symulator awarii łącza lub węzła (Dijkstra i ACO przed i po awarii) | `src/simulation.py`, `run_simulation.py` |
| Wizualizacja przebiegu ACO z awariami (pygame) | `src/visualization/`, `run_visualization.py` |

## Uruchomienie

Wymagany Python 3.12+ (testowane na 3.14).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt   # opcjonalnie: do tego Ruff (lint), dla osób rozwijających kod
```

Wszystkie polecenia uruchamiamy z katalogu głównego repo (inaczej nie zadziała import `src`).

### Pojedyncze algorytmy

Jedna trasa na wybranej topologii (`źródło` i `cel` to id węzłów; bez nich para jest losowana
z `--seed`):

```bash
python run_dijkstra.py Geant2010 0 20
python run_aco.py Geant2010 0 20
python run_aco.py Geant2010 0 20 --ants 30 --iterations 100 --alpha 1 --beta 2 --rho 0.1 --seed 1
python run_aco.py --help
```

`run_dijkstra.py` i `run_aco.py` tylko wywołują `main()` z `src/algorithms/<algorytm>/__main__.py`,
więc to samo daje `python -m src.algorithms.dijkstra ...` i `python -m src.algorithms.aco ...`.

ACO wypisuje dodatkowo koszt optymalny z Dijkstry i stosunek ACO / optimum. Ten sam `--seed`
daje zawsze tę samą trasę (ACO ma własny generator `random.Random(seed)`).

### Symulacja awarii

Symulator wyznacza trasę Dijkstrą i ACO, uszkadza łącze lub węzeł i wyznacza trasy ponownie
na tym samym grafie po awarii. Jak wybierana jest awaria, opisuje sekcja [Wybór awarii](#wybór-awarii).

```bash
python run_simulation.py Geant2010 0 20 --failure edge    # awaria łącza
python run_simulation.py Geant2010 16 25 --failure node   # awaria węzła
```

| Parametr | Przykład | Znaczenie |
|---|---|---|
| `topology` | `Geant2010` | nazwa topologii z `data/raw/` |
| `source` | `0` | id węzła źródłowego |
| `target` | `20` | id węzła docelowego |
| `--failure edge` | | awaria łącza (domyślnie) |
| `--failure node` | | awaria węzła |
| `--seed` | `1` | ziarno losowania pary, uszkodzonego elementu i mrówek; domyślnie 0 |

Jeśli `source` i `target` nie zostaną podane, para węzłów jest losowana z `--seed`.

Program wypisuje trasę, koszt, czas i stosunek do optimum dla obu algorytmów przed i po awarii.
ACO po awarii korzysta z feromonów zebranych przed nią. Czas ACO to czas do ustabilizowania trasy
(patrz [Pomiar czasu](#pomiar-czasu)).

### Wizualizacja

Jeden przebieg ACO w oknie pygame, na dużym grafie sieci: przed awarią, potem po jednej awarii (łącza albo
węzła) albo po trzech kolejnych awariach łączy. Widać rzeczywiste ścieżki mrówek z każdej iteracji, feromon,
najlepszą trasę ACO, optimum Dijkstry (liczone od nowa w każdej fazie), trasę sprzed awarii i uszkodzone
elementy. Z prawej jest faza, iteracja, koszt trasy ACO i Dijkstry, odchylenie od optimum i wykres zbieżności,
a pod grafem tabela statystyk dla wszystkich faz (koszt, skoki, iteracja i czas obliczeń).

Awarie, seedy i budżety są takie jak w eksperymentach: pojedyncza awaria to scenariusz z walidacji strojenia,
trzy awarie to sekwencja z `aco_multi_failure.py`. Wariant warm zachowuje feromon po awarii (bez starej
trasy), cold zaczyna od nowa. Przebieg z eksperymentu jest porównywany z plikami w `results/`, a czas obliczeń w tabeli pochodzi
wtedy z oficjalnego pomiaru. Gdy tych plików nie ma albo ustawienia są inne, program przy starcie powtarza ten sam
przebieg bez rysowania i mierzy czas na tym komputerze (mediana, `src/visualization/timing.py`). Źródło czasów jest
podane na ekranie. Czas animacji nie jest czasem obliczeń.

Kolumny tabeli statystyk:

| Kolumna | Znaczenie |
|---|---|
| koszt [ms] | opóźnienie znalezionej trasy, czyli suma opóźnień łączy (nie czas obliczeń) |
| skoki | liczba łączy na trasie |
| czas [ms] (Dijkstra) | czas obliczenia trasy przez Dijkstrę |
| od optimum | o ile procent trasa ACO jest droższa od optymalnej trasy Dijkstry |
| iteracja | iteracja, w której ACO znalazło obecną najlepszą trasę / wszystkie iteracje w fazie |
| czas do trasy [ms] | czas obliczeń ACO do końca iteracji, w której znalazło końcową trasę fazy |

Czas ACO pojawia się na końcu fazy, bo dopiero wtedy wiadomo, która trasa jest końcowa.

```bash
python run_visualization.py Ans --pair 1                         # jedna awaria łącza
python run_visualization.py Geant2010 --pair 1 --failure node    # awaria węzła
python run_visualization.py Geant2010 --pair 1 --failures 3      # trzy kolejne awarie
python run_visualization.py Deltacom --pair 1 --variant cold     # wariant cold
python run_visualization.py Geant2010 --pair 1 --comparison      # Dijkstra i ACO obok siebie
python run_visualization.py --help                               # wszystkie opcje
python run_visualization.py Geant2010 --pair 1 --at 1:6 --screenshot zrzut.png   # zrzut PNG bez okna
```

Klawisz P (albo start z `--comparison`) przełącza na widok porównania: kolejne kroki Dijkstry i mrówki ACO
w dwóch panelach obok siebie, a pod nimi koszt trasy we wszystkich fazach i ta sama tabela statystyk. To ten
sam przebieg, to samo miejsce na osi czasu i to samo przybliżenie. Wymiary węzłów i łączy są wspólne dla obu
widoków (stałe na początku `app.py`). Jeden krok Dijkstry przypada na jedną iterację ACO (gdy kroków
jest więcej niż iteracji, są rozłożone na całą fazę), więc animacja nie porównuje czasu obliczeń.

`--at FAZA[:ITERACJA]` wybiera klatkę zrzutu, `--dijkstra` dokłada panel Dijkstry, `--comparison` zapisuje widok
porównania. Zrzuty użyte w dokumentacji
są w `analysis/zrzuty/`.

Sterowanie: spacja (start/pauza), strzałki w lewo i prawo (krok, przytrzymanie przewija), w górę i w dół
(tempo), Home/End, F (następna awaria), PageUp/PageDown (fazy), D (panel z przebiegiem Dijkstry
w widoku głównym), P (widok porównania), Z (przybliżenie), R (od początku), Esc. Gotowe scenariusze z oczekiwanymi wynikami są w `DEMO.md`.

### Eksperymenty

Wszystko naraz uruchamia `run_experiments.py`. Wyniki zapisują się do `results/`, a wykresy i raport
do `results/analysis/`:

```bash
python run_experiments.py                          # wszystkie eksperymenty i analiza
python run_experiments.py --skip-existing          # tylko brakujące wyniki, potem analiza
python run_experiments.py --only tuning analysis   # wybrane kroki (lista: --help)
python run_experiments.py --quick                  # szybka próba strojenia, zapis do results/quick/
```

`--skip-existing` sprawdza tylko, czy pliki istnieją. Po zmianie kodu algorytmu trzeba uruchomić
eksperymenty bez tej opcji. Każdy krok można też uruchomić osobno:

```bash
python -m src.experiments.dijkstra_baseline   # trasy bazowe + awaria łącza, CSV dla każdej topologii
python -m src.experiments.aco_baseline        # to samo dla ACO (10 seedów na parę), ok. 2 min
python -m src.experiments.aco_memory          # ACO po awarii: warm vs cold, ok. 1 min
python -m src.experiments.aco_parameters      # jeden parametr naraz
python -m src.experiments.aco_tuning          # siatka, walidacja i czas (wiele procesów)
python -m src.experiments.aco_multi_failure   # trzy kolejne awarie łączy
python -m src.experiments.aco_colony          # liczebność kolonii i podział budżetu
python -m src.experiments.aco_scaling         # Cogentco i Kdl, dwa budżety (ok. 15 min, jeden proces)
python -m src.experiments.analysis            # wykresy i raport z gotowych wyników
python -m src.experiments.analysis --out analysis   # wersja dołączona do repozytorium i dokumentacji
python -m src.experiments.multiflow_analysis          # część II: wykresy i raport do analysis/przeplywy/
python -m src.experiments.multiflow --out results/nowe   # część II: powtórzenie eksperymentu (ok. 2 min)
python -m src.experiments.multiflow export            # scenariusze i trasy kandydackie do data/multiflow/
```

Eksperyment części II nie nadpisuje `results/multiflow_raw.csv` bez `--overwrite`. Oryginalny plik zawiera też
wiersze metod porównawczych (zachłanna, wielokrotna zachłanna, MILP), które nie są już częścią kodu; analiza
używa z niego tylko Dijkstry i ACO, a optimum bierze z `data/multiflow/milp_reference.csv`.

### Testy

```bash
python -m pytest                                    # wszystkie
python -m pytest tests/algorithms/dijkstra          # tylko Dijkstra
python -m pytest tests/algorithms/aco               # tylko ACO
python -m pytest tests/test_topology.py             # wczytywanie topologii, model opóźnień
python -m pytest tests/algorithms/aco/test_aco.py::test_same_seed_gives_same_result   # jeden test
python -m pytest tests/algorithms/aco -v            # z nazwami testów
ruff check .                                        # lint (requirements-dev.txt)
```

`tests/test_analysis.py` to test dymny całej analizy: liczy wszystkie eksperymenty w małej skali i trwa około minuty.

### Pozostałe

```bash
python -m src.structures_and_data.survey   # przegląd topologii, zapis do data/survey.csv
```

Katalog `results/` jest w `.gitignore`. Wyniki generuje się lokalnie.

## Struktura

```
run_dijkstra.py             jedna trasa Dijkstrą (wywołuje src/algorithms/dijkstra/__main__.py)
run_aco.py                  jedna trasa ACO (wywołuje src/algorithms/aco/__main__.py)
run_simulation.py           jeden scenariusz awarii: Dijkstra i ACO przed i po awarii
run_visualization.py        demonstracja ACO z awariami w oknie pygame (DEMO.md)
run_experiments.py          uruchamia eksperymenty po kolei, a na końcu analizę
doc.tex, doc.pdf            dokumentacja końcowa (pdflatex, rysunki z analysis/)
analysis/                   wykresy i raport.md z pełnych wyników, zrzuty wizualizacji w analysis/zrzuty/

data/raw/                   topologie z Topology Zoo (.graphml)
data/survey.csv             statystyki wszystkich topologii (wynik src/structures_and_data/survey.py)
data/multiflow/             część II: scenariusze (przepływy, zapotrzebowania, awarie), trasy kandydackie,
                            wartości optimum (milp_reference.csv) i ich pochodzenie (zrodlo.json)

src/config.py               stałe: parametry modelu opóźnień, wybrane topologie, ziarna
src/simulation.py           wybór awarii łącza i węzła, StableAntColony, run_scenario(): przed i po awarii
src/metrics.py              metryki pojedynczego wyniku: koszt, skoki, adaptacja, czasy (time_metrics)
src/algorithms/dijkstra/
    dijkstra.py             Dijkstra i reroute() po awarii
    __main__.py             jedna trasa z linii poleceń
src/algorithms/aco/
    aco.py                  AntColonyRouteFinder: find_route() i reroute()
    __main__.py             jedna trasa z linii poleceń
src/experiments/
    dijkstra_baseline.py    Dijkstra: trasy bazowe i awaria łącza na trasie
    aco_baseline.py         ACO: trasy bazowe i awaria łącza na trasie ACO (w miarę możliwości wspólnego)
    aco_memory.py           ACO po awarii: z zachowanymi feromonami (warm) vs od zera (cold)
    aco_parameters.py       ACO po awarii: zmiana jednego parametru naraz
    aco_tuning.py           siatka alpha × beta × rho × Q, walidacja na nowych parach, pomiar czasu
    aco_multi_failure.py    trzy kolejne awarie łączy, warm i cold
    aco_colony.py           liczba mrówek przed i po awarii, stały budżet konstrukcji
    aco_scaling.py          skalowalność: Cogentco i Kdl, budżet referencyjny i 4x większy
    analysis.py             wykresy PNG i raport.md z plików CSV
    multiflow.py            część II: scenariusze wielu przepływów, awarie, Dijkstra i ACO
    multiflow_analysis.py   część II: tabele, wykresy i raport (analysis/przeplywy/)
src/multiflow/
    model.py                przepływy, trasy kandydackie (Yen), obciążenia, MLU, ocena przydziału
    aco.py                  AssignmentColony: ACO dla wspólnego przydziału tras
    methods.py              routing najkrótszymi trasami, historia poprawek
src/visualization/
    frames.py               przebieg rozpisany na iteracje: ścieżki mrówek, feromon, fazy, ślad Dijkstry
    timing.py               czasy do tabeli: z results/ albo zmierzone na tym komputerze
    official.py             porównanie z wynikami w results/ i oficjalne czasy
    story.py                nazwy elementów i odchylenie od optimum
    app.py                  okno pygame: graf, koszty tras, wykres zbieżności, tabela statystyk, oś czasu
src/structures_and_data/
    topology.py             wczytywanie topologii jako grafu ważonego (wspólne wejście)
    result.py               RouteResult: wspólny format wyniku algorytmów
    pairs.py                sample_pairs(): losowanie par źródło–cel do eksperymentów
    survey.py               przegląd i wybór topologii

tests/test_topology.py      testy topologii i modelu opóźnień
tests/test_metrics.py       czasy: stabilizacja, pierwsza trasa, 5% od optimum
tests/test_simulation.py    symulator, wybór awarii, powtarzalność mrówek
tests/test_visualization.py zgodność z eksperymentami, feromon, rysowanie bez okna, sterowanie
tests/test_aco_baseline.py  wyniki ACO w formacie Dijkstry
tests/test_aco_tuning.py    siatka, podział par, miary i przedziały ufności
tests/algorithms/dijkstra/  testy Dijkstry
tests/algorithms/aco/       testy ACO
tests/test_multiflow.py     część II: model, ACO na małych grafach, zgodność z Dijkstrą i zapisanymi scenariuszami
```

## Dane

Zbiór Internet Topology Zoo to 276 sieci szkieletowych operatorów i sieci akademickich.
Węzły to routery lub punkty obecności (PoP), krawędzie to łącza. Większość węzłów ma
współrzędne geograficzne.

`src/structures_and_data/survey.py` liczy dla każdej topologii liczbę węzłów i krawędzi, braki współrzędnych,
hiperkrawędzie i spójność. Jako kandydatów zostawia sieci spójne, bez hiperkrawędzi, w których
współrzędnych brakuje dla co najwyżej 11% węzłów. Z nich wybrałyśmy po jednej sieci w każdym
rozmiarze:

| Topologia | Rozmiar | Węzły | Krawędzie | Braki współrzędnych |
|---|---|---|---|---|
| Ans | mała | 18 | 25 | 0 |
| Geant2010 | średnia | 37 | 56 | 0 |
| Deltacom | duża | 113 | 161 | 12 (10,6%) |

## Model sieci

Topology Zoo nie podaje kosztów łączy, więc szacujemy **opóźnienie** każdego łącza
z odległości między węzłami:

```
waga [ms] = odległość_km × ROUTE_FACTOR / SPEED_KM_PER_MS + HOP_DELAY_MS
```

| Stała | Wartość | Znaczenie |
|---|---|---|
| odległość_km | — | odległość po powierzchni Ziemi (wzór haversine) |
| `ROUTE_FACTOR` | 1.4 | kabel jest dłuższy niż linia prosta, bo biegnie wzdłuż dróg i torów |
| `SPEED_KM_PER_MS` | 200 | prędkość światła w światłowodzie, ok. 2/3 c |
| `HOP_DELAY_MS` | 0.5 | stały narzut routera (kolejkowanie, przetwarzanie) |

Koszt trasy to suma wag jej łączy, czyli szacowane opóźnienie w jedną stronę.
Na przykład w Geant2010 łącze SK–AT (55 km) ma wagę 0.88 ms, a IL–UK (3603 km) 25.72 ms.

Przygotowanie grafu w `load_topology()`:

1. Krawędzie równoległe są scalane w jedną krawędź, pętle własne są usuwane.
2. Brakujące współrzędne są uzupełniane średnią współrzędnych sąsiadów. Krok powtarza się,
   dopóki wszystkie węzły nie mają współrzędnych.
   Uwaga: węzeł z jednym sąsiadem dostaje dokładnie jego współrzędne, więc łącze między nimi
   ma 0 km i wagę 0.5 ms. Dotyczy to części łączy w Deltacom.
3. Topologia jest odrzucana (`ValueError`), jeśli jest niespójna albo brakuje w niej
   współrzędnych dla więcej niż `MAX_MISSING_COORDS_FRAC` (11%) węzłów.

## Wspólny format wejścia i wyjścia

Wszystkie algorytmy dostają graf z `load_topology()`:

```python
from src.structures_and_data.topology import load_topology

G = load_topology("Geant2010")
G["0"]["1"]["weight"]   # opóźnienie łącza w ms
G.nodes["0"]["label"]   # nazwa węzła, np. miasto
```

- `nx.Graph`: nieskierowany, spójny, bez pętli i krawędzi równoległych; węzły to stringi.
- Atrybuty węzła: `label` (str), `lat`, `lon` (float, stopnie), `imputed` (bool, czy
  współrzędne zostały uzupełnione).
- Atrybuty krawędzi: `weight` (float, ms), `length_km` (float).

Algorytmy zwracają `RouteResult` (`src/structures_and_data/result.py`):

- `path`: lista węzłów od źródła do celu albo `None`, jeśli trasy nie ma,
- `cost`: suma wag w ms (`math.inf`, gdy brak trasy),
- `time`: cały czas obliczeń w ms (oba algorytmy mierzą `time.perf_counter()`); w ACO to cały budżet
  iteracji, dlatego do porównań służy `time_metrics()`,
- `history`: w ACO dla każdej iteracji najlepsza dotąd trasa, jej koszt i czas od startu; w Dijkstrze `None`.

## Wybór awarii

W projekcie są dwa sposoby wyboru awarii:

| Tryb | Gdzie | Cel |
|---|---|---|
| **awaria trafiająca w trasę ACO** | symulator, `aco_baseline.py`, `aco_memory.py` | pokazać rzeczywistą reakcję ACO na uszkodzenie jego trasy |
| **stała awaria z trasy Dijkstry** (`failure_source = "dijkstra_fixed"`) | `aco_parameters.py`, `aco_tuning.py`, `aco_multi_failure.py`, `aco_colony.py`, wizualizacja | porównywać konfiguracje przy tej samej awarii |

### Eksperymenty parametrów i strojenie

`build_scenarios()` w `src/experiments/aco_parameters.py` ustala awarię **przed uruchomieniem ACO**, raz na parę
i rodzaj awarii. Kandydaci to łącza albo węzły pośrednie trasy Dijkstry, uporządkowane deterministycznie
z seeda awarii (indeks pary). Element, którego usunięcie odcina cel, jest odrzucany i brany jest następny
(`rejected_elements`, licznik `replaced_cut_element`). Jeśli każdy odcina cel, scenariusz jest pomijany
(`disconnected` w `*_counts_*.csv`). Element jest zapisany w scenariuszu i w `scenario_id`
(np. `Ans|4->5|edge:4-5`), a wszystkie konfiguracje, seedy oraz warianty warm i cold używają dokładnie
tej samej awarii. Kolumna `failure_hit_aco_route` mówi, czy awaria trafiła w trasę ACO danej konfiguracji.

### Symulator

`choose_failed_element()` w `src/simulation.py` uszkadza, w tej kolejności:

1. element wspólny dla tras Dijkstry i ACO (`failure_source = "common"`),
2. element trasy ACO (`"aco"`),
3. element trasy Dijkstry (`"dijkstra"`), tylko gdy na trasie ACO nie ma czego uszkodzić: ACO nie
   znalazło trasy albo przy awarii węzła jego trasa nie ma węzłów pośrednich.

Awaria zależy więc od trasy ACO i w różnych konfiguracjach może trafić w inny element. Każdy element
ma stałą pozycję losową z (seed, element) i wybierany jest ten z najniższą, więc podobne trasy
zwykle dostają tę samą awarię. Dijkstra liczy optimum dla tej samej awarii co ACO. `aco_memory.py`
pomija przypadek 3. `dijkstra_baseline.py` nie uruchamia ACO i nadal uszkadza pierwsze łącze
trasy Dijkstry.

## Pomiar czasu

ACO nie wie, kiedy skończyć, więc cały czas działania zależy głównie od ustawionej liczby iteracji.
Dlatego `time_metrics()` w `src/metrics.py` liczy kilka czasów (w ms, od startu fazy):

| Kolumna | Znaczenie |
|---|---|
| `time_ms` | do ustabilizowania trasy: koniec iteracji, po której najlepsza trasa już się nie zmieniła |
| `stable_iteration` | numer tej iteracji (od 1): w niej ACO znalazło końcową trasę; 0, jeśli stara trasa przetrwała awarię i została (tylko symulator) |
| `max_iterations` | ile iteracji ACO wykonało łącznie (budżet), dla Dijkstry puste |
| `first_route_time_ms` | do pierwszej działającej trasy, czyli do przywrócenia łączności |
| `adaptation_time_ms` | do pierwszej trasy najwyżej 5% droższej od optimum |
| `total_time_ms` | cały budżet iteracji |

Jeśli zdarzenie nie nastąpiło, pole jest puste. Dla Dijkstry wszystkie czasy są równe, bo od razu
zwraca optimum. Do czasu po awarii wlicza się usunięcie feromonów z uszkodzonych łączy.

Czas stabilizacji ma dwa ograniczenia:
- Wiadomo go dopiero po całym budżecie, a dłuższy budżet może dać późniejszą poprawę trasy.
- Krótki czas może oznaczać, że ACO szybko utknęło na złej trasie.

Dlatego po awarii ACO najlepiej porównywać z Dijkstrą przez `adaptation_time_ms` **razem z odsetkiem
przebiegów, które osiągnęły 5%**, a `time_ms` podawać obok jakości trasy. Kolumna `dijkstra_time_ms`
w wynikach po awarii to czas Dijkstry dla tej samej awarii.

## Eksperymenty

`src/experiments/dijkstra_baseline.py` dla każdej topologii losuje 100 par źródło–cel (`seed=0`) i zapisuje:

- `results/dijkstra_<topologia>.csv`: koszt, liczbę skoków i czas dla każdej pary;
- `results/dijkstra_failures_<topologia>.csv`: koszt przed i po awarii pierwszego łącza na
  trasie. Jeśli awaria odcina źródło od reszty sieci, jest `disconnected = True`, a
  `cost_ratio` wynosi `inf`. Takie wiersze trzeba pominąć przy liczeniu średnich.

`src/experiments/aco_baseline.py` robi to samo dla ACO, na tych samych 100 parach i dla każdego seeda
z `SEEDS` (0–9). Budżet jest taki jak w symulatorze: 20 mrówek × 50 iteracji, po awarii reroute 10 × 10
z zachowanymi feromonami. Zapisuje:

- `results/aco_<topologia>.csv`: te same kolumny co `dijkstra_<topologia>.csv` oraz `seed`, `found`,
  `optimal_cost` (koszt Dijkstry) i `cost_ratio` (ACO / optimum);
- `results/aco_failures_<topologia>.csv`: awaria łącza wybrana osobno dla każdego seeda (patrz
  [Wybór awarii](#wybór-awarii)). Nie jest to ta sama awaria co w `dijkstra_failures_*.csv`, więc tych
  plików nie należy łączyć. Wynik Dijkstry po tej samej awarii jest w kolumnach `optimal_after` i
  `dijkstra_time_ms`. `cost_ratio` to koszt po awarii / koszt przed, a `cost_ratio_vs_optimal` to koszt
  po awarii / optimum. Dodatkowo są `seed`, `failure_source`, `found_after` i `adaptation_iteration`.
  Przebiegi, w których ACO nie znalazło trasy przed awarią, są pomijane.

Oba pliki mają też czasy opisane w sekcji [Pomiar czasu](#pomiar-czasu).

`src/experiments/aco_memory.py` dla każdej topologii bierze 10 par i seedy 0–9, uszkadza łącze lub
węzeł na trasie ACO (w miarę możliwości wspólny z trasą Dijkstry) i porównuje ACO z zachowanymi feromonami (warm) z ACO od zera (cold) przy tym
samym budżecie. Zapisuje `results/aco_memory_{raw,counts,variants,pairs}_<topologia>.csv`.

`src/experiments/aco_parameters.py` bierze 20 par i seedy 0–9, ustala jedną awarię na parę i rodzaj awarii
(patrz [Wybór awarii](#wybór-awarii)) i zmienia
po jednym parametrze względem konfiguracji bazowej (9 konfiguracji, 100 iteracji po awarii). Zapisuje
`results/aco_parameters_{scenarios,counts,raw,summary,vs_baseline}_<topologia>.csv`.

`src/experiments/aco_tuning.py` szuka dobrych parametrów ACO w trzech krokach:

1. **Siatka** kombinacji `alpha`, `beta`, `rho` i `Q` na 20 parach (te same co w `aco_parameters.py`),
   3 seedy. Próbą kontrolną jest `alpha=0`, czyli mrówki bez feromonu.
2. **Walidacja** na 30 innych parach i 10 seedach: konfiguracja bazowa, `alpha=0.5`, najlepsza z feromonem,
   najlepsza bez feromonu i bez feromonu z tym samym `beta` co najlepsza z feromonem, po awarii w wariancie warm i cold (10 mrówek × 50 iteracji).
   Pary są nowe, ale sieci te same, więc wynik nie mówi nic o innych topologiach.
3. **Czas** przed awarią łącza i po niej (warm), razem z czasem Dijkstry, na parach walidacyjnych, w których
   można uszkodzić łącze bez odcięcia celu (3 seedy). Mierzony osobno w jednym procesie, bo równoległe
   procesy zakłócają pomiar. Z tych danych analiza liczy też opłacalność ACO względem Dijkstry.

Główna miara to `within_5`: odsetek wszystkich przebiegów z trasą najwyżej 5% droższą od optimum, przy czym
brak trasy to porażka. Mediana `cost_ratio` pomija przebiegi bez trasy. Zapisuje
`results/aco_tuning_{grid,ranking,validation,time}.csv`.

`src/experiments/analysis.py` czyta gotowe pliki CSV i tworzy `results/analysis/raport.md` oraz wykresy PNG.
Przedziały 95% to bootstrap po parach źródło–cel, bo przebiegi tej samej pary są od siebie zależne.

`src/experiments/aco_scaling.py` sprawdza nastrojone ACO (bez ponownego strojenia) na Cogentco (197 węzłów)
i Kdl (754) według reguł walidacji: 30 par, seedy 0–9, awaria łącza i węzła z trasy Dijkstry, warm i cold.
Budżet referencyjny to 20×50 przed i 10×50 po awarii, zwiększony 40×100 i 20×100. Obie sieci mają węzły
typu hyperedge, więc wyniki zapisują też, czy hyperedge jest końcem pary, leży na trasie optymalnej albo uległ
awarii. Zapisuje `results/aco_scaling_{raw,counts}.csv` i części z manifestami w `results/aco_scaling_parts/`.

`src/experiments/multiflow.py` (część II) dla Geant2010 i Deltacom tworzy po 20 scenariuszy po 20 przepływów
(profil równomierny i skupiony), trzy poziomy ruchu (wspólne przeskalowanie zapotrzebowań, więc nie są to
niezależne problemy) i awarię najbardziej obciążonego łącza routingu Dijkstrą, która nie rozłącza żadnej pary.
Dla każdej instancji przed awarią i po niej liczy routing Dijkstrą i ACO (α=1, β=2, ρ=0,1; 10 mrówek × 50
iteracji; 5 seedów). Zapisuje `results/multiflow_raw.csv` i części z manifestami w `results/multiflow_parts/`.

## Dokumentacja

`doc.tex` to dokumentacja końcowa. PDF:

```bash
pdflatex doc.tex && pdflatex doc.tex
```

Rysunki pochodzą z `analysis/` (`python -m src.experiments.analysis --out analysis`) i `analysis/przeplywy/`
(`python -m src.experiments.multiflow_analysis`).
