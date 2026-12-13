"""Skalowalność: Dijkstra i nastrojone ACO na większych topologiach (Cogentco, Kdl).

    python -m src.experiments.aco_scaling
    python -m src.experiments.aco_scaling --resume
    python -m src.experiments.aco_scaling --quick             # zapis do results/quick/

Protokół jak w walidacji strojenia (aco_tuning.run_task): 30 par walidacyjnych, seedy 0-9, pojedyncza awaria
łącza i węzła z trasy Dijkstry (build_scenarios), warianty warm i cold, konfiguracja FINAL_CONFIG bez
ponownego strojenia. Dwa budżety: referencyjny (20x50 przed awarią, 10x50 po awarii) i zwiększony (40x100,
20x100). Jakość i czas liczone razem w jednym procesie.

Obie sieci mają węzły typu hyperedge (wspólne medium bez współrzędnych), które loader traktuje jak zwykłe
węzły. Kolumny *_hyperedge* pozwalają sprawdzić, czy wyniki zależą od tych węzłów.
"""
import argparse
import time
from pathlib import Path

import networkx as nx
import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import SEEDS
from src.experiments.aco_colony import improvements
from src.experiments.aco_multi_failure import FINAL_CONFIG, N_PAIRS, N_TUNING_PAIRS
from src.experiments.aco_parameters import FIXED_FAILURE_SOURCE, build_scenarios, scenario_failure
from src.experiments.aco_tuning import (CHECKPOINTS, CODE_FILES, OPTIMAL_RATIO, WITHIN, cached_topology, digest,
                                        dijkstra_time, result_fields, run_part, split_pairs, write_atomic)
from src.metrics import route_hops, time_metrics
from src.structures_and_data.topology import DATA_DIR

TOPOLOGIES = ("Cogentco", "Kdl")
BUDGETS = {"ref": ((20, 50), (10, 50)), "x4": ((40, 100), (20, 100))}
KEY = ["budget", "source", "target", "seed"]
MODULE = "src/experiments/aco_scaling.py"


def hyperedge_nodes(topology):
    raw = nx.read_graphml(DATA_DIR / f"{topology}.graphml")
    return frozenset(str(n) for n, d in raw.nodes(data=True) if d.get("hyperedge"))


def inner_hyperedges(path, hyper):
    """Węzły hyperedge wewnątrz trasy (bez źródła i celu)."""
    return None if path is None else sum(n in hyper for n in path[1:-1])


def run_fields(result, optimal_cost, ants, iterations, view, hyper, setup_ms=0.0):
    first = next((e["iteration"] + 1 for e in result.history if e["best_path"] is not None), None)
    fields = {"ants": ants, "iterations": iterations, "constructions": ants * iterations,
              "cost": result.cost if result.path is not None else None, "hops": route_hops(result.path),
              "route_valid": result.path is not None and nx.is_path(view, result.path),
              "aco_path_hyperedges": inner_hyperedges(result.path, hyper),
              "first_route_iteration": first, **result_fields(result, optimal_cost),
              **time_metrics(result, optimal_cost, setup_ms), "improvements": improvements(result.history, optimal_cost)}
    if iterations >= 100:
        at = result.history[99]["best_cost"]
        fields["within_5_at_100"] = at is not None and at <= WITHIN * optimal_cost
    return fields


def run_pair(task):
    """Jedna para: oba budżety, każdy seed, trasa przed awarią i każda awaria tej pary (warm i cold)."""
    topology, pair_index, source, target, scenarios, seeds = task
    graph = cached_topology(topology)
    hyper = hyperedge_nodes(topology)
    optimum = dijkstra(graph, source, target)
    common = {"topology": topology, "pair_index": pair_index, "source": source, "target": target,
              "endpoint_hyperedge": source in hyper or target in hyper}
    before_info = {"failure_kind": "none", "optimal_cost": optimum.cost, "optimal_hops": route_hops(optimum.path),
                   "optimal_path_hyperedges": inner_hyperedges(optimum.path, hyper),
                   "dijkstra_time_ms": dijkstra_time(graph, source, target)}
    failures = {}
    for scenario in scenarios:
        view = scenario_failure(graph, scenario)
        after = dijkstra(view, source, target)
        element = scenario["failed_element"]
        failures[scenario["scenario_id"]] = (view, {
            "failure_kind": scenario["failure_kind"], "scenario_id": scenario["scenario_id"],
            "failed_element": element, "failure_source": scenario["failure_source"],
            "failed_hyperedge": (element in hyper if scenario["failure_kind"] == "node"
                                 else any(n in hyper for n in element)),
            "optimal_cost": scenario["optimal_after"], "optimal_hops": scenario["optimal_hops_after"],
            "optimal_path_hyperedges": inner_hyperedges(after.path, hyper),
            "dijkstra_time_ms": dijkstra_time(view, source, target),
            "dijkstra_copy_time_ms": dijkstra_time(nx.Graph(view), source, target)})

    rows = []
    for budget, ((pre_ants, pre_iterations), (post_ants, post_iterations)) in BUDGETS.items():
        for seed in seeds:
            trained = AntColonyRouteFinder(graph, seed=seed, **FINAL_CONFIG)
            before = trained.find_route(source, target, pre_ants, pre_iterations)
            rows.append({**common, "budget": budget, "seed": seed, "phase": "before", **before_info,
                         **run_fields(before, optimum.cost, pre_ants, pre_iterations, graph, hyper)})
            for view, info in failures.values():
                after = {**common, "budget": budget, "seed": seed, **info,
                         "failure_hit_aco_route": before.path is not None and not nx.is_path(view, before.path)}
                warm = AntColonyRouteFinder(graph, seed=1000 + seed, **FINAL_CONFIG)
                warm.pheromones = dict(trained.pheromones)
                result = warm.reroute(view, source, target, post_ants, post_iterations)
                rows.append({**after, "phase": "after_warm",
                             **run_fields(result, info["optimal_cost"], post_ants, post_iterations, view, hyper)})
                # cold: utworzenie obiektu na grafie po awarii wlicza się do czasu
                start = time.perf_counter()
                cold = AntColonyRouteFinder(view, seed=1000 + seed, **FINAL_CONFIG)
                setup_ms = (time.perf_counter() - start) * 1000
                result = cold.find_route(source, target, post_ants, post_iterations)
                rows.append({**after, "phase": "after_cold",
                             **run_fields(result, info["optimal_cost"], post_ants, post_iterations, view, hyper,
                                          setup_ms)})
    return rows


def tasks_for(topology, pairs, seeds):
    scenarios, counts = build_scenarios(cached_topology(topology), topology, len(pairs), pairs=pairs)
    tasks = []
    for pair_index, (source, target) in enumerate(pairs):
        own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
        tasks.append((topology, pair_index, source, target, own, list(seeds)))
    return tasks, counts


def run_tasks(tasks, label):
    print(f"{label}: {len(tasks)} par, jeden proces", flush=True)
    rows = []
    for done, task in enumerate(tasks, start=1):
        rows.extend(run_pair(task))
        if done % max(len(tasks) // 5, 1) == 0:
            print(f"  {100 * done // len(tasks)}%", flush=True)
    return pd.DataFrame(rows)


def fingerprint(topology, pairs, seeds):
    return {
        "stage": "scaling", "topology": topology, "config": FINAL_CONFIG,
        "pairs": [list(pair) for pair in pairs], "seeds": list(seeds),
        "budgets": {name: [list(pre), list(post)] for name, (pre, post) in BUDGETS.items()},
        "checkpoints": list(CHECKPOINTS), "within": WITHIN, "optimal_ratio": OPTIMAL_RATIO,
        "failure": FIXED_FAILURE_SOURCE, "failure_kinds": ["edge", "node"],
        "code": digest([*CODE_FILES, "src/experiments/aco_colony.py", "src/experiments/aco_multi_failure.py",
                        MODULE]),
        "data": digest([f"{topology}.graphml"], root=DATA_DIR),
    }


def check_complete(frame, n_scenarios_by_pair, seeds):
    """Każda para, seed i budżet: jeden przebieg przed awarią oraz warm i cold dla każdego scenariusza."""
    per = frame.groupby(["source", "target", "seed", "budget"]).size()
    for (source, target), n in n_scenarios_by_pair.items():
        for seed in seeds:
            for budget in BUDGETS:
                got = per.get((source, target, seed, budget), 0)
                if got != 1 + 2 * n:
                    raise RuntimeError(f"{source}->{target} seed {seed} {budget}: {got} przebiegów, "
                                       f"oczekiwano {1 + 2 * n}")
    if not frame["route_valid"].eq(frame["found"]).all():
        raise RuntimeError("trasa ACO niezgodna z grafem")


def run_experiment(out, pairs_by_topology, seeds, resume=False):
    out = Path(out)
    parts = out / "aco_scaling_parts"
    parts.mkdir(parents=True, exist_ok=True)
    frames, counts = [], []
    for topology, pairs in pairs_by_topology.items():
        tasks, topology_counts = tasks_for(topology, pairs, seeds)
        counts.append(topology_counts)
        expected = {(budget, s, t, seed) for budget in BUDGETS for s, t in pairs for seed in seeds}
        frame = run_part(parts, topology, fingerprint(topology, pairs, seeds), expected, KEY, resume=resume,
                         compute=lambda t=tasks, lb=topology: run_tasks(t, f"Skalowalność, {lb}"))
        check_complete(frame, {(task[2], task[3]): len(task[4]) for task in tasks}, seeds)
        frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    counts = pd.concat(counts, ignore_index=True)
    write_atomic(out / "aco_scaling_raw.csv", lambda tmp: raw.to_csv(tmp, index=False))
    write_atomic(out / "aco_scaling_counts.csv", lambda tmp: counts.to_csv(tmp, index=False))
    print(f"Zapisano: {out}/aco_scaling_raw.csv, {out}/aco_scaling_counts.csv", flush=True)
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="4 pary, 2 seedy, zapis do results/quick/")
    parser.add_argument("--resume", action="store_true", help="pomija zgodne i kompletne części")
    parser.add_argument("--out", type=Path, default=None, help="katalog wyników (domyślnie results/)")
    parser.add_argument("--topologies", default=",".join(TOPOLOGIES))
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent.parent
    out = args.out or root / "results" / ("quick" if args.quick else "")
    pairs = {}
    for topology in args.topologies.split(","):
        validation = split_pairs(cached_topology(topology), N_TUNING_PAIRS, N_PAIRS)[1]
        pairs[topology] = validation[:4] if args.quick else validation
    run_experiment(out, pairs, SEEDS[:2] if args.quick else SEEDS, resume=args.resume)


if __name__ == "__main__":
    main()
