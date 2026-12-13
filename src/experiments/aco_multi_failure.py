"""Trzy kolejne, kumulujące się awarie łączy: Dijkstra oraz nastrojone ACO w wariantach warm i cold.

    python -m src.experiments.aco_multi_failure --workers 6            # pełny eksperyment
    python -m src.experiments.aco_multi_failure --workers 6 --resume   # wznowienie po przerwaniu
    python -m src.experiments.aco_multi_failure --quick                # szybka próba, zapis do results/quick/

Sekwencja (dla każdej pary): trasy przed awarią -> awaria 1 -> nowe trasy -> awaria 2 -> nowe trasy ->
awaria 3 -> nowe trasy. Uszkodzone łącza nie wracają: po awarii k graf nie ma łączy z awarii 1..k.

Wybór awarii nie zależy od ACO (ani od jego seeda): awaria k to łącze trasy Dijkstry na grafie po awariach
1..k-1, wybrane tą samą regułą co w aco_parameters.py i aco_tuning.py (choose_failed_element bez trasy ACO,
seed awarii = numer pary). Łącze, którego usunięcie odcina cel, jest odrzucane i bierzemy następne. Jeśli
każde łącze trasy odcina cel, sekwencja kończy się wcześniej (status "no_next_failure"). To warunek
eksperymentu: rozłączenia celu nie ma z założenia, więc wynik nie jest dowodem odporności na rozłączenie.
Awaria 1 jest tą samą awarią łącza co w walidacji strojenia (te same pary i seed awarii).

Warianty ACO (konfiguracja nastrojona w etapie D, zamrożona: FINAL_CONFIG):
- przed awarią: jeden trening na seed, wspólny dla warm i cold,
- warm: jeden obiekt ACO przez wszystkie fazy; reroute() usuwa feromon z uszkodzonych łączy, reszta
  feromonu przechodzi do kolejnej fazy (także ta zebrana po wcześniejszych awariach),
- cold: w każdej fazie nowy obiekt ACO na grafie po awariach, z feromonem początkowym.
Oba warianty mają w fazie k ten sam budżet (REROUTE_ANTS x REROUTE_ITERATIONS) i to samo losowanie
(Random(1000 * k + seed)). W fazie 1 to dokładnie protokół walidacji z aco_tuning.py. Żaden wariant nie
"trzyma" poprzedniej trasy z urzędu: oba zawsze szukają od nowa przez cały budżet. Osobno zapisujemy, czy
poprzednia trasa wariantu przetrwała awarię i czy mieściłaby się w 5% od nowego optimum, żeby odróżnić
pamięć feromonu od zwykłego przetrwania starej trasy.
"""
import argparse
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import SEEDS, TOPOLOGIES
from src.experiments.aco_parameters import FAILURE_SEED, save_atomic
from src.experiments.aco_tuning import (CHECKPOINTS, CODE_FILES, OPTIMAL_RATIO, PRE_ANTS, PRE_ITERATIONS,
                                        REROUTE_ANTS, REROUTE_ITERATIONS, WITHIN, cached_topology, config_name,
                                        digest, result_fields, run_part, split_pairs)
from src.metrics import cost_ratio, route_hops, time_metrics
from src.simulation import choose_failed_element, graph_after_failure
from src.structures_and_data.topology import DATA_DIR

FINAL_CONFIG = {"alpha": 0.5, "beta": 0.5, "rho": 0.1, "q": 0.01}   # etap D, 1. miejsce siatki
N_FAILURES = 3
N_TUNING_PAIRS, N_PAIRS = 20, 30                                      # pary walidacyjne ze strojenia
FAILURE_RULE = "dijkstra_sequence_edge"
KEY = ["source", "target", "seed"]
MODULE = "src/experiments/aco_multi_failure.py"


def edge_name(edge):
    return "-".join(edge)


def path_text(path):
    return None if path is None else ">".join(path)


def failure_sequence(graph, source, target, failure_seed, n_failures=N_FAILURES):
    """Fazy 0..n (0 = przed awarią) i status sekwencji. Zależy tylko od grafu, pary i seeda awarii.

    Każda faza: uszkodzone łącza do tej pory, nowe łącze, optimum Dijkstry na grafie po awariach i łącza
    odrzucone, bo odcinały cel.
    """
    optimum = dijkstra(graph, source, target)
    if optimum.path is None:
        raise ValueError(f"{source}->{target}: brak trasy przed awarią")
    phases = [{"phase": 0, "failed_edge": None, "failed_edges": (), "optimum": optimum, "rejected": ()}]
    failed = []
    for phase in range(1, n_failures + 1):
        rejected = []
        while True:
            element, _ = choose_failed_element(optimum.path, None, "edge", failure_seed, excluded=rejected)
            if element is None:
                return phases, "no_next_failure"
            after = dijkstra(graph_after_failure(graph, failed_edges=[*failed, element]), source, target)
            if after.path is not None:
                break
            rejected.append(element)
        failed.append(element)
        optimum = after
        phases.append({"phase": phase, "failed_edge": element, "failed_edges": tuple(failed),
                       "optimum": optimum, "rejected": tuple(rejected)})
    return phases, "complete"


def sequence_rows(topology, pair_index, source, target, phases, status, graph):
    rows = []
    for item in phases:
        view = graph_after_failure(graph, failed_edges=item["failed_edges"])
        optimum = item["optimum"]
        rows.append({
            "topology": topology, "sequence_id": f"{topology}|{source}->{target}", "pair_index": pair_index,
            "source": source, "target": target, "phase": item["phase"],
            "failed_edge": None if item["failed_edge"] is None else edge_name(item["failed_edge"]),
            "failed_edges": ";".join(edge_name(e) for e in item["failed_edges"]),
            "rejected_cut_edges": ";".join(edge_name(e) for e in item["rejected"]),
            "optimal_cost": optimum.cost, "optimal_hops": route_hops(optimum.path),
            "optimal_path": path_text(optimum.path),
            "dijkstra_time_ms": statistics.median(dijkstra(view, source, target).time for _ in range(5)),
            "disconnected": not nx.has_path(view, source, target),
            "failures_in_sequence": len(phases) - 1, "sequence_status": status,
        })
    return rows


def previous_route_fields(previous, view, optimal_cost):
    """Czy poprzednia trasa wariantu przetrwała tę awarię i ile kosztowałaby teraz względem optimum."""
    if previous is None:
        return {"previous_route_survived": False, "failure_hit_previous_route": False,
                "previous_route_cost_ratio": None, "previous_route_within_5": False}
    survived = nx.is_path(view, previous)
    ratio = None
    if survived:
        ratio = cost_ratio(nx.path_weight(view, previous, weight="weight"), optimal_cost)
    return {"previous_route_survived": survived, "failure_hit_previous_route": not survived,
            "previous_route_cost_ratio": ratio, "previous_route_within_5": ratio is not None and ratio <= WITHIN}


def run_fields(result, view, optimal_cost, setup_ms=0.0):
    return {
        **result_fields(result, optimal_cost),
        "cost": None if result.path is None else result.cost,
        "hops": route_hops(result.path), "path": path_text(result.path),
        "route_valid": result.path is not None and nx.is_path(view, result.path),
        **time_metrics(result, optimal_cost, setup_ms),
    }


def run_sequence(task):
    """Jedna para: sekwencja awarii (wspólna) i wszystkie seedy ACO."""
    topology, pair_index, source, target, seeds = task
    graph = cached_topology(topology)
    phases, status = failure_sequence(graph, source, target, FAILURE_SEED + pair_index)
    sequence = sequence_rows(topology, pair_index, source, target, phases, status, graph)
    views = [graph_after_failure(graph, failed_edges=item["failed_edges"]) for item in phases]
    common = {"topology": topology, "sequence_id": sequence[0]["sequence_id"], "pair_index": pair_index,
              "source": source, "target": target, "config": config_name(FINAL_CONFIG),
              "failures_in_sequence": len(phases) - 1, "sequence_status": status}

    def phase_fields(k):
        item = sequence[k]
        return {"failure_number": k, "failed_edge": item["failed_edge"], "failed_edges": item["failed_edges"],
                "optimal_cost": item["optimal_cost"], "optimal_hops": item["optimal_hops"],
                "dijkstra_time_ms": item["dijkstra_time_ms"], "disconnected": item["disconnected"]}

    rows = []
    for seed in seeds:
        trained = AntColonyRouteFinder(graph, seed=seed, **FINAL_CONFIG)
        before = trained.find_route(source, target, num_ants=PRE_ANTS, num_iterations=PRE_ITERATIONS)
        rows.append({**common, "seed": seed, "phase": "before", "variant": "before", **phase_fields(0),
                     **run_fields(before, graph, phases[0]["optimum"].cost)})

        # warm: kopia feromonów z treningu i dalej ten sam obiekt przez wszystkie awarie (jak w aco_tuning)
        warm = AntColonyRouteFinder(graph, seed=1000 + seed, **FINAL_CONFIG)
        warm.pheromones = dict(trained.pheromones)
        previous = {"warm": before.path, "cold": before.path}
        for k in range(1, len(phases)):
            view, optimal_cost = views[k], phases[k]["optimum"].cost
            warm.rng = random.Random(1000 * k + seed)
            hit = previous_route_fields(previous["warm"], view, optimal_cost)
            result = warm.reroute(view, source, target, REROUTE_ANTS, REROUTE_ITERATIONS)
            rows.append({**common, "seed": seed, "phase": f"failure_{k}_warm", "variant": "warm",
                         **phase_fields(k), **hit, **run_fields(result, view, optimal_cost)})
            previous["warm"] = result.path

            # cold: nowy obiekt (feromon początkowy dla grafu po awariach); jego utworzenie wlicza się do czasu
            hit = previous_route_fields(previous["cold"], view, optimal_cost)
            start = time.perf_counter()
            cold = AntColonyRouteFinder(view, seed=1000 * k + seed, **FINAL_CONFIG)
            setup_ms = (time.perf_counter() - start) * 1000
            result = cold.find_route(source, target, REROUTE_ANTS, REROUTE_ITERATIONS)
            rows.append({**common, "seed": seed, "phase": f"failure_{k}_cold", "variant": "cold",
                         **phase_fields(k), **hit, **run_fields(result, view, optimal_cost, setup_ms)})
            previous["cold"] = result.path
    return rows, sequence


def fingerprint(topology, pairs, seeds):
    return {
        "stage": "multi_failure", "topology": topology, "config": FINAL_CONFIG, "n_failures": N_FAILURES,
        "pairs": [list(pair) for pair in pairs], "seeds": list(seeds),
        "budget": {"pre_ants": PRE_ANTS, "pre_iterations": PRE_ITERATIONS,
                   "reroute_ants": REROUTE_ANTS, "reroute_iterations": REROUTE_ITERATIONS},
        "checkpoints": list(CHECKPOINTS), "within": WITHIN, "optimal_ratio": OPTIMAL_RATIO,
        "failure": FAILURE_RULE, "failure_seed": FAILURE_SEED,
        "code": digest([*CODE_FILES, MODULE]),
        "data": digest([f"{topology}.graphml"], root=DATA_DIR),
    }


def run_topology(topology, pairs, seeds, workers):
    tasks = [(topology, index, source, target, seeds) for index, (source, target) in enumerate(pairs)]
    print(f"Trzy awarie, {topology}: {len(tasks)} par, {len(seeds)} seedów, procesy: {workers}", flush=True)
    if workers <= 1:
        results = list(map(run_sequence, tasks))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run_sequence, tasks))
    raw = pd.DataFrame([row for rows, _ in results for row in rows])
    sequences = pd.DataFrame([row for _, sequence in results for row in sequence])
    return raw, sequences


def run_experiment(out, pairs_by_topology, seeds, workers=1, resume=False):
    """Wszystkie topologie; każda to część z manifestem w aco_multi_failure_parts/ (raw i sekwencje osobno)."""
    out = Path(out)
    parts = out / "aco_multi_failure_parts"
    parts.mkdir(parents=True, exist_ok=True)
    raws, sequences = [], []
    for topology, pairs in pairs_by_topology.items():
        fp = fingerprint(topology, pairs, seeds)
        expected = {(source, target, seed) for source, target in pairs for seed in seeds}
        computed = {}

        def compute_raw(t=topology, p=pairs):
            computed["raw"], computed["sequences"] = run_topology(t, p, seeds, workers)
            return computed["raw"]

        raws.append(run_part(parts, f"raw_{topology}", fp, expected, KEY, compute_raw, resume))
        # sekwencje są deterministyczne i tanie; liczone od nowa, jeśli część raw była wczytana z dysku
        frame = computed.get("sequences")
        if frame is None:
            frame = pd.DataFrame([row for index, (source, target) in enumerate(pairs)
                                  for row in sequence_rows(topology, index, source, target,
                                                           *failure_sequence(cached_topology(topology), source,
                                                                             target, FAILURE_SEED + index),
                                                           cached_topology(topology))])
        sequences.append(frame)
    raw = pd.concat(raws, ignore_index=True)
    sequences = pd.concat(sequences, ignore_index=True)
    check_consistency(raw, sequences)
    save_atomic(sequences, out / "aco_multi_failure_sequences.csv")
    save_atomic(raw, out / "aco_multi_failure_raw.csv")
    print(f"Zapisano: {out}/aco_multi_failure_{{raw,sequences}}.csv", flush=True)
    return raw, sequences


def check_consistency(raw, sequences):
    """Każdy przebieg ma tę samą sekwencję awarii i optimum co tabela sekwencji; trasy ACO są poprawne."""
    keys = ["topology", "source", "target"]
    merged = raw.merge(sequences.rename(columns={"phase": "failure_number"}), on=[*keys, "failure_number"],
                       suffixes=("", "_seq"), validate="many_to_one")
    if len(merged) != len(raw):
        raise RuntimeError("przebiegi bez fazy w tabeli sekwencji")
    if not merged["failed_edges"].fillna("").astype(str).equals(merged["failed_edges_seq"].fillna("").astype(str)):
        raise RuntimeError("niezgodne failed_edges między przebiegami a sekwencją")
    if not np.allclose(merged["optimal_cost"], merged["optimal_cost_seq"], rtol=1e-12):
        raise RuntimeError("niezgodne optimum między przebiegami a sekwencją")
    if not raw.loc[raw["found"], "route_valid"].all():
        raise RuntimeError("trasa ACO używa uszkodzonego łącza")


def check_final_config(results):
    """Zamrożona konfiguracja musi być 1. miejscem rankingu strojenia (etap D)."""
    path = Path(results) / "aco_tuning_ranking.csv"
    if not path.exists():
        return f"brak {path}, nie sprawdzono zgodności z rankingiem"
    first = pd.read_csv(path).iloc[0]
    if first["config"] != config_name(FINAL_CONFIG):
        raise SystemExit(f"FINAL_CONFIG ({config_name(FINAL_CONFIG)}) to nie 1. miejsce rankingu ({first['config']})")
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Trzy kolejne awarie łączy: Dijkstra, ACO warm i cold")
    parser.add_argument("--quick", action="store_true", help="4 pary i 2 seedy, zapis do results/quick/")
    parser.add_argument("--workers", type=int, default=1, help="liczba procesów (domyślnie 1)")
    parser.add_argument("--resume", action="store_true", help="pomija zapisane, kompletne i zgodne części")
    parser.add_argument("--out", help="katalog wyników (domyślnie results/ albo results/quick/)")
    args = parser.parse_args(argv)

    warning = check_final_config("results")
    if warning:
        print(f"Uwaga: {warning}", flush=True)
    n_pairs, seeds = (4, SEEDS[:2]) if args.quick else (N_PAIRS, SEEDS)
    out = Path(args.out or ("results/quick" if args.quick else "results"))
    out.mkdir(parents=True, exist_ok=True)
    pairs = {topology: split_pairs(cached_topology(topology), N_TUNING_PAIRS, N_PAIRS)[1][:n_pairs]
             for topology in TOPOLOGIES}
    run_experiment(out, pairs, seeds, args.workers, args.resume)


if __name__ == "__main__":
    main()
