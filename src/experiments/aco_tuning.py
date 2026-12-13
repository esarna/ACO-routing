"""Strojenie ACO: siatka alpha x beta x rho x Q, a potem sprawdzenie wybranych konfiguracji na nowych parach.

    python -m src.experiments.aco_tuning --workers 2               # pełna siatka i walidacja
    python -m src.experiments.aco_tuning --workers 2 --resume      # wznowienie po przerwaniu
    python -m src.experiments.aco_tuning --quick                   # szybka próba, zapis do results/quick/

Wznawianie: każda część (siatka jednej topologii, walidacja jednej topologii, pomiar czasu jednej topologii)
trafia do <wyniki>/aco_tuning_parts/ jako CSV i manifest JSON. Manifest zawiera odcisk eksperymentu
(konfiguracje, pary, seedy, budżety, regułę awarii, sumy kontrolne kodu i danych), liczbę wierszy i sha256
pliku CSV. Z --resume część jest pomijana tylko wtedy, gdy manifest pasuje do bieżącego eksperymentu, a CSV
jest kompletny. Bez --resume wszystko liczy się od nowa. Pliki zapisujemy atomowo (plik tymczasowy, potem
zamiana), a manifest dopiero po CSV, więc przerwany zapis nie wygląda na gotową część.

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
import hashlib
import json
import os
import random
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
from src.experiments.aco_parameters import FIXED_FAILURE_SOURCE, best_single_change, build_scenarios, scenario_failure
from src.metrics import OPTIMAL_RATIO, adaptation_iteration, cost_ratio, route_hops, time_metrics
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import DATA_DIR, load_topology

GRID = {
    "alpha": [0.25, 0.5, 1.0, 2.0],
    "beta": [0.5, 1.0, 2.0],
    "rho": [0.05, 0.1, 0.3],
    "q": [0.01, 0.1, 1.0, 100.0],
}
QUICK_GRID = {"alpha": [0.5, 1.0], "beta": [1.0, 2.0], "rho": [0.1], "q": [0.01, 100.0]}
PARAMS = ["alpha", "beta", "rho", "q"]
BASELINE = {"alpha": 1.0, "beta": 2.0, "rho": 0.1, "q": 100.0}
# najlepszą pojedynczą zmianę wybiera best_single_change() z wyników aco_parameters.py (load_ofat_best)
OFAT_ROLE = "najlepsza zmiana OFAT"

PRE_ANTS, PRE_ITERATIONS = 20, 50
REROUTE_ANTS, REROUTE_ITERATIONS = 10, 50
CHECKPOINTS = (1, 2, 5, 10, 20, 50)
WITHIN = 1.05
PAIR = ["topology", "source", "target"]
RESULTS_FILES = ("grid", "ranking", "validation", "time")
# kod, od którego zależą wyniki strojenia; jego zmiana unieważnia zapisane części
CODE_FILES = ["src/algorithms/aco/aco.py", "src/algorithms/dijkstra/dijkstra.py", "src/config.py",
              "src/experiments/aco_parameters.py", "src/experiments/aco_tuning.py", "src/metrics.py",
              "src/simulation.py", "src/structures_and_data/pairs.py", "src/structures_and_data/result.py",
              "src/structures_and_data/topology.py"]
ROOT = Path(__file__).resolve().parent.parent.parent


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

    def collect(results):
        for done, task_rows in enumerate(results, start=1):
            rows.extend(task_rows)
            if done % max(len(tasks) // 10, 1) == 0:
                print(f"  {100 * done // len(tasks)}%", flush=True)

    if workers <= 1:
        collect(map(run_task, tasks))       # bez puli procesów: najmniej pamięci, ten sam wynik
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            collect(pool.map(run_task, tasks, chunksize=8))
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


def select_configurations(ranking, ofat_best):
    """Role w walidacji. ofat_best to wynik best_single_change() z aco_parameters.py (patrz load_ofat_best)."""
    best_aco = ranking[ranking["alpha"] > 0].iloc[0]
    best_control = ranking[ranking["alpha"] == 0].iloc[0]
    return {
        "bazowa": dict(BASELINE),
        OFAT_ROLE: {name: float(ofat_best[name]) for name in PARAMS},
        "nastrojone ACO": {name: float(best_aco[name]) for name in PARAMS},
        "bez feromonu": {name: float(best_control[name]) for name in PARAMS},
        "bez feromonu, to samo beta": {**BASELINE, "alpha": 0.0, "beta": float(best_aco["beta"])},
    }


def load_ofat_best(results, topologies=TOPOLOGIES, require_all=True):
    """Najlepsza pojedyncza zmiana OFAT według best_single_change(): (konfiguracja, nazwa, tabela wyników)."""
    paths = {topology: Path(results) / f"aco_parameters_raw_{topology}.csv" for topology in topologies}
    missing = [topology for topology, path in paths.items() if not path.exists()]
    if missing and (require_all or len(missing) == len(paths)):
        raise SystemExit(f"Brak wyników aco_parameters dla: {', '.join(missing)}. "
                         "Najpierw: python -m src.experiments.aco_parameters")
    if missing:
        print(f"UWAGA: OFAT wybrany bez topologii {', '.join(missing)} (tylko w trybie --quick)", flush=True)
    raw = pd.concat([pd.read_csv(path, dtype={"source": str, "target": str})
                     for topology, path in paths.items() if topology not in missing], ignore_index=True)
    config, table = best_single_change(raw)
    return {name: float(config[name]) for name in PARAMS}, config["config"], table


def dijkstra_time(graph, source, target):
    return statistics.median(dijkstra(graph, source, target).time for _ in range(5))


def measure_time(selected, pairs_by_topology, seeds):
    """Czasy ACO przed awarią łącza i po niej (warm), w jednym procesie.

    Protokół jak w walidacji (run_task): trening z seedem, po awarii losowanie od nowa z seedem 1000 + seed,
    na feromonach z treningu. Dzięki temu czas dotyczy tych samych przebiegów co jakość w walidacji
    (kolumny found, cost_ratio i within_5 pozwalają to sprawdzić). Awaria pochodzi ze scenariusza (stała dla
    wszystkich konfiguracji). W każdym wierszu jest też czas Dijkstry na tym samym grafie (dijkstra_time_ms,
    mediana z 5 powtórzeń).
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
                    common = {"topology": topology, "source": source, "target": target, "role": role,
                              "config": config_name(config), "seed": seed}
                    aco = AntColonyRouteFinder(graph, seed=seed, **config)
                    before = aco.find_route(source, target, PRE_ANTS, PRE_ITERATIONS)
                    rows.append({**common, "phase": "before", "dijkstra_time_ms": before_ms,
                                 **quality_fields(before, scenario["optimal_before"]),
                                 **time_metrics(before, scenario["optimal_before"])})

                    failed_graph = scenario_failure(graph, scenario)
                    aco.rng = random.Random(1000 + seed)
                    after = aco.reroute(failed_graph, source, target, REROUTE_ANTS, REROUTE_ITERATIONS)
                    rows.append({**common, "phase": "after_warm", "scenario_id": scenario["scenario_id"],
                                 "failed_element": scenario["failed_element"],
                                 "failure_source": scenario["failure_source"],
                                 "dijkstra_time_ms": dijkstra_time(failed_graph, source, target),
                                 **quality_fields(after, scenario["optimal_after"]),
                                 **time_metrics(after, scenario["optimal_after"])})
    return pd.DataFrame(rows)


def quality_fields(result, optimal_cost):
    fields = result_fields(result, optimal_cost)
    return {name: fields[name] for name in ("found", "cost_ratio", "within_5")}


# --- części, manifesty i wznawianie -------------------------------------------------------------

def digest(paths, root=ROOT):
    """sha256 plików z ujednoliconymi końcami linii (ten sam odcisk po checkoucie na Windows i Linux)."""
    sha = hashlib.sha256()
    for path in paths:
        sha.update(str(path).encode())
        sha.update((Path(root) / path).read_bytes().replace(b"\r\n", b"\n"))
    return sha.hexdigest()


def fingerprint(stage, topology, configs, pairs, seeds, with_cold=False):
    """Wszystko, od czego zależy wynik części. configs: lista [rola albo None, nazwa konfiguracji]."""
    return {
        "stage": stage, "topology": topology, "configs": [list(item) for item in configs],
        "pairs": [list(pair) for pair in pairs], "seeds": list(seeds), "with_cold": with_cold,
        "budget": {"pre_ants": PRE_ANTS, "pre_iterations": PRE_ITERATIONS,
                   "reroute_ants": REROUTE_ANTS, "reroute_iterations": REROUTE_ITERATIONS},
        "checkpoints": list(CHECKPOINTS), "within": WITHIN, "optimal_ratio": OPTIMAL_RATIO,
        "failure": FIXED_FAILURE_SOURCE,
        "code": digest(CODE_FILES),
        "data": digest([f"{topology}.graphml"], root=DATA_DIR),
    }


def write_atomic(path, write):
    """Zapis do pliku tymczasowego i zamiana: przerwany zapis nie zostawia połowy pliku pod właściwą nazwą."""
    tmp = path.with_name(path.name + ".tmp")
    write(tmp)
    os.replace(tmp, path)


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_part(path):
    return pd.read_csv(path, dtype={"source": str, "target": str})


def part_problem(frame, expected, key):
    """Opis problemu z kompletnością części albo None. expected: zbiór kluczy wierszy "before"."""
    before = frame[frame["phase"] == "before"]
    if set(before[key].itertuples(index=False, name=None)) != expected or before.duplicated(key).any():
        return "brakujące albo nadmiarowe przebiegi"
    if frame.duplicated([*key, "phase", "failure_kind"] if "failure_kind" in frame else [*key, "phase"]).any():
        return "zduplikowane wiersze"
    return None


def load_part(parts, name, fp, expected, key):
    """(tabela, None) dla kompletnej i zgodnej części albo (None, powód)."""
    csv, manifest = parts / f"{name}.csv", parts / f"{name}.json"
    if not csv.exists() or not manifest.exists():
        return None, "brak zapisanej części"
    try:
        meta = json.loads(manifest.read_text(encoding="utf-8"))
    except ValueError:
        return None, "uszkodzony manifest"
    if meta.get("fingerprint") != fp:
        return None, "część z innego eksperymentu (inne ustawienia, pary, seedy, kod albo dane)"
    if file_sha256(csv) != meta.get("sha256"):
        return None, "CSV nie zgadza się z manifestem"
    frame = read_part(csv)
    if len(frame) != meta.get("rows"):
        return None, "niekompletny CSV"
    problem = part_problem(frame, expected, key)
    return (None, problem) if problem else (frame, None)


def save_part(parts, name, fp, frame):
    csv, manifest = parts / f"{name}.csv", parts / f"{name}.json"
    manifest.unlink(missing_ok=True)        # stary manifest nie może opisywać nowego CSV
    write_atomic(csv, lambda tmp: frame.to_csv(tmp, index=False))
    meta = {"fingerprint": fp, "rows": len(frame), "sha256": file_sha256(csv)}
    write_atomic(manifest, lambda tmp: tmp.write_text(json.dumps(meta, indent=1), encoding="utf-8"))


def run_part(parts, name, fp, expected, key, compute, resume):
    """Część z dysku (z --resume, jeśli jest zgodna i kompletna) albo policzona i zapisana od nowa."""
    if resume:
        frame, reason = load_part(parts, name, fp, expected, key)
        if frame is not None:
            print(f"{name}: gotowe, pomijam", flush=True)
            return frame
        print(f"{name}: {reason}, liczę", flush=True)
    frame = compute()
    problem = part_problem(frame, expected, key)
    if problem:
        raise RuntimeError(f"{name}: {problem}")
    save_part(parts, name, fp, frame)
    # zawsze z pliku, żeby wynik z wznowieniem i bez niego powstawał z tych samych danych
    return read_part(parts / f"{name}.csv")


def expected_keys(names, pairs, seeds):
    return {(name, source, target, seed) for name in names for source, target in pairs for seed in seeds}


def run_tuning(out, grid, tuning_pairs, validation_pairs, tuning_seeds, validation_seeds, time_seeds,
               workers, resume, ofat_best):
    """Siatka, walidacja i pomiar czasu, każda topologia osobno jako część z manifestem."""
    out = Path(out)
    parts = out / "aco_tuning_parts"
    parts.mkdir(parents=True, exist_ok=True)
    configs = grid_configurations(grid)
    names = [config_name(config) for config in configs]

    frames = []
    for topology, pairs in tuning_pairs.items():
        fp = fingerprint("grid", topology, [[None, name] for name in names], pairs, tuning_seeds)
        frames.append(run_part(
            parts, f"grid_{topology}", fp, expected_keys(names, pairs, tuning_seeds),
            ["config", "source", "target", "seed"], resume=resume,
            compute=lambda t=topology, p=pairs: run_configurations(configs, {t: p}, tuning_seeds, workers, False,
                                                                     f"Siatka, {t}")))
    summary = summarize(pd.concat(frames, ignore_index=True))
    ranking = rank_configurations(summary)
    write_atomic(out / "aco_tuning_grid.csv", lambda tmp: summary.to_csv(tmp, index=False))
    write_atomic(out / "aco_tuning_ranking.csv", lambda tmp: ranking.to_csv(tmp, index=False))
    print(ranking.head(10).round(3).to_string(index=False), flush=True)

    selected = select_configurations(ranking, ofat_best)
    roles = [[role, config_name(config)] for role, config in selected.items()]
    unique = list({config_name(config): config for config in selected.values()}.values())
    unique_names = [config_name(config) for config in unique]
    frames = []
    for topology, pairs in validation_pairs.items():
        fp = fingerprint("validation", topology, roles, pairs, validation_seeds, with_cold=True)
        frames.append(run_part(
            parts, f"validation_{topology}", fp, expected_keys(unique_names, pairs, validation_seeds),
            ["config", "source", "target", "seed"], resume=resume,
            compute=lambda t=topology, p=pairs: run_configurations(unique, {t: p}, validation_seeds, workers, True,
                                                                     f"Walidacja, {t}")))
    # ta sama konfiguracja może pełnić dwie role (np. bazowa = nastrojona), więc role dołączamy na końcu
    validation = pd.DataFrame(roles, columns=["role", "config"]).merge(pd.concat(frames, ignore_index=True),
                                                                      on="config")
    write_atomic(out / "aco_tuning_validation.csv", lambda tmp: validation.to_csv(tmp, index=False))

    frames = []
    for topology, pairs in validation_pairs.items():
        scenarios, _ = build_scenarios(cached_topology(topology), topology, len(pairs), failure_kinds=("edge",),
                                       pairs=pairs)
        measured = [(s["source"], s["target"]) for s in scenarios]
        fp = fingerprint("time", topology, roles, pairs, time_seeds)

        def timed(p=pairs, t=topology):
            print(f"Pomiar czasu, {t} (jeden proces)...", flush=True)
            return measure_time(selected, {t: p}, time_seeds)

        frames.append(run_part(parts, f"time_{topology}", fp, expected_keys(list(selected), measured, time_seeds),
                               ["role", "source", "target", "seed"], resume=resume, compute=timed))
    times = pd.concat(frames, ignore_index=True)
    write_atomic(out / "aco_tuning_time.csv", lambda tmp: times.to_csv(tmp, index=False))
    print(f"Zapisano: {out}/aco_tuning_{{{','.join(RESULTS_FILES)}}}.csv", flush=True)
    return selected


def output_dir(quick):
    return Path("results/quick" if quick else "results")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Strojenie ACO: siatka, walidacja na nowych parach, pomiar czasu")
    parser.add_argument("--quick", action="store_true", help="mała siatka i mało par, zapis do results/quick/")
    parser.add_argument("--workers", type=int, default=1,
                        help="liczba procesów w siatce i walidacji (domyślnie 1: bez puli, najmniej pamięci)")
    parser.add_argument("--resume", action="store_true",
                        help="pomija części już zapisane w aco_tuning_parts/, jeśli są kompletne i zgodne")
    args = parser.parse_args(argv)

    grid = QUICK_GRID if args.quick else GRID
    n_tuning, n_validation = (4, 4) if args.quick else (20, 30)
    tuning_seeds = SEEDS[:2] if args.quick else SEEDS[:3]
    validation_seeds = SEEDS[:2] if args.quick else SEEDS
    out = output_dir(args.quick)
    out.mkdir(parents=True, exist_ok=True)

    # wyniki OFAT czytamy zawsze z pełnych wyników (tylko odczyt); --quick niczego w results/ nie zapisuje
    ofat_best, ofat_name, _ = load_ofat_best(Path("results"), require_all=not args.quick)
    print(f"Najlepsza pojedyncza zmiana OFAT: {ofat_name}", flush=True)

    tuning, validation = {}, {}
    for topology in TOPOLOGIES:
        tuning[topology], validation[topology] = split_pairs(cached_topology(topology), n_tuning, n_validation)
    run_tuning(out, grid, tuning, validation, tuning_seeds, validation_seeds, SEEDS[:3],
               args.workers, args.resume, ofat_best)


if __name__ == "__main__":
    main()
