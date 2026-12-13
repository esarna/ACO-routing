import argparse
import os
import random
from pathlib import Path

import networkx as nx
import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import SEEDS, TOPOLOGIES
from src.metrics import OPTIMAL_RATIO, TIE_TOLERANCE, adaptation_iteration, cost_ratio, route_hops, time_metrics
from src.simulation import apply_failure, choose_failed_element, failure_candidates
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology

BASELINE = {
    "alpha": 1.0,
    "beta": 2.0,
    "rho": 0.1,
    "q": 100.0,
    "reroute_ants": 10,
}
VARIATIONS = {
    "alpha": [0.5, 2.0],
    "beta": [1.0, 4.0],
    "rho": [0.05, 0.3],
    "reroute_ants": [20, 40],
}
PRE_ANTS = 20
PRE_ITERATIONS = 50
REROUTE_ITERATIONS = 100
CHECKPOINTS = (10, 20, 50, 100)
FAILURE_SEED = 0
# awaria wybrana z trasy Dijkstry przed uruchomieniem ACO, wspólna dla wszystkich konfiguracji
FIXED_FAILURE_SOURCE = "dijkstra_fixed"
SCENARIO_FIELDS = ["topology", "scenario_id", "source", "target", "failure_kind", "failed_element",
                   "failure_source"]


def configurations():
    configs = [{"config": "baseline", "param": "baseline", "value": None, **BASELINE}]
    for param, values in VARIATIONS.items():
        for value in values:
            configs.append({"config": f"{param}={value}", "param": param, "value": value, **BASELINE, param: value})
    return configs


def scenario_id(topology, source, target, failure_kind, failed_element):
    element = "-".join(failed_element) if failure_kind == "edge" else failed_element
    return f"{topology}|{source}->{target}|{failure_kind}:{element}"


def choose_fixed_failure(graph, source, target, dijkstra_path, failure_kind, failure_seed):
    """Awaria niezależna od ACO: (element, wynik Dijkstry po awarii, odrzucone elementy).

    Kandydaci to elementy trasy Dijkstry przed awarią, uporządkowani deterministycznie przez
    choose_failed_element() bez trasy ACO. Element, którego usunięcie odcina cel, jest odrzucany i bierzemy
    następnego. Gdy każdy odcina cel, zwraca (None, None, odrzucone).

    Inaczej niż w symulatorze (src/simulation.py: run_scenario), gdzie awaria celowo trafia w trasę ACO:
    tu ta sama awaria musi obowiązywać wszystkie konfiguracje, żeby jedyną różnicą były parametry ACO.
    """
    rejected = []
    while True:
        element, _ = choose_failed_element(dijkstra_path, None, failure_kind, failure_seed, excluded=rejected)
        if element is None:
            return None, None, rejected
        dijkstra_after = dijkstra(apply_failure(graph, failure_kind, element), source, target)
        if dijkstra_after.path is not None:
            return element, dijkstra_after, rejected
        rejected.append(element)


def build_scenarios(graph, topology, n_pairs, failure_kinds=("edge", "node"), pairs=None):
    """Scenariusz = para, rodzaj awarii i konkretny uszkodzony element, ustalone przed uruchomieniem ACO.

    Każda konfiguracja (i każdy seed) dostaje dokładnie ten sam scenariusz. Pomijamy pary, w których nie ma
    czego uszkodzić albo każdy element trasy Dijkstry odcina cel.
    """
    if pairs is None:
        pairs = sample_pairs(graph, n_pairs, seed=0)
    scenarios = []
    counts = {kind: {"topology": topology, "failure_kind": kind, "attempted": 0,
                     "no_failure_element": 0, "disconnected": 0, "replaced_cut_element": 0, "kept": 0}
              for kind in failure_kinds}
    for pair_index, (source, target) in enumerate(pairs):
        dijkstra_before = dijkstra(graph, source, target)
        failure_seed = FAILURE_SEED + pair_index
        for failure_kind in failure_kinds:
            kind_counts = counts[failure_kind]
            kind_counts["attempted"] += 1
            if not failure_candidates(dijkstra_before.path, failure_kind):
                kind_counts["no_failure_element"] += 1
                continue
            element, dijkstra_after, rejected = choose_fixed_failure(
                graph, source, target, dijkstra_before.path, failure_kind, failure_seed)
            if element is None:
                kind_counts["disconnected"] += 1
                continue
            kind_counts["replaced_cut_element"] += bool(rejected)
            kind_counts["kept"] += 1
            scenarios.append({
                "topology": topology,
                "scenario_id": scenario_id(topology, source, target, failure_kind, element),
                "source": source,
                "target": target,
                "failure_kind": failure_kind,
                "failed_element": element,
                "failure_source": FIXED_FAILURE_SOURCE,
                "failure_seed": failure_seed,
                "rejected_elements": rejected,
                "dijkstra_path": dijkstra_before.path,
                "optimal_before": dijkstra_before.cost,
                "optimal_after": dijkstra_after.cost,
                "optimal_hops_after": route_hops(dijkstra_after.path),
                "dijkstra_time_after_ms": dijkstra_after.time,
            })

    scenario_ids = [scenario["scenario_id"] for scenario in scenarios]
    if len(scenario_ids) != len(set(scenario_ids)):
        raise ValueError(f"{topology}: scenario_id nie są unikalne")
    return scenarios, pd.DataFrame(counts.values())


def scenario_failure(graph, scenario):
    """Graf po zapisanej w scenariuszu awarii. Niczego nie wybiera: element jest już ustalony."""
    return apply_failure(graph, scenario["failure_kind"], scenario["failed_element"])


def run_configuration(graph, scenario, config, seed):
    source, target = scenario["source"], scenario["target"]
    aco = AntColonyRouteFinder(graph, alpha=config["alpha"], beta=config["beta"],
                               rho=config["rho"], q=config["q"], seed=seed)
    aco_before = aco.find_route(source, target, num_ants=PRE_ANTS, num_iterations=PRE_ITERATIONS)

    failed_graph = scenario_failure(graph, scenario)
    failure_hit_aco_route = aco_before.path is not None and not nx.is_path(failed_graph, aco_before.path)

    aco.rng = random.Random(1000 + seed)
    aco_after = aco.reroute(failed_graph, source, target,
                            num_ants=config["reroute_ants"], num_iterations=REROUTE_ITERATIONS)

    optimal_cost = scenario["optimal_after"]
    found = aco_after.path is not None
    iteration = adaptation_iteration(aco_after.history, optimal_cost)
    row = {
        **{field: scenario[field] for field in SCENARIO_FIELDS},
        "seed": seed,
        **config,
        "found_before": aco_before.path is not None,
        "cost_ratio_before": cost_ratio(aco_before.cost, scenario["optimal_before"]),
        "failure_hit_aco_route": failure_hit_aco_route,
        "found": found,
        "cost": aco_after.cost if found else None,
        "optimal_cost": optimal_cost,
        "cost_ratio": cost_ratio(aco_after.cost, optimal_cost),
        "route_hops": route_hops(aco_after.path),
        "adaptation_iteration": iteration,
        "adaptation_success": iteration is not None,
        **time_metrics(aco_after, optimal_cost),
        "dijkstra_time_ms": scenario["dijkstra_time_after_ms"],
    }
    for checkpoint in CHECKPOINTS:
        best_cost = aco_after.history[checkpoint - 1]["best_cost"]
        row[f"found_at_{checkpoint}"] = best_cost is not None
        row[f"cost_ratio_at_{checkpoint}"] = cost_ratio(best_cost, optimal_cost)
    return row


def summarize_configurations(raw):
    summary = []
    for (topology, config), group in raw.groupby(["topology", "config"], sort=False):
        adapted = group[group["adaptation_success"]]
        hit = group[group["failure_hit_aco_route"]]
        adapted_when_hit = hit[hit["adaptation_success"]]
        row = {
            "topology": topology,
            "config": config,
            "count": len(group),
            "found_rate": group["found"].mean(),
            "optimal_rate": (group["cost_ratio"] <= OPTIMAL_RATIO).mean(),
            "median_cost_ratio": group["cost_ratio"].median(),
            "adaptation_success_rate": group["adaptation_success"].mean(),
            "median_adaptation_iteration": adapted["adaptation_iteration"].median(),
            "median_stable_iteration": group["stable_iteration"].median(),
            "max_iterations": group["max_iterations"].max(),
            "median_time_ms": group["time_ms"].median(),
            "failure_hit_rate": group["failure_hit_aco_route"].mean(),
            "found_rate_when_hit": hit["found"].mean(),
            "median_cost_ratio_when_hit": hit["cost_ratio"].median(),
            "adaptation_success_rate_when_hit": hit["adaptation_success"].mean(),
            "median_adaptation_iteration_when_hit": adapted_when_hit["adaptation_iteration"].median(),
        }
        for checkpoint in CHECKPOINTS:
            row[f"found_rate_at_{checkpoint}"] = group[f"found_at_{checkpoint}"].mean()
            row[f"median_cost_ratio_at_{checkpoint}"] = group[f"cost_ratio_at_{checkpoint}"].median()
        row["found_rate_before"] = group["found_before"].mean()
        row["median_cost_ratio_before"] = group["cost_ratio_before"].median()
        summary.append(row)
    return pd.DataFrame(summary)


def compare_with_baseline(raw):
    key = ["topology", "scenario_id", "seed"]
    baseline = raw[raw["config"] == "baseline"][key + ["found", "cost_ratio"]]
    alternatives = raw[raw["config"] != "baseline"]

    comparison = []
    for (topology, config), group in alternatives.groupby(["topology", "config"], sort=False):
        paired = group[key + ["found", "cost_ratio"]].merge(
            baseline, on=key, suffixes=("_config", "_baseline"), validate="one_to_one")
        both = paired[paired["found_config"] & paired["found_baseline"]]
        delta = both["cost_ratio_baseline"] - both["cost_ratio_config"]
        comparison.append({
            "topology": topology,
            "config": config,
            "pairs": len(paired),
            "both_found": len(both),
            "config_only_found": (paired["found_config"] & ~paired["found_baseline"]).sum(),
            "baseline_only_found": (~paired["found_config"] & paired["found_baseline"]).sum(),
            "neither_found": (~paired["found_config"] & ~paired["found_baseline"]).sum(),
            "config_better": (delta > TIE_TOLERANCE).sum(),
            "baseline_better": (delta < -TIE_TOLERANCE).sum(),
            "tie": (delta.abs() <= TIE_TOLERANCE).sum(),
            "median_delta_cost_ratio": delta.median(),
        })
    return pd.DataFrame(comparison)


WITHIN = 1.05
# reroute_ants zmienia budżet mrówek po awarii, a strojenie porównuje konfiguracje przy stałym budżecie
OFAT_CANDIDATE_PARAMS = ("alpha", "beta", "rho")


def best_single_change(raw):
    """Reguła wyboru najlepszej pojedynczej zmiany OFAT. Zwraca (konfiguracja, tabela wyników).

    Reguła ustalona przed przeliczeniem Geant2010 i Deltacom po poprawce wyboru awarii:
    - kandydaci: zmiany alpha, beta albo rho względem bazowej (bez reroute_ants, bo to zmiana budżetu),
    - wynik konfiguracji: jak w rankingu strojenia, średnia z within_5 przed awarią i within_5 po awarii,
      najpierw w każdej topologii, potem średnia topologii (każda waży tyle samo); brak trasy = porażka,
    - przed awarią każdy przebieg (para, seed) liczy się raz, choć jest w wierszach obu rodzajów awarii,
    - remis rozstrzyga tak samo uśredniony odsetek tras optymalnych, potem kolejność w VARIATIONS.
    Wybrana zmiana jest najlepszą pojedynczą zmianą także wtedy, gdy nie jest lepsza od bazowej.
    """
    before = raw.drop_duplicates(["topology", "config", "source", "target", "seed"])
    phases = {
        "before": before.assign(within_5=before["cost_ratio_before"] <= WITHIN,
                                optimal=before["cost_ratio_before"] <= OPTIMAL_RATIO),
        "after": raw.assign(within_5=raw["cost_ratio"] <= WITHIN, optimal=raw["cost_ratio"] <= OPTIMAL_RATIO),
    }
    per_topology = pd.concat([frame.groupby(["config", "topology"])[["within_5", "optimal"]].mean()
                              .rename(columns=lambda c: f"{c}_{phase}") for phase, frame in phases.items()], axis=1)
    per_topology["score"] = (per_topology["within_5_before"] + per_topology["within_5_after"]) / 2
    per_topology["optimal_score"] = (per_topology["optimal_before"] + per_topology["optimal_after"]) / 2
    table = per_topology.groupby("config").mean()

    order = [config["config"] for config in configurations()]
    table = table.reindex([name for name in order if name in table.index])
    table["candidate"] = [name != "baseline" and name.split("=")[0] in OFAT_CANDIDATE_PARAMS for name in table.index]
    candidates = table[table["candidate"]]
    best = candidates.sort_values(["score", "optimal_score"], ascending=False, kind="stable").index[0]
    config = next(config for config in configurations() if config["config"] == best)
    return config, table.reset_index()


def run_experiment(topology, n_pairs, seeds, failure_kinds=("edge", "node")):
    graph = load_topology(topology)
    scenarios, counts = build_scenarios(graph, topology, n_pairs, failure_kinds)
    rows = [run_configuration(graph, scenario, config, seed)
            for config in configurations()
            for scenario in scenarios
            for seed in seeds]
    raw = pd.DataFrame(rows)
    return pd.DataFrame(scenarios), counts, raw, summarize_configurations(raw), compare_with_baseline(raw)


def save_atomic(frame, path):
    """Plik tymczasowy, potem zamiana: przerwany zapis nie zostawia połowy pliku pod właściwą nazwą."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    frame.to_csv(tmp, index=False)
    os.replace(tmp, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Zmiana jednego parametru ACO naraz (OFAT)")
    parser.add_argument("--topologies", nargs="+", choices=TOPOLOGIES, default=TOPOLOGIES,
                        help="tylko wybrane topologie (domyślnie wszystkie)")
    args = parser.parse_args()
    Path("results").mkdir(exist_ok=True)
    for topology in args.topologies:
        scenarios, counts, raw, summary, vs_baseline = run_experiment(topology, n_pairs=20, seeds=SEEDS)

        # raw na końcu: jego obecność oznacza, że cały komplet plików topologii jest zapisany
        save_atomic(pd.DataFrame(scenarios), f"results/aco_parameters_scenarios_{topology}.csv")
        save_atomic(counts, f"results/aco_parameters_counts_{topology}.csv")
        save_atomic(summary, f"results/aco_parameters_summary_{topology}.csv")
        save_atomic(vs_baseline, f"results/aco_parameters_vs_baseline_{topology}.csv")
        save_atomic(raw, f"results/aco_parameters_raw_{topology}.csv")

        with pd.option_context("display.width", 200, "display.max_columns", None, "display.precision", 3):
            print(f"== {topology} ==")
            print(counts.to_string(index=False))
            print()
            print(summary[["config", "count", "found_rate", "optimal_rate", "median_cost_ratio",
                           "found_rate_at_10", "median_cost_ratio_at_10", "median_time_ms"]].to_string(index=False))
            print()
            print(vs_baseline[["config", "both_found", "config_only_found", "baseline_only_found",
                               "config_better", "baseline_better", "tie", "median_delta_cost_ratio"]].to_string(index=False))
            print()
