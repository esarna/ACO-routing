"""Routing wielu przepływów po awarii: niezależne najkrótsze trasy (Dijkstra) a wspólny przydział tras przez ACO.

    python -m src.experiments.multiflow --out results/powtorka    # powtórzenie eksperymentu (jeden proces)
    python -m src.experiments.multiflow --quick --out results/quick
    python -m src.experiments.multiflow export                     # scenariusze i trasy do data/multiflow/

Awaria: najbardziej obciążone łącze routingu najkrótszymi trasami, którego usunięcie nie rozłącza żadnej
pary. Scenariusz bez takiego łącza jest zastępowany następnym. Oryginalne wyniki (results/multiflow_raw.csv)
zawierają też metody porównawcze usunięte z kodu; skrypt nie nadpisuje ich bez --overwrite.
"""
import argparse
import json
import random
import statistics
import time
from itertools import combinations
from pathlib import Path

import networkx as nx
import pandas as pd

from src.algorithms.dijkstra.dijkstra import dijkstra
from src.experiments.aco_tuning import cached_topology, digest, file_sha256, write_atomic
from src.multiflow.aco import AssignmentColony
from src.multiflow.methods import shortest
from src.multiflow.model import CAPACITY, K_PATHS, Flow, build_instance, without_edge

TOPOLOGIES = ("Geant2010", "Deltacom")
PROFILES = ("równomierny", "skupiony")
N_FLOWS = 20
SCENARIOS_PER_PROFILE = 10
SEEDS = range(5)
UNITS = (10, 100)
HUB_SHARE = 0.75
ANTS, ITERATIONS = 10, 50
CONSTRUCTIONS = ANTS * ITERATIONS

# Mnożniki ustalone w pilotażu (osobne scenariusze "pilot/..."): docelowa mediana optymalnego MLU przed awarią
# 50% / 90% / 130%. Optimum policzył wtedy MILP (SciPy/HiGHS); mediana na jednostkach wyniosła 2,655 (Geant2010)
# i 2,915 (Deltacom), mnożnik = cel / mediana. MILP nie jest już częścią kodu, a mnożniki są zamrożone.
MULTIPLIERS = {"Geant2010": {"niskie": 0.188, "bliskie": 0.339, "wysokie": 0.49},
               "Deltacom": {"niskie": 0.172, "bliskie": 0.309, "wysokie": 0.446}}
# Konfiguracja ACO zamrożona po pilotażu: najmniejsza średnia luka do optimum z 12 konfiguracji
# (alpha 0,5/1 x beta 0,5/1/2 x rho 0,1/0,3) na scenariuszach pilotażowych Geant2010
# (1,3% wobec 5,1% dla punktu wyjścia alpha=0,5, beta=0,5, rho=0,1).
ACO_CONFIG = {"alpha": 1.0, "beta": 2.0, "rho": 0.1}

CODE_FILES = ["src/multiflow/model.py", "src/multiflow/methods.py", "src/multiflow/aco.py",
              "src/experiments/multiflow.py", "src/algorithms/dijkstra/dijkstra.py",
              "src/structures_and_data/topology.py", "src/config.py"]
ROOT = Path(__file__).resolve().parent.parent.parent


def generate_flows(graph, profile, name, n=N_FLOWS):
    rng = random.Random(name)
    nodes = sorted(graph)
    hubs = rng.sample(nodes, 2) if profile == "skupiony" else []
    flows, seen = [], set()
    while len(flows) < n:
        if hubs and rng.random() < HUB_SHARE:
            hub = rng.choice(hubs)
            other = rng.choice([v for v in nodes if v != hub])
            source, target = (hub, other) if rng.random() < 0.5 else (other, hub)
        else:
            source, target = rng.sample(nodes, 2)
        if frozenset((source, target)) in seen:
            continue
        seen.add(frozenset((source, target)))
        flows.append(Flow(len(flows), source, target, rng.randint(*UNITS)))
    return flows


def scaled(flows, multiplier):
    return [Flow(f.id, f.source, f.target, max(1, round(f.demand * multiplier))) for f in flows]


def failure_edge(graph, flows):
    inst = build_instance(graph, flows, k=1)
    loads = shortest(inst).loads
    for load, edge in sorted(((-load, edge) for edge, load in zip(inst.edges, loads))):
        if load == 0:
            break
        damaged = without_edge(graph, edge)
        if all(nx.has_path(damaged, f.source, f.target) for f in flows):
            return edge
    return None


def scenarios(topology, prefix="", per_profile=SCENARIOS_PER_PROFILE):
    """[(nazwa, profil, przepływy w jednostkach, łącze awarii)] i liczba pominiętych."""
    graph = cached_topology(topology)
    out, skipped = [], 0
    for profile in PROFILES:
        k = 0
        while sum(1 for s in out if s[1] == profile) < per_profile:
            name = f"{prefix}{topology}/{profile}/{k}"
            k += 1
            flows = generate_flows(graph, profile, name)
            edge = failure_edge(graph, flows)
            if edge is None:
                skipped += 1
                continue
            out.append((name, profile, flows, edge))
    return out, skipped


def overlap(instance):
    """Średni Jaccard zbiorów łączy tras kandydackich tego samego przepływu."""
    values = []
    for cands in instance.candidates:
        for a, b in combinations(cands, 2):
            ea, eb = set(a.edges), set(b.edges)
            values.append(len(ea & eb) / len(ea | eb))
    return statistics.fmean(values) if values else float("nan")


def solution_fields(solution):
    return {"mlu": float(solution.mlu), "mlu_exact": str(solution.mlu), "overloaded_edges": solution.overloaded,
            "excess_mbps": solution.excess, "delay": solution.delay, "assigned_flows": len(solution.choice)}


def run_phase(graph, flows, aco_config, seeds, constructions=CONSTRUCTIONS, ants=ANTS):
    t0 = time.perf_counter()
    inst = build_instance(graph, flows, k=K_PATHS)
    candidate_ms = (time.perf_counter() - t0) * 1000
    if inst.disconnected:
        raise RuntimeError(f"przepływy bez trasy: {inst.disconnected}")
    t0 = time.perf_counter()
    for f in flows:
        dijkstra(graph, f.source, f.target)
    dijkstra_ms = (time.perf_counter() - t0) * 1000
    common = {"n_flows": len(flows), "disconnected_flows": len(inst.disconnected),
              "total_demand": sum(f.demand for f in flows), "candidate_time_ms": candidate_ms,
              "candidates_mean": statistics.fmean(len(c) for c in inst.candidates),
              "candidate_overlap": overlap(inst)}
    rows = []

    def add(method, seed, solution, opt_ms, total_ms, **extra):
        rows.append({**common, "method": method, "seed": seed, **solution_fields(solution),
                     "optimization_time_ms": opt_ms, "total_time_ms": total_ms, **extra})

    t0 = time.perf_counter()
    sp = shortest(inst)
    add("najkrótsze", -1, sp, (time.perf_counter() - t0) * 1000, dijkstra_ms, constructions=1)
    for seed in seeds:
        out = AssignmentColony(inst, **aco_config, ants=ants, iterations=constructions // ants, seed=seed).run()
        last = out["history"][-1]
        add("ACO", seed, out["solution"], out["time_ms"], candidate_ms + out["time_ms"],
            constructions=out["constructions"], best_construction=last[0], best_time_ms=last[1],
            history=json.dumps(out["history"]))
    return rows


def run_scenario(topology, scenario, level, multiplier, aco_config, seeds, **kwargs):
    graph = cached_topology(topology)
    name, profile, units, edge = scenario
    flows = scaled(units, multiplier)
    rows = []
    for phase, g in (("przed awarią", graph), ("po awarii", without_edge(graph, edge))):
        for row in run_phase(g, flows, aco_config, seeds, **kwargs):
            rows.append({"topology": topology, "scenario": name, "profile": profile, "level": level,
                         "multiplier": multiplier, "phase": phase, "failed_edge": "|".join(edge), **row})
    return rows


def export(out):
    """Scenariusze (dokładne zapotrzebowania), awarie i trasy kandydackie w postaci statycznych plików CSV."""
    out.mkdir(parents=True, exist_ok=True)
    flows_rows, cand_rows = [], []
    for topology in TOPOLOGIES:
        graph = cached_topology(topology)
        for name, profile, units, edge in scenarios(topology)[0]:
            for level, multiplier in MULTIPLIERS[topology].items():
                for f in scaled(units, multiplier):
                    flows_rows.append({"topology": topology, "scenario": name, "profile": profile, "level": level,
                                       "multiplier": multiplier, "flow": f.id, "source": f.source, "target": f.target,
                                       "units": units[f.id].demand, "demand_mbps": f.demand,
                                       "failed_edge": "|".join(edge)})
            for phase, g in (("przed awarią", graph), ("po awarii", without_edge(graph, edge))):
                inst = build_instance(g, units)
                for f, cands in zip(units, inst.candidates):
                    for rank, c in enumerate(cands):
                        cand_rows.append({"topology": topology, "scenario": name, "phase": phase, "flow": f.id,
                                          "rank": rank, "cost": c.cost, "path": "|".join(c.nodes)})
    pd.DataFrame(flows_rows).to_csv(out / "scenarios.csv", index=False)
    pd.DataFrame(cand_rows).to_csv(out / "candidates.csv", index=False)


def run_topology(topology, seeds, quick):
    found, skipped = scenarios(topology, per_profile=2 if quick else SCENARIOS_PER_PROFILE)
    rows = []
    for i, scenario in enumerate(found):
        t0 = time.perf_counter()
        for level, multiplier in MULTIPLIERS[topology].items():
            rows.extend(run_scenario(topology, scenario, level, multiplier, ACO_CONFIG, seeds))
        print(f"{topology} {i + 1}/{len(found)} {scenario[0]}: {time.perf_counter() - t0:.1f} s", flush=True)
    return pd.DataFrame(rows), skipped


def run_experiment(out, topologies=TOPOLOGIES, seeds=SEEDS, quick=False):
    parts = out / "multiflow_parts"
    parts.mkdir(parents=True, exist_ok=True)
    frames = []
    for topology in topologies:
        t0 = time.perf_counter()
        frame, skipped = run_topology(topology, seeds, quick)
        expected = (4 if quick else 2 * SCENARIOS_PER_PROFILE) * len(MULTIPLIERS[topology]) * 2 * (1 + len(seeds))
        if len(frame) != expected or (frame["assigned_flows"] != frame["n_flows"]).any():
            raise RuntimeError(f"niekompletny wynik: {len(frame)} wierszy zamiast {expected}")
        csv = parts / f"{topology}.csv"
        write_atomic(csv, lambda tmp, f=frame: f.to_csv(tmp, index=False))
        meta = {"topology": topology, "seeds": list(seeds), "aco": ACO_CONFIG, "budget": [ANTS, ITERATIONS],
                "levels": MULTIPLIERS[topology], "capacity": CAPACITY, "k": K_PATHS, "quick": quick,
                "code": digest(CODE_FILES), "rows": len(frame), "sha256": file_sha256(csv),
                "skipped_scenarios": skipped, "seconds": round(time.perf_counter() - t0, 1)}
        write_atomic(parts / f"{topology}.json",
                     lambda tmp, m=meta: tmp.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8"))
        frames.append(frame)
    raw = pd.concat(frames, ignore_index=True)
    write_atomic(out / "multiflow_raw.csv", lambda tmp: raw.to_csv(tmp, index=False))
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", nargs="?", choices=["experiment", "export"], default="experiment")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--overwrite", action="store_true", help="pozwala nadpisać results/multiflow_raw.csv")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--topologies", nargs="+", default=list(TOPOLOGIES))
    args = parser.parse_args(argv)
    if args.stage == "export":
        export(args.out or ROOT / "data" / "multiflow")
        return
    out = args.out or ROOT / "results" / ("quick" if args.quick else "")
    if (out / "multiflow_raw.csv").exists() and not args.overwrite:
        raise SystemExit(f"{out / 'multiflow_raw.csv'} już istnieje; podaj inny --out albo --overwrite")
    run_experiment(out, args.topologies, range(2) if args.quick else SEEDS, args.quick)


if __name__ == "__main__":
    main()
