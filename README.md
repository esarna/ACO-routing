# ACO-routing

Porównanie algorytmu mrówkowego (ACO) z algorytmem Dijkstry w routingu w sieciach
komputerowych, na prawdziwych topologiach z [Internet Topology Zoo](https://topology-zoo.org/).
Sprawdzamy koszt znalezionych tras, czas obliczeń i reakcję na awarię łącza lub węzła.

## Stan prac

| Część | Stan |
|---|---|
| Dane i model sieci (graf ważony) | `src/topology.py` |
| Dijkstra + ponowne wyznaczanie trasy po awarii | `src/dijkstra.py` |
| Eksperymenty bazowe dla Dijkstry | `src/experiments.py` |
| Algorytm ACO | do zrobienia |
| Symulator awarii (zmiany topologii w trakcie działania ACO) | do zrobienia |
| Porównanie i wizualizacje | do zrobienia |

## Uruchomienie

Wymagany Python 3.12+ (testowane na 3.14).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Wszystkie polecenia uruchamiamy z katalogu głównego repo:

```bash
python -m pytest              
python -m src.experiments
python -m src.survey
```

Katalog `results/` jest w `.gitignore`. Wyniki generuje się lokalnie.

## Struktura

```
data/raw/          topologie z Topology Zoo (.graphml)
data/survey.csv    statystyki wszystkich topologii (wynik src/survey.py)
src/config.py      stałe: parametry modelu opóźnień, wybrane topologie, ziarna
src/topology.py    wczytywanie topologii jako grafu ważonego (wspólne wejście)
src/dijkstra.py    Dijkstra i reroute() po awarii
src/result.py      RouteResult: wspólny format wyniku algorytmów
src/experiments.py eksperymenty: trasy bazowe i awaria łącza na trasie
src/survey.py      przegląd i wybór topologii
tests/             testy (pytest)
```

## Dane

Zbiór Internet Topology Zoo to 276 sieci szkieletowych operatorów i sieci akademickich.
Węzły to routery lub punkty obecności (PoP), krawędzie to łącza. Większość węzłów ma
współrzędne geograficzne.

`src/survey.py` liczy dla każdej topologii liczbę węzłów i krawędzi, braki współrzędnych,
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
from src.topology import load_topology

G = load_topology("Geant2010")
G["0"]["1"]["weight"]   # opóźnienie łącza w ms
G.nodes["0"]["label"]   # nazwa węzła, np. miasto
```

- `nx.Graph`: nieskierowany, spójny, bez pętli i krawędzi równoległych; węzły to stringi.
- Atrybuty węzła: `label` (str), `lat`, `lon` (float, stopnie), `imputed` (bool, czy
  współrzędne zostały uzupełnione).
- Atrybuty krawędzi: `weight` (float, ms), `length_km` (float).

Algorytmy zwracają `RouteResult` (`src/result.py`):

- `path`: lista węzłów od źródła do celu albo `None`, jeśli trasy nie ma,
- `cost`: suma wag w ms (`math.inf`, gdy brak trasy),
- `time`: czas obliczeń w ms.

## Eksperymenty

`src/experiments.py` dla każdej topologii losuje 100 par źródło–cel (`seed=0`) i zapisuje:

- `results/dijkstra_<topologia>.csv`: koszt, liczbę skoków i czas dla każdej pary;
- `results/dijkstra_failures_<topologia>.csv`: koszt przed i po awarii pierwszego łącza na
  trasie. Jeśli awaria odcina źródło od reszty sieci, jest `disconnected = True`, a
  `cost_ratio` wynosi `inf`. Takie wiersze trzeba pominąć przy liczeniu średnich.
