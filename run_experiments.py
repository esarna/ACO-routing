"""Uruchamia eksperymenty po kolei, a na końcu analizę (wykresy i raport w results/analysis/).

    python run_experiments.py                       # wszystko
    python run_experiments.py --skip-existing       # tylko to, czego brakuje w results/, potem analiza
    python run_experiments.py --only tuning analysis
    python run_experiments.py --quick               # szybka próba strojenia, zapis do results/quick/
    python run_experiments.py --only tuning --workers 2 --resume   # wznowienie przerwanego strojenia
    python run_experiments.py --only multi_failure --workers 6     # trzy kolejne awarie (nastrojone ACO)
    python run_experiments.py --only colony --workers 6            # liczebność kolonii (nastrojone ACO)
    python run_experiments.py --only scaling                       # Cogentco i Kdl (jeden proces)
    python run_experiments.py --only multiflow_analysis            # wiele przepływów z zapisanych wyników
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

from src.config import TOPOLOGIES

# nazwa -> (moduł, pliki wynikowe, opis); {} to nazwa topologii
EXPERIMENTS = {
    "dijkstra": ("dijkstra_baseline", ["dijkstra_{}.csv", "dijkstra_failures_{}.csv"],
                 "Dijkstra: trasy i awarie łącza"),
    "aco": ("aco_baseline", ["aco_{}.csv", "aco_failures_{}.csv"], "ACO bazowe na tych samych parach"),
    "memory": ("aco_memory", ["aco_memory_raw_{}.csv"], "warm i cold po awarii"),
    "parameters": ("aco_parameters", ["aco_parameters_raw_{}.csv"], "zmiana jednego parametru naraz"),
    "tuning": ("aco_tuning", [f"aco_tuning_{name}.csv" for name in ("grid", "ranking", "validation", "time")],
               "siatka parametrów, walidacja na nowych parach, czas"),
    "multi_failure": ("aco_multi_failure", ["aco_multi_failure_raw.csv"],
                      "trzy kolejne awarie łączy: Dijkstra, ACO warm i cold"),
    "colony": ("aco_colony", ["aco_colony_raw.csv", "aco_colony_time.csv"],
               "liczebność kolonii przed i po awarii, podział stałego budżetu"),
    "scaling": ("aco_scaling", ["aco_scaling_raw.csv"], "większe topologie Cogentco i Kdl, dwa budżety"),
    "analysis": ("analysis", [], "wykresy i raport"),
    "multiflow": ("multiflow", ["multiflow_raw.csv"], "wiele przepływów: Dijkstra a ACO, MLU i przeciążenia po awarii"),
    "multiflow_analysis": ("multiflow_analysis", [], "wykresy i raport dla wielu przepływów"),
}


def is_done(patterns):
    files = {pattern.format(topology) for pattern in patterns for topology in TOPOLOGIES}
    return bool(files) and all((Path("results") / name).exists() for name in files)


def run_module(module, *args):
    start = time.perf_counter()
    print(f"\n=== {module} {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, "-m", f"src.experiments.{module}", *args], check=True)
    print(f"=== {module}: {(time.perf_counter() - start) / 60:.1f} min", flush=True)


def main():
    steps = "\n".join(f"  {name:<14} {description}" for name, (_, _, description) in EXPERIMENTS.items())
    parser = argparse.ArgumentParser(description="Uruchamia eksperymenty i analizę", epilog=f"kroki:\n{steps}",
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="+", choices=EXPERIMENTS, metavar="KROK", help="tylko wybrane kroki")
    parser.add_argument("--skip-existing", action="store_true",
                        help="pomija kroki, których wszystkie pliki już są (nie sprawdza, czy kod się zmienił)")
    parser.add_argument("--quick", action="store_true", help="tylko szybka próba strojenia z analizą")
    parser.add_argument("--workers", type=int, help="liczba procesów w krokach tuning, multi_failure i colony (domyślnie 1)")
    parser.add_argument("--resume", action="store_true",
                        help="kroki tuning, multi_failure, colony i scaling: pomija zapisane, kompletne i zgodne części")
    args = parser.parse_args()
    if args.quick and (args.only or args.skip_existing):
        parser.error("--quick nie łączy się z --only ani --skip-existing")

    workers = ["--workers", str(args.workers)] if args.workers else []
    workers += ["--resume"] if args.resume else []
    if args.quick:
        run_module("aco_tuning", "--quick", *workers)
        run_module("analysis", "--results", "results/quick")
        return

    for name, (module, patterns, _) in EXPERIMENTS.items():
        if args.only and name not in args.only:
            continue
        if args.skip_existing and is_done(patterns):
            print(f"Pomijam {name}: wyniki już są w results/")
            continue
        if name in ("tuning", "multi_failure", "colony"):
            run_module(module, *workers)
        else:
            run_module(module, *(["--resume"] if args.resume and name == "scaling" else []))


if __name__ == "__main__":
    main()
