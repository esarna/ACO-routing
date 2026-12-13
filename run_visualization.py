"""Demonstracja ACO w oknie pygame: eksploracja, awaria, adaptacja i porównanie z Dijkstrą.

    python run_visualization.py Ans --pair 1
    python run_visualization.py Geant2010 --pair 1 --failures 3
    python run_visualization.py Geant2010 --pair 1 --failure node
    python run_visualization.py Deltacom --pair 1 --variant cold
    python run_visualization.py Geant2010 --pair 1 --comparison  # Dijkstra i ACO obok siebie (klawisz P)
    python run_visualization.py Ans 0 7 --alpha 2 --q 100       # własna para i parametry

Domyślnie: konfiguracja nastrojona (alpha 0.5, beta 0.5, rho 0.1, Q 0.01), 20x50 przed awarią i 10x50 po
awarii, para walidacyjna nr 0. Awaria jest wybierana z trasy Dijkstry, tak jak w eksperymentach. Przebieg
z eksperymentu jest sprawdzany z CSV, pozostałe są oznaczane jako demonstracja. Gotowe scenariusze: DEMO.md.
"""
import argparse
from pathlib import Path

from src.config import TOPOLOGIES
from src.experiments.aco_multi_failure import FINAL_CONFIG, N_PAIRS, N_TUNING_PAIRS
from src.experiments.aco_tuning import split_pairs
from src.structures_and_data.topology import load_topology
from src.visualization.app import DEFAULT_SIZE, SPEEDS, run, screenshot
from src.visualization.frames import RESEARCH_BUDGET, simulate


def parse_size(value):
    try:
        width, height = (int(x) for x in value.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("rozmiar w postaci SZEROKOŚĆxWYSOKOŚĆ, np. 1600x900") from None
    return width, height


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("topology", nargs="?", default="Geant2010",
                   help=f"topologia (eksperymenty: {', '.join(TOPOLOGIES)})")
    p.add_argument("source", nargs="?", help="id węzła źródłowego (zamiast --pair)")
    p.add_argument("target", nargs="?", help="id węzła docelowego")
    p.add_argument("--pair", type=int, default=None,
                   help=f"numer pary walidacyjnej 0-{N_PAIRS - 1} (domyślnie 0, gdy nie podano węzłów)")
    p.add_argument("--failure", choices=["edge", "node"], default="edge",
                   help="awaria łącza albo węzła (domyślnie edge)")
    p.add_argument("--failures", type=int, choices=[1, 3], default=1, help="1 awaria albo 3 kolejne awarie łączy")
    p.add_argument("--variant", choices=["warm", "cold"], default="warm",
                   help="warm: feromon zostaje po awarii, cold: kolonia od nowa (domyślnie warm)")
    p.add_argument("--seed", type=int, default=0, help="seed ACO (eksperymenty: 0-9, domyślnie 0)")
    p.add_argument("--speed", type=float, default=None, help=f"iteracje na sekundę, zaokrąglane do {SPEEDS}")
    p.add_argument("--size", type=parse_size, default=DEFAULT_SIZE, help="rozmiar okna, np. 1600x900")
    p.add_argument("--play", action="store_true", help="odtwarzanie od razu po starcie")
    p.add_argument("--comparison", action="store_true",
                   help="start w widoku porównania: Dijkstra i ACO obok siebie (klawisz P przełącza)")
    p.add_argument("--screenshot", type=Path, default=None,
                   help="zapisuje jedną klatkę do PNG zamiast otwierać okno (z --at, --dijkstra)")
    p.add_argument("--at", default="0", help="klatka zrzutu: FAZA albo FAZA:ITERACJA (domyślnie koniec fazy 0)")
    p.add_argument("--dijkstra", action="store_true", help="zrzut z panelem Dijkstry (jak klawisz D)")

    aco = p.add_argument_group("ACO (ustawienia spoza eksperymentów są oznaczane jako demonstracja)")
    aco.add_argument("--ants", type=int, default=RESEARCH_BUDGET["ants"], help="mrówki na iterację przed awarią")
    aco.add_argument("--iterations", type=int, default=RESEARCH_BUDGET["iterations"], help="iteracje przed awarią")
    aco.add_argument("--reroute-ants", type=int, default=RESEARCH_BUDGET["reroute_ants"],
                     help="mrówki na iterację po awarii")
    aco.add_argument("--reroute-iterations", type=int, default=RESEARCH_BUDGET["reroute_iterations"],
                     help="iteracje po awarii")
    for key, text in (("alpha", "waga feromonu"), ("beta", "waga heurystyki 1/opóźnienie"),
                      ("rho", "parowanie feromonu na iterację, 0..1"),
                      ("q", "ilość feromonu zostawiana przez mrówkę")):
        aco.add_argument(f"--{key}", type=float, default=FINAL_CONFIG[key],
                         help=f"{text} (domyślnie {FINAL_CONFIG[key]:g})")
    return p


def build(args, error):
    graph = load_topology(args.topology)
    pairs = split_pairs(graph, N_TUNING_PAIRS, N_PAIRS)[1]
    if (args.source is None) != (args.target is None):
        error("podaj oba węzły albo żadnego")
    if args.source is not None:
        if args.pair is not None:
            error("podaj --pair albo węzły, nie oba")
        for node in (args.source, args.target):
            if node not in graph:
                error(f"w topologii {args.topology} nie ma węzła {node} (id od 0 do {len(graph) - 1})")
        pair = (args.source, args.target)
        index = pairs.index(pair) if pair in pairs else None
    else:
        index = 0 if args.pair is None else args.pair
        if not 0 <= index < len(pairs):
            error(f"numer pary od 0 do {len(pairs) - 1}")
        pair = pairs[index]
    if args.failures > 1 and args.failure != "edge":
        error("trzy kolejne awarie dotyczą łączy (jak w eksperymencie E)")
    config = {key: getattr(args, key) for key in ("alpha", "beta", "rho", "q")}
    budget = {"ants": args.ants, "iterations": args.iterations, "reroute_ants": args.reroute_ants,
              "reroute_iterations": args.reroute_iterations}
    return simulate(args.topology, graph, *pair, index, pairs, args.failure, args.failures, args.variant,
                    args.seed, config, budget)


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    sim = build(args, p.error)
    if args.screenshot is None:
        run(sim, args.size, args.speed, args.play, args.comparison)
        return
    phase, _, iteration = args.at.partition(":")
    screenshot(sim, args.screenshot, int(phase), int(iteration) if iteration else None, size=args.size,
               dijkstra=args.dijkstra, comparison=args.comparison)
    print(f"Zapisano {args.screenshot}")


if __name__ == "__main__":
    main()
