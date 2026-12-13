"""Strojenie ACO: siatka alpha x beta x rho x Q, a potem sprawdzenie wybranych konfiguracji na nowych parach.

    python -m src.experiments.aco_tuning                 # pełna siatka i walidacja
    python -m src.experiments.aco_tuning --quick         # szybka próba, zapis do results/quick/

1. Siatka (pary strojące). W odróżnieniu od aco_parameters.py zmienia kilka parametrów naraz i obejmuje Q.
   alpha=0 to próba kontrolna: mrówki nie widzą feromonu, liczy się tylko heurystyka 1/waga. Jeśli ACO
   nie jest od niej lepsze, to feromon nie pomaga.
2. Walidacja (inne pary niż w siatce, więcej seedów): konfiguracja bazowa, najlepsza z aco_parameters.py,
   najlepsza z feromonem, najlepsza bez feromonu i bez feromonu z tym samym beta co najlepsza z feromonem
   (różnica między tymi dwiema to wpływ samego feromonu). Po awarii każda w wariancie warm i cold.
3. Czas do ustabilizowania trasy, przed awarią i po niej: osobny pomiar w jednym procesie. W siatce i walidacji czasu nie zapisujemy, bo równoległe
   procesy zakłócają pomiar.

Awaria jest ustalana raz na parę i rodzaj awarii (build_scenarios() z aco_parameters.py, element trasy
Dijkstry nieodcinający celu) i jest identyczna dla wszystkich konfiguracji, seedów oraz wariantów warm i cold.

Miara wyboru to within_5: odsetek WSZYSTKICH przebiegów z trasą najwyżej 5% droższą od optimum. Brak trasy
liczy się jako porażka. Mediana cost_ratio pomija takie przebiegi, więc sama faworyzuje konfiguracje,
które rzadko znajdują trasę.
"""
import argparse
import os
import statistics
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product
from pathlib import Path

import networkx as nx
import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import SEEDS, TOPOLOGIES
from src.experiments.aco_parameters import build_scenarios, scenario_failure
from src.metrics import OPTIMAL_RATIO, adaptation_iteration, cost_ratio, route_hops, time_metrics
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology

GRID = {
    "alpha": [0.25, 0.5, 1.0, 2.0],
    "beta": [0.5, 1.0, 2.0],
    "rho": [0.05, 0.1, 0.3],
    "q": [0.01, 0.1, 1.0, 100.0],
}
QUICK_GRID = {"alpha": [0.5, 1.0], "beta": [1.0, 2.0], "rho": [0.1], "q": [0.01, 100.0]}
PARAMS = ["alpha", "beta", "rho", "q"]
BASELINE = {"alpha": 1.0, "beta": 2.0, "rho": 0.1, "q": 100.0}
OFAT_BEST = {**BASELINE, "alpha": 0.5}      # najlepsza konfiguracja z aco_parameters.py

PRE_ANTS, PRE_ITERATIONS = 20, 50
REROUTE_ANTS, REROUTE_ITERATIONS = 10, 50
CHECKPOINTS = (1, 2, 5, 10, 20, 50)
WITHIN = 1.05
PAIR = ["topology", "source", "target"]


def config_name(config):
    return " ".join(f"{name}={config[name]:g}" for name in PARAMS)


def grid_configurations(grid):
    """Wszystkie kombinacje. Przy alpha=0 feromon nie ma znaczenia, więc rho i Q są tam stałe."""
    configs = [dict(zip(PARAMS, values)) for values in product(*(grid[name] for name in PARAMS))]
    controls = [{**BASELINE, "alpha": 0.0, "beta": beta} for beta in grid["beta"]]
    configs += controls
    if BASELINE not in configs:
        configs.append(dict(BASELINE))
    return configs


def split_pairs(graph, n_tuning, n_validation):
    """Pary strojące (te same co w aco_parameters.py) i walidacyjne, bez wspólnych par (także odwróconych)."""
    tuning = sample_pairs(graph, n_tuning, seed=0)
    used = {frozenset(pair) for pair in tuning}
    limit = len(graph) * (len(graph) - 1)
    candidates = sample_pairs(graph, min(limit, 2 * n_tuning + n_validation), seed=1)
    validation = [pair for pair in candidates if frozenset(pair) not in used][:n_validation]
    if len(validation) < n_validation:
        raise ValueError(f"Za mało par walidacyjnych: {len(validation)} z {n_validation}")
    return tuning, validation


def result_fields(result, optimal_cost):
    ratio = cost_ratio(result.cost, optimal_cost)
    fields = {
        "found": result.path is not None,
        "cost_ratio": ratio,
        "optimal": ratio is not None and ratio <= OPTIMAL_RATIO,
        "within_5": ratio is not None and ratio <= WITHIN,
        "adaptation_iteration": adaptation_iteration(result.history, optimal_cost, WITHIN),
        # numery iteracji, w odróżnieniu od czasów, nie zależą od obciążenia komputera
        **{name: value for name, value in time_metrics(result).items()
           if name in ("stable_iteration", "max_iterations")},
    }
    for checkpoint in CHECKPOINTS:
        if checkpoint <= len(result.history):
            at = cost_ratio(result.history[checkpoint - 1]["best_cost"], optimal_cost)
            fields[f"within_5_at_{checkpoint}"] = at is not None and at <= WITHIN
    return fields


@lru_cache(maxsize=None)
def cached_topology(topology):
    return load_topology(topology)


def run_task(task):
    """Jedna konfiguracja na jednej parze: trasa przed awarią raz na seed, potem każda awaria tej pary."""
    topology, source, target, scenarios, config, seeds, with_cold = task
    graph = cached_topology(topology)
    optimum = dijkstra(graph, source, target)
    common = {"topology": topology, "source": source, "target": target,
              "config": config_name(config), **config}
    rows = []
    for seed in seeds:
        trained = AntColonyRouteFinder(graph, seed=seed, **config)
        before = trained.find_route(source, target, num_ants=PRE_ANTS, num_iterations=PRE_ITERATIONS)
        rows.append({**common, "seed": seed, "phase": "before", "failure_kind": "none",
                     "optimal_hops": route_hops(optimum.path), **result_fields(before, optimum.cost)})

        for scenario in scenarios:
            # awaria ustalona w build_scenarios(), ta sama dla każdej konfiguracji, seeda oraz warm i cold
            failed_graph = scenario_failure(graph, scenario)
            after = {**common, "seed": seed, "failure_kind": scenario["failure_kind"],
                     "scenario_id": scenario["scenario_id"], "failed_element": scenario["failed_element"],
                     "failure_source": scenario["failure_source"],
                     "failure_hit_aco_route": before.path is not None and not nx.is_path(failed_graph, before.path),
                     "optimal_hops": scenario["optimal_hops_after"]}

            # kopia feromonów, żeby awaria łącza i węzła startowały z tego samego stanu
            warm = AntColonyRouteFinder(graph, seed=1000 + seed, **config)
            warm.pheromones = dict(trained.pheromones)
            result = warm.reroute(failed_graph, source, target, REROUTE_ANTS, REROUTE_ITERATIONS)
            rows.append({**after, "phase": "after_warm", **result_fields(result, scenario["optimal_after"])})

            if with_cold:
                cold = AntColonyRouteFinder(failed_graph, seed=1000 + seed, **config)
                result = cold.find_route(source, target, REROUTE_ANTS, REROUTE_ITERATIONS)
                rows.append({**after, "phase": "after_cold", **result_fields(result, scenario["optimal_after"])})
    return rows


def run_configurations(configs, pairs_by_topology, seeds, workers, with_cold, label):
    tasks = []
    for topology, pairs in pairs_by_topology.items():
        scenarios, _ = build_scenarios(cached_topology(topology), topology, len(pairs), pairs=pairs)
        for source, target in pairs:
            own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
            tasks += [(topology, source, target, own, config, seeds, with_cold) for config in configs]

    print(f"{label}: {len(configs)} konfiguracji, {len(tasks)} zadań, procesy: {workers}", flush=True)
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for done, task_rows in enumerate(pool.map(run_task, tasks, chunksize=8), start=1):
            rows += task_rows
            if done % max(len(tasks) // 10, 1) == 0:
                print(f"  {100 * done // len(tasks)}%", flush=True)
    return pd.DataFrame(rows)


def summarize(raw):
    """Wynik konfiguracji w każdej topologii i fazie."""
    return raw.groupby(["topology", "phase", "config", *PARAMS], as_index=False).agg(
        runs=("found", "size"),
        found_rate=("found", "mean"),
        within_5=("within_5", "mean"),
        optimal_rate=("optimal", "mean"),
        median_cost_ratio=("cost_ratio", "median"),
    )


def rank_configurations(summary):
    """Ranking: każda topologia i każda z faz (przed awarią, po awarii warm) waży tyle samo."""
    used = summary[summary["phase"].isin(["before", "after_warm"])]
    ranking = used.groupby(["config", *PARAMS], as_index=False)[["within_5", "optimal_rate", "found_rate"]].mean()
    return ranking.sort_values(["within_5", "optimal_rate"], ascending=False, kind="stable").reset_index(drop=True)


def select_configurations(ranking):
    best_aco = ranking[ranking["alpha"] > 0].iloc[0]
    best_control = ranking[ranking["alpha"] == 0].iloc[0]
    return {
        "bazowa": dict(BASELINE),
        "alpha=0.5 (OFAT)": dict(OFAT_BEST),
        "nastrojone ACO": {name: float(best_aco[name]) for name in PARAMS},
        "bez feromonu": {name: float(best_control[name]) for name in PARAMS},
        "bez feromonu, to samo beta": {**BASELINE, "alpha": 0.0, "beta": float(best_aco["beta"])},
    }


def dijkstra_time(graph, source, target):
    return statistics.median(dijkstra(graph, source, target).time for _ in range(5))


def measure_time(selected, pairs_by_topology, seeds):
    """Czasy ACO przed awarią łącza i po niej (warm), w jednym procesie.

    Awaria pochodzi ze scenariusza (stała dla wszystkich konfiguracji). W każdym wierszu jest też czas
    Dijkstry na tym samym grafie (dijkstra_time_ms, mediana z 5 powtórzeń).
    """
    rows = []
    for topology, pairs in pairs_by_topology.items():
        graph = cached_topology(topology)
        scenarios, _ = build_scenarios(graph, topology, len(pairs), failure_kinds=("edge",), pairs=pairs)
        for scenario in scenarios:
            source, target = scenario["source"], scenario["target"]
            before_ms = dijkstra_time(graph, source, target)
            for role, config in selected.items():
                for seed in seeds:
                    common = {"topology": topology, "source": source, "target": target, "role": role, "seed": seed}
                    aco = AntColonyRouteFinder(graph, seed=seed, **config)
                    before = aco.find_route(source, target, PRE_ANTS, PRE_ITERATIONS)
                    rows.append({**common, "phase": "before", "dijkstra_time_ms": before_ms,
                                 **time_metrics(before, scenario["optimal_before"])})

                    failed_graph = scenario_failure(graph, scenario)
                    after = aco.reroute(failed_graph, source, target, REROUTE_ANTS, REROUTE_ITERATIONS)
                    rows.append({**common, "phase": "after_warm", "scenario_id": scenario["scenario_id"],
                                 "failed_element": scenario["failed_element"],
                                 "failure_source": scenario["failure_source"],
                                 "dijkstra_time_ms": dijkstra_time(failed_graph, source, target),
                                 **time_metrics(after, scenario["optimal_after"])})
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Strojenie ACO: siatka, walidacja na nowych parach, pomiar czasu")
    parser.add_argument("--quick", action="store_true", help="mała siatka i mało par, zapis do results/quick/")
    parser.add_argument("--workers", type=int, default=max((os.cpu_count() or 2) - 2, 1))
    args = parser.parse_args()

    grid = QUICK_GRID if args.quick else GRID
    n_tuning, n_validation = (4, 4) if args.quick else (20, 30)
    tuning_seeds = SEEDS[:2] if args.quick else SEEDS[:3]
    validation_seeds = SEEDS[:2] if args.quick else SEEDS
    out = Path("results/quick" if args.quick else "results")
    out.mkdir(parents=True, exist_ok=True)

    tuning, validation = {}, {}
    for topology in TOPOLOGIES:
        tuning[topology], validation[topology] = split_pairs(cached_topology(topology), n_tuning, n_validation)

    grid_raw = run_configurations(grid_configurations(grid), tuning, tuning_seeds, args.workers, False, "Siatka")
    summary = summarize(grid_raw)
    ranking = rank_configurations(summary)
    summary.to_csv(out / "aco_tuning_grid.csv", index=False)
    ranking.to_csv(out / "aco_tuning_ranking.csv", index=False)
    print(ranking.head(10).round(3).to_string(index=False))

    selected = select_configurations(ranking)
    unique = list({config_name(config): config for config in selected.values()}.values())
    validation_raw = run_configurations(unique, validation, validation_seeds, args.workers, True, "Walidacja")
    # ta sama konfiguracja może pełnić dwie role (np. bazowa = nastrojona), więc role dołączamy na końcu
    roles = pd.DataFrame([{"role": role, "config": config_name(config)} for role, config in selected.items()])
    roles.merge(validation_raw, on="config").to_csv(out / "aco_tuning_validation.csv", index=False)

    print("Pomiar czasu (jeden proces)...", flush=True)
    measure_time(selected, validation, SEEDS[:3]).to_csv(out / "aco_tuning_time.csv", index=False)
    print(f"Zapisano: {out}/aco_tuning_{{grid,ranking,validation,time}}.csv")


if __name__ == "__main__":
    main()
