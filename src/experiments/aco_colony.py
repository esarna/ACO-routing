"""Eksperyment uzupełniający: liczebność kolonii i podział budżetu (nastrojone ACO, zamrożona konfiguracja).

    python -m src.experiments.aco_colony --workers 6            # jakość (wiele procesów) i czas (jeden proces)
    python -m src.experiments.aco_colony --workers 6 --resume   # wznowienie po przerwaniu
    python -m src.experiments.aco_colony --quick                # szybka próba, zapis do results/quick/

Trzy pytania, jeden wspólny zestaw przebiegów (konfiguracja FINAL_CONFIG z etapu D, bez zmian):
1. Liczba mrówek PO awarii: 5, 10, 20, 40 mrówek x 50 iteracji; przed awarią zawsze 20 x 50.
2. Liczba mrówek PRZED awarią: 5, 10, 20, 40 mrówek x 50 iteracji; po awarii zawsze 10 x 50.
3. Podział stałego budżetu po awarii (500 prób konstrukcji trasy): 5x100, 10x50, 20x25, 50x10;
   przed awarią 20 x 50. Równa liczba prób nie oznacza równego czasu ani równej liczby przejść po
   krawędziach: mrówki mają różnie długie ścieżki, a parowanie liczy się raz na iterację.

Protokół jak w walidacji strojenia (aco_tuning.run_task): pary walidacyjne, seedy 0-9, te same scenariusze
pojedynczej awarii łącza i węzła (build_scenarios: element trasy Dijkstry, niezależny od ACO, bez awarii
odcinających cel). Przed awarią: AntColonyRouteFinder(graph, seed). Warm: nowy obiekt z seedem 1000 + seed
i kopią feromonów z treningu, potem reroute(). Cold: AntColonyRouteFinder(graf po awarii, seed=1000 + seed).
Wszystkie warianty mają ten sam scenariusz awarii. Przebieg przed awarią jest liczony raz na (liczebność,
seed) i wspólny dla wszystkich wariantów po awarii; cold nie zależy od fazy przed awarią, więc jest liczony
raz na budżet. Wariant 20x50 -> 10x50 to dokładnie walidacja etapu C (sprawdzane w check_reference()).

Kolumna improvements zapisuje każdą poprawę najlepszej trasy jako "iteracja:koszt/optimum", co pozwala
odtworzyć zbieżność względem iteracji i względem liczby prób konstrukcji trasy (iteracja x mrówki).

Czas: osobny przebieg w jednym procesie dla seedów 0-2 (jak pomiar czasu w etapie C), te same warianty,
awarie łączy i węzłów. Graf po awarii to nx.restricted_view (jak w etapach C-E): oba algorytmy działają na
nim wolniej niż na zwykłej kopii, dlatego zapisujemy też czas Dijkstry na kopii (dijkstra_copy_time_ms).
Warm: czas reroute() (z usunięciem feromonu uszkodzonych elementów), bez tworzenia obiektu, jak w etapie C.
Cold: czas utworzenia obiektu na grafie po awarii jest doliczany (jak w etapie E).
"""
import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import networkx as nx
import pandas as pd

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.config import SEEDS, TOPOLOGIES
from src.experiments.aco_multi_failure import FINAL_CONFIG, N_PAIRS, N_TUNING_PAIRS, check_final_config
from src.experiments.aco_parameters import FIXED_FAILURE_SOURCE, build_scenarios, scenario_failure
from src.experiments.aco_tuning import (CHECKPOINTS, CODE_FILES, OPTIMAL_RATIO, WITHIN, cached_topology, digest,
                                        dijkstra_time, result_fields, run_part, split_pairs, write_atomic)
from src.metrics import cost_ratio, route_hops, time_metrics
from src.structures_and_data.topology import DATA_DIR

PRE_ITERATIONS = 50
PRE_SIZES = (5, 10, 20, 40)                          # pytanie 2
REFERENCE_PRE, REFERENCE_POST = (20, 50), (10, 50)   # walidacja etapu C
ANTS_AFTER = ((5, 50), (10, 50), (20, 50), (40, 50))       # pytanie 1
FIXED_BUDGET = ((5, 100), (10, 50), (20, 25), (50, 10))    # pytanie 3: 500 prób
POST_BUDGETS = tuple(dict.fromkeys(ANTS_AFTER + FIXED_BUDGET))
# (mrówki przed awarią, budżet po awarii) dla warm; cold nie zależy od fazy przed awarią
WARM_RUNS = tuple([(REFERENCE_PRE[0], budget) for budget in POST_BUDGETS]
                  + [(ants, REFERENCE_POST) for ants in PRE_SIZES if ants != REFERENCE_PRE[0]])
TIME_SEEDS = (0, 1, 2)
KEY = ["variant", "source", "target", "seed"]
MODULE = "src/experiments/aco_colony.py"


def budget_name(ants, iterations):
    return f"{ants}x{iterations}"


def before_variant(pre_ants):
    return f"pre{budget_name(pre_ants, PRE_ITERATIONS)}"


def warm_variant(pre_ants, budget):
    return f"{before_variant(pre_ants)}|warm{budget_name(*budget)}"


def cold_variant(budget):
    return f"cold{budget_name(*budget)}"


def improvements(history, optimal_cost):
    """Każda poprawa najlepszej trasy: "iteracja:koszt/optimum" (iteracje od 1)."""
    items, last = [], None
    for entry in history:
        if entry["best_cost"] is not None and entry["best_cost"] != last:
            last = entry["best_cost"]
            items.append(f"{entry['iteration'] + 1}:{cost_ratio(last, optimal_cost):.12g}")
    return ";".join(items)


def run_fields(result, optimal_cost, ants, iterations, timed, setup_ms=0.0):
    first = next((entry["iteration"] + 1 for entry in result.history if entry["best_path"] is not None), None)
    fields = {"ants": ants, "iterations": iterations, "constructions": ants * iterations,
              "cost": result.cost if result.path is not None else None, "hops": route_hops(result.path),
              "first_route_iteration": first, **result_fields(result, optimal_cost),
              "improvements": improvements(result.history, optimal_cost)}
    if timed:
        fields.update(time_metrics(result, optimal_cost, setup_ms))
    return fields


def run_pair(task):
    """Wszystkie warianty jednej pary: przed awarią, warm i cold dla każdego scenariusza tej pary."""
    topology, pair_index, source, target, scenarios, seeds, timed = task
    graph = cached_topology(topology)
    optimum = dijkstra(graph, source, target)
    common = {"topology": topology, "pair_index": pair_index, "source": source, "target": target}
    clock = {}
    if timed:
        clock["dijkstra_time_ms"] = dijkstra_time(graph, source, target)
    failed = {s["scenario_id"]: scenario_failure(graph, s) for s in scenarios}
    failure_clock = {}
    if timed:
        for scenario in scenarios:
            view = failed[scenario["scenario_id"]]
            failure_clock[scenario["scenario_id"]] = {
                "dijkstra_time_ms": dijkstra_time(view, source, target),
                "dijkstra_copy_time_ms": dijkstra_time(nx.Graph(view), source, target)}

    rows = []
    for seed in seeds:
        trained = {}
        for pre_ants in PRE_SIZES:
            colony = AntColonyRouteFinder(graph, seed=seed, **FINAL_CONFIG)
            before = colony.find_route(source, target, pre_ants, PRE_ITERATIONS)
            trained[pre_ants] = (dict(colony.pheromones), before.path)
            rows.append({**common, "seed": seed, "variant": before_variant(pre_ants), "phase": "before",
                         "pre_ants": pre_ants, "failure_kind": "none", "optimal_cost": optimum.cost,
                         "optimal_hops": route_hops(optimum.path), **clock,
                         **run_fields(before, optimum.cost, pre_ants, PRE_ITERATIONS, timed)})

        for scenario in scenarios:
            view = failed[scenario["scenario_id"]]
            after = {**common, "seed": seed, "failure_kind": scenario["failure_kind"],
                     "scenario_id": scenario["scenario_id"], "failed_element": scenario["failed_element"],
                     "failure_source": scenario["failure_source"], "optimal_cost": scenario["optimal_after"],
                     "optimal_hops": scenario["optimal_hops_after"],
                     **failure_clock.get(scenario["scenario_id"], {})}
            for pre_ants, budget in WARM_RUNS:
                pheromones, before_path = trained[pre_ants]
                warm = AntColonyRouteFinder(graph, seed=1000 + seed, **FINAL_CONFIG)
                warm.pheromones = dict(pheromones)
                result = warm.reroute(view, source, target, *budget)
                rows.append({**after, "variant": warm_variant(pre_ants, budget), "phase": "after_warm",
                             "pre_ants": pre_ants,
                             "failure_hit_aco_route": before_path is not None and not nx.is_path(view, before_path),
                             **run_fields(result, scenario["optimal_after"], *budget, timed)})
            for budget in POST_BUDGETS:
                start = time.perf_counter()
                cold = AntColonyRouteFinder(view, seed=1000 + seed, **FINAL_CONFIG)
                setup_ms = (time.perf_counter() - start) * 1000
                result = cold.find_route(source, target, *budget)
                rows.append({**after, "variant": cold_variant(budget), "phase": "after_cold",
                             **run_fields(result, scenario["optimal_after"], *budget, timed, setup_ms)})
    return rows


def tasks_for(topology, pairs, seeds, timed):
    scenarios, counts = build_scenarios(cached_topology(topology), topology, len(pairs), pairs=pairs)
    tasks = []
    for pair_index, (source, target) in enumerate(pairs):
        own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
        tasks.append((topology, pair_index, source, target, own, list(seeds), timed))
    return tasks, counts


def run_tasks(tasks, workers, label):
    print(f"{label}: {len(tasks)} par, procesy: {workers}", flush=True)
    rows = []
    if workers <= 1:
        results = map(run_pair, tasks)
    else:
        pool = ProcessPoolExecutor(max_workers=workers)
        results = pool.map(run_pair, tasks)
    try:
        for done, task_rows in enumerate(results, start=1):
            rows.extend(task_rows)
            if done % max(len(tasks) // 5, 1) == 0:
                print(f"  {100 * done // len(tasks)}%", flush=True)
    finally:
        if workers > 1:
            pool.shutdown()
    return pd.DataFrame(rows)


def expected_before(pairs, seeds):
    return {(before_variant(ants), s, t, seed) for ants in PRE_SIZES for s, t in pairs for seed in seeds}


def fingerprint(stage, topology, pairs, seeds):
    return {
        "stage": stage, "topology": topology, "config": FINAL_CONFIG,
        "pairs": [list(pair) for pair in pairs], "seeds": list(seeds),
        "pre_iterations": PRE_ITERATIONS, "pre_sizes": list(PRE_SIZES),
        "warm_runs": [[ants, list(budget)] for ants, budget in WARM_RUNS],
        "cold_runs": [list(budget) for budget in POST_BUDGETS],
        "checkpoints": list(CHECKPOINTS), "within": WITHIN, "optimal_ratio": OPTIMAL_RATIO,
        "failure": FIXED_FAILURE_SOURCE, "failure_kinds": ["edge", "node"],
        "code": digest([*CODE_FILES, "src/experiments/aco_multi_failure.py", MODULE]),
        "data": digest([f"{topology}.graphml"], root=DATA_DIR),
    }


def check_complete(frame, n_scenarios_by_pair, seeds):
    """Każdy scenariusz każdej pary i seeda ma komplet wariantów warm i cold, bez duplikatów."""
    after = frame[frame["phase"] != "before"]
    if after.duplicated(["variant", "scenario_id", "seed"]).any():
        raise RuntimeError("zduplikowane przebiegi po awarii")
    per = after.groupby(["source", "target", "seed"]).size()
    variants = len(WARM_RUNS) + len(POST_BUDGETS)
    for (source, target), n in n_scenarios_by_pair.items():
        for seed in seeds:
            got = per.get((source, target, seed), 0)
            if got != n * variants:
                raise RuntimeError(f"{source}->{target} seed {seed}: {got} przebiegów po awarii, "
                                   f"oczekiwano {n * variants}")


def run_experiment(out, pairs_by_topology, seeds, time_seeds, workers=1, resume=False):
    out = Path(out)
    parts = out / "aco_colony_parts"
    parts.mkdir(parents=True, exist_ok=True)
    quality, timing = [], []
    for stage, stage_seeds, stage_workers, timed, frames in (
            ("quality", seeds, workers, False, quality), ("time", time_seeds, 1, True, timing)):
        for topology, pairs in pairs_by_topology.items():
            tasks, _ = tasks_for(topology, pairs, stage_seeds, timed)
            n_scenarios = {(task[2], task[3]): len(task[4]) for task in tasks}
            label = f"{'Jakość' if stage == 'quality' else 'Czas (jeden proces)'}, {topology}"
            frame = run_part(parts, f"{stage}_{topology}", fingerprint(stage, topology, pairs, stage_seeds),
                             expected_before(pairs, stage_seeds), KEY, resume=resume,
                             compute=lambda t=tasks, w=stage_workers, lb=label: run_tasks(t, w, lb))
            check_complete(frame, n_scenarios, stage_seeds)
            frames.append(frame)
    raw = pd.concat(quality, ignore_index=True)
    times = pd.concat(timing, ignore_index=True)
    write_atomic(out / "aco_colony_raw.csv", lambda tmp: raw.to_csv(tmp, index=False))
    write_atomic(out / "aco_colony_time.csv", lambda tmp: times.to_csv(tmp, index=False))
    print(f"Zapisano: {out}/aco_colony_raw.csv, {out}/aco_colony_time.csv", flush=True)
    return raw, times


QUALITY_FIELDS = ["found", "cost_ratio", "optimal", "within_5", "adaptation_iteration", "stable_iteration",
                  *[f"within_5_at_{c}" for c in CHECKPOINTS]]


def same_values(left, right, columns):
    """Liczba różnic w kolumnach (liczby porównywane z tolerancją, brak = brak)."""
    diff = 0
    for column in columns:
        a, b = left[column], right[column]
        numeric = all(pd.api.types.is_numeric_dtype(x) and not pd.api.types.is_bool_dtype(x) for x in (a, b))
        if not numeric:
            text = lambda x: x.astype(object).where(x.notna(), "").astype(str)  # noqa: E731
            diff += int((text(a) != text(b)).sum())
        else:
            a, b = a.astype(float), b.astype(float)
            both_nan = a.isna() & b.isna()
            diff += int((~both_nan & ~((a - b).abs() <= 1e-9 * b.abs().clip(lower=1))).sum())
    return diff


def check_reference(raw, validation):
    """Wariant 20x50 -> 10x50 musi być identyczny z walidacją etapu C (rola "nastrojone ACO")."""
    tuned = validation[validation["role"] == "nastrojone ACO"]
    report = {}
    mapping = {"before": before_variant(REFERENCE_PRE[0]),
               "after_warm": warm_variant(REFERENCE_PRE[0], REFERENCE_POST),
               "after_cold": cold_variant(REFERENCE_POST)}
    for phase, variant in mapping.items():
        ours = raw[raw["variant"] == variant]
        theirs = tuned[tuned["phase"] == phase]
        key = ["topology", "source", "target", "seed"] + ([] if phase == "before" else ["failure_kind"])
        merged = ours.merge(theirs, on=key, suffixes=("", "_c"), how="left", indicator=True)
        unmatched = int((merged["_merge"] != "both").sum())
        both = merged[merged["_merge"] == "both"]
        columns = [c for c in QUALITY_FIELDS if f"{c}_c" in both]
        report[phase] = {"rows": len(ours), "unmatched": unmatched,
                         "differences": same_values(both[columns], both[[f"{c}_c" for c in columns]]
                                                    .set_axis(columns, axis=1), columns)}
    return report


def check_time_rows(raw, times):
    """Przebiegi z pomiaru czasu muszą mieć te same trasy co te same przebiegi z części jakościowej."""
    key = ["topology", "variant", "source", "target", "seed", "phase", "failure_kind"]
    merged = times.merge(raw, on=key, suffixes=("", "_q"), how="left", indicator=True)
    columns = QUALITY_FIELDS + ["cost", "improvements"]
    return {"rows": len(times), "unmatched": int((merged["_merge"] != "both").sum()),
            "differences": same_values(merged[columns], merged[[f"{c}_q" for c in columns]].set_axis(columns, axis=1),
                                       columns)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="4 pary, 2 seedy, zapis do results/quick/")
    parser.add_argument("--workers", type=int, default=1, help="procesy dla części jakościowej (czas: zawsze 1)")
    parser.add_argument("--resume", action="store_true", help="pomija zgodne i kompletne części")
    parser.add_argument("--out", type=Path, default=None, help="katalog wyników (domyślnie results/)")
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parent.parent.parent
    out = args.out or root / "results" / ("quick" if args.quick else "")
    warning = check_final_config(root / "results")
    if warning:
        print(f"Uwaga: {warning}", flush=True)
    pairs = {}
    for topology in TOPOLOGIES:
        validation = split_pairs(cached_topology(topology), N_TUNING_PAIRS, N_PAIRS)[1]
        pairs[topology] = validation[:4] if args.quick else validation
    seeds = SEEDS[:2] if args.quick else SEEDS
    time_seeds = TIME_SEEDS[:1] if args.quick else TIME_SEEDS
    raw, times = run_experiment(out, pairs, seeds, time_seeds, workers=args.workers, resume=args.resume)
    reference = root / "results" / "aco_tuning_validation.csv"
    if reference.exists():
        validation = pd.read_csv(reference, dtype={"source": str, "target": str})
        print("Zgodność z walidacją etapu C:", check_reference(raw, validation), flush=True)
    print("Pomiar czasu a część jakościowa:", check_time_rows(raw, times), flush=True)


if __name__ == "__main__":
    main()
