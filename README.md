# ACO-routing

Porównanie algorytmu mrówkowego (ACO) z algorytmem Dijkstry w routingu w sieciach
komputerowych, na prawdziwych topologiach z [Internet Topology Zoo](https://topology-zoo.org/).
Sprawdzamy koszt znalezionych tras, czas obliczeń i reakcję na awarię łącza lub węzła.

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
| Uruchamianie eksperymentów, wykresy i raport | `run_experiments.py`, `src/experiments/analysis.py` |
| Symulator awarii łącza lub węzła (Dijkstra i ACO przed i po awarii) | `src/simulation.py`, `run_simulation.py` |
| Wizualizacja scenariusza awarii (Dijkstra i ACO obok siebie, pygame) | `src/visualization/`, `run_visualization.py` |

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

Jeden scenariusz awarii w oknie pygame. Oba algorytmy są animowane krok po kroku, każdy panel
ma własną legendę:

- **Dijkstra (lewo):** jeden krok to zdjęcie jednego węzła z kolejki. Widać węzły odwiedzone, węzły
  w kolejce, łącza sprawdzane w danym kroku (fioletowe) i drzewo najkrótszych ścieżek. Po dojściu do
  celu pokazuje się trasa.
- **ACO (prawo):** jeden krok to jedna iteracja, czyli przejście wszystkich mrówek. Kolor łącza oznacza
  ilość feromonu zostawionego przez mrówki (bez wartości startowej): od turkusowego (mało) przez żółty do pomarańczowego (dużo). Skala jest liniowa i
  wspólna dla całego przebiegu, więc widać narastanie i parowanie. Szare łącze nie ma
  śladu: nie prowadziła przez nie trasa żadnej mrówki, która doszła do celu, albo zostało mniej niż 1%
  tego, co zostawia jedna mrówka na trasie optymalnej (Q / koszt). Ten próg rośnie razem z Q, więc słabe
  ślady widać też przy małym Q. Niebieska linia to najlepsza dotąd trasa. W nagłówku są parametry: α, β, ρ, Q oraz
  liczba mrówek i iteracji.

Krok 0 to stan początkowy: w kolejce Dijkstry jest tylko źródło, a w ACO feromony mają wartość
startową. Oba algorytmy robią po jednym kroku na raz. Ten, który skończy wcześniej, czeka na swoim
wyniku, a potem następuje awaria i oba liczą trasę od nowa. Pod panelami są wykres najlepszego
kosztu ACO (pomarańczowy), optimum Dijkstry (fioletowa linia przerywana) i tabela z kosztem,
różnicą ACO względem optimum Dijkstry (+n%), liczbą skoków, krokami, limitem iteracji i czasem. „Kroki / it.” to dla Dijkstry liczba kroków, a dla ACO
iteracja, w której znaleziono pokazaną trasę. Maksymalna liczba iteracji jest osobno w kolumnie
„maks. it.”, a bieżąca iteracja w nagłówku panelu. Czas ACO to czas do ostatniej jak dotąd zmiany najlepszej trasy,
więc przestaje rosnąć, gdy trasa się ustabilizuje. Wyniku, którego jeszcze nie ma, pokazuje kreska: Dijkstra ma wynik dopiero po dojściu do celu, a ACO pokazuje najlepszą dotąd znalezioną trasę.

| Parametr | Domyślnie | Znaczenie |
|---|---|---|
| `topology` | `Geant2010` | nazwa topologii z `data/raw/` |
| `source`, `target` | losowe | id węzłów (od 0); bez nich para jest losowana z `--seed` |
| `--failure edge\|node` | `edge` | awaria łącza albo węzła wspólnego dla obu tras, a jeśli go nie ma, na trasie ACO |
| `--seed` | 0 | ziarno: para węzłów, wybór uszkodzonego elementu, losowość mrówek |
| `--speed` | 10 | kroki na sekundę na starcie (1, 2, 5, 10, 20, 40) |
| `--ants` | 20 | mrówki na iterację przed awarią |
| `--iterations` | 50 | iteracje przed awarią |
| `--reroute-ants` | 10 | mrówki na iterację po awarii |
| `--reroute-iterations` | 10 | iteracje po awarii (z feromonami sprzed awarii) |
| `--alpha` | 1 | waga feromonu przy wyborze łącza |
| `--beta` | 2 | waga heurystyki (1 / opóźnienie łącza) |
| `--rho` | 0.1 | parowanie: co iterację znika ułamek `rho` feromonu |
| `--q` | 100 | ilość feromonu zostawiana przez mrówkę (dzielona przez koszt jej trasy) |

```bash
python run_visualization.py Geant2010 0 20                     # awaria łącza, parametry domyślne
python run_visualization.py Geant2010 16 25 --failure node     # awaria węzła
python run_visualization.py Ans --seed 3 --speed 5             # mała sieć, losowa para, wolniej
python run_visualization.py Deltacom 0 50 --ants 40 --iterations 100   # duża sieć, więcej mrówek
python run_visualization.py Geant2010 0 20 --rho 0.3 --reroute-iterations 30   # szybsze parowanie
python run_visualization.py Geant2010 0 20 --alpha 2 --beta 1  # mocniej feromon, słabiej heurystyka
```

Ten sam seed (domyślnie zawsze 0) i te same argumenty dają ten sam przebieg (poza zmierzonymi
czasami). Przy małej zmianie parametrów przebieg jest zwykle podobny, bo każda mrówka ma własny ciąg
losowy z (seed, faza, iteracja, numer mrówki), a wybór awarii nie zmienia się, dopóki ten sam element
ma najniższą pozycję wśród kandydatów. Nie da się tego zagwarantować: feromon wzmacnia małe różnice
i czasem trasa jednak się zmieni. Symulator i wizualizacja używają do tego `StableAntColony` z
`src/simulation.py`. `run_aco.py` i eksperymenty używają zwykłego ACO (jeden ciąg losowy na przebieg).

Domyślne wartości to te same, których używają `run_simulation.py` i eksperymenty. Przy domyślnych
parametrach ACO trasy i koszty są identyczne z `run_simulation.py` dla tych samych argumentów
(`run_simulation.py` nie przyjmuje parametrów ACO). Ślad Dijkstry liczy
`dijkstra_trace()` w `src/visualization/frames.py`: to kopia `dijkstra()` zapisująca stan po każdym
kroku. Koszt i czas w tabeli pochodzą z oryginalnej `dijkstra()`.

Sterowanie: na pasku są przyciski (początek, krok wstecz, start/pauza, krok dalej, koniec, wolniej,
szybciej) i suwak, który można kliknąć albo przeciągnąć. Czerwona kreska na suwaku oznacza awarię.

| Klawisz | Działanie |
|---|---|
| spacja | start / pauza (na końcu: od początku) |
| ← / → | jeden krok; przytrzymanie przewija coraz szybciej (przyciski na pasku też) |
| Shift + ← / → | 10 kroków |
| + / - (lub ↑ / ↓) | tempo: 1, 2, 5, 10, 20, 40 kroków/s |
| F | skok do momentu awarii |
| Home / End | początek / koniec |
| R | od początku z odtwarzaniem |
| Esc | wyjście |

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
python -m src.experiments.analysis            # wykresy i raport z gotowych wyników
```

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
run_visualization.py        ten sam scenariusz w oknie pygame
run_experiments.py          uruchamia eksperymenty po kolei, a na końcu analizę

data/raw/                   topologie z Topology Zoo (.graphml)
data/survey.csv             statystyki wszystkich topologii (wynik src/structures_and_data/survey.py)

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
    analysis.py             wykresy PNG i raport.md z plików CSV
src/visualization/
    frames.py               przebieg scenariusza rozpisany na kroki (ślad Dijkstry, iteracje ACO, oś czasu)
    app.py                  okno pygame: dwa panele z legendą, wykres zbieżności, tabela, pasek odtwarzania
src/structures_and_data/
    topology.py             wczytywanie topologii jako grafu ważonego (wspólne wejście)
    result.py               RouteResult: wspólny format wyniku algorytmów
    pairs.py                sample_pairs(): losowanie par źródło–cel do eksperymentów
    survey.py               przegląd i wybór topologii

tests/test_topology.py      testy topologii i modelu opóźnień
tests/test_metrics.py       czasy: stabilizacja, pierwsza trasa, 5% od optimum
tests/test_simulation.py    symulator, wybór awarii, powtarzalność mrówek
tests/test_visualization.py zgodność klatek z symulatorem, rysowanie bez okna
tests/test_aco_baseline.py  wyniki ACO w formacie Dijkstry
tests/test_aco_tuning.py    siatka, podział par, miary i przedziały ufności
tests/algorithms/dijkstra/  testy Dijkstry
tests/algorithms/aco/       testy ACO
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

Projekt świadomie ma dwa tryby wyboru awarii:

| Tryb | Gdzie | Cel |
|---|---|---|
| **awaria trafiająca w trasę ACO** | symulator, wizualizacja, `aco_baseline.py`, `aco_memory.py` | pokazać rzeczywistą reakcję ACO na uszkodzenie jego trasy |
| **stała awaria z trasy Dijkstry** (`failure_source = "dijkstra_fixed"`) | `aco_parameters.py`, `aco_tuning.py` | porównać konfiguracje uczciwie: jedyną różnicą są parametry ACO |

### Eksperymenty parametrów i strojenie

`build_scenarios()` w `src/experiments/aco_parameters.py` ustala awarię **przed uruchomieniem ACO**, raz na parę
i rodzaj awarii. Kandydaci to łącza albo węzły pośrednie trasy Dijkstry, uporządkowane deterministycznie
z seeda awarii (indeks pary). Element, którego usunięcie odcina cel, jest odrzucany i brany jest następny
(`rejected_elements`, licznik `replaced_cut_element`). Jeśli każdy odcina cel, scenariusz jest pomijany
(`disconnected` w `*_counts_*.csv`). Element jest zapisany w scenariuszu i w `scenario_id`
(np. `Ans|4->5|edge:4-5`), a wszystkie konfiguracje, seedy oraz warianty warm i cold używają dokładnie
tej samej awarii. Kolumna `failure_hit_aco_route` mówi, czy awaria trafiła w trasę ACO danej konfiguracji.

### Symulator i demo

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
| `stable_iteration` | numer tej iteracji (od 1): w niej ACO znalazło końcową trasę; 0, jeśli stara trasa przetrwała awarię i została (tylko symulator i wizualizacja) |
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
