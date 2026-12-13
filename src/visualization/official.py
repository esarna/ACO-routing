"""Powiązanie przebiegu demonstracji z oficjalnymi wynikami (results/*.csv). Nie zależy od pygame.

Przebieg jest oficjalny, gdy ma budżety badawcze, parę walidacyjną, seed 0-9 i tryb awarii z eksperymentu:
- jedna awaria łącza albo węzła z konfiguracją badaną w walidacji etapu C (nastrojona, bazowa, najlepsza
  zmiana OFAT, bez feromonu); czasy: nastrojona z results/aco_colony_time.csv (seedy 0-2, łącza i węzły,
  warm i cold), pozostałe z results/aco_tuning_time.csv (seedy 0-2, tylko łącza i warm),
- trzy awarie łączy z konfiguracją nastrojoną (etap E); czasy z results/aco_multi_failure_raw.csv.
Trasy każdej fazy porównujemy z CSV.
Czas animacji i czas tego przebiegu (krokowe wywołania, zapis ścieżek) nie są czasem obliczeń algorytmu.
"""
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src.config import SEEDS
from src.experiments.aco_multi_failure import FINAL_CONFIG
from src.visualization.frames import RESEARCH_BUDGET

ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS = ROOT / "results"


@dataclass
class PhaseTime:
    stable_ms: float | None    # do końca iteracji, w której ACO znalazło końcową trasę (ocena po fakcie)
    total_ms: float            # cały budżet iteracji
    dijkstra_ms: float


@dataclass
class Official:
    kind: str                  # "official" albo "demo"
    label: str                 # krótki opis do nagłówka
    reasons: list = field(default_factory=list)   # dlaczego demonstracja
    checked: bool | None = None                   # zgodność tras z CSV (None: brak pliku)
    times: list = field(default_factory=list)     # PhaseTime albo None dla każdej fazy
    time_source: str | None = None


def read(path):
    return pd.read_csv(path, dtype={"source": str, "target": str}) if path.exists() else None


CONFIG = ["alpha", "beta", "rho", "q"]


def validation_role(sim, results=RESULTS):
    """Rola konfiguracji w walidacji etapu C albo None."""
    if sim.config == FINAL_CONFIG:
        return "nastrojone ACO"
    validation = read(Path(results) / "aco_tuning_validation.csv")
    if validation is None:
        return None
    configs = validation.drop_duplicates("role")
    for _, row in configs.iterrows():
        if all(abs(float(row[k]) - sim.config[k]) < 1e-12 for k in CONFIG):
            return row["role"]
    return None


def demo_reasons(sim, results=RESULTS):
    reasons = []
    role = validation_role(sim, results) if sim.n_failures == 1 else (
        "nastrojone ACO" if sim.config == FINAL_CONFIG else None)
    if role is None:
        reasons.append("konfiguracja inna niż badawcza")
    if sim.budget != RESEARCH_BUDGET:
        reasons.append("budżet inny niż w eksperymentach")
    if sim.pair_index is None:
        reasons.append("para spoza walidacji")
    if sim.seed not in SEEDS:
        reasons.append(f"seed spoza 0-{SEEDS[-1]}")
    if sim.n_failures not in (1, 3):
        reasons.append("liczba awarii spoza eksperymentów")
    if sim.status == "no_failure":
        reasons.append("brak awarii możliwej bez odcięcia celu")
    return reasons


def phase_ratio(phase):
    final = phase.final
    return None if final.best_cost is None else final.best_cost / phase.optimum.cost


def same(ratio, row):
    if ratio is None:
        return not bool(row["found"])
    return bool(row["found"]) and abs(ratio - float(row["cost_ratio"])) <= 1e-9


def rows_for(frame, sim):
    return frame[(frame["topology"] == sim.topology) & (frame["source"] == sim.source)
                 & (frame["target"] == sim.target) & (frame["seed"] == sim.seed)]


def time_of(row):
    stable = row["time_ms"]
    return PhaseTime(None if pd.isna(stable) else float(stable), float(row["total_time_ms"]),
                     float(row["dijkstra_time_ms"]))


def single_failure(sim, results, role):
    """(zgodność z walidacją C, czasy z oficjalnego pomiaru)."""
    validation = read(results / "aco_tuning_validation.csv")
    checked = None
    if validation is not None:
        rows = rows_for(validation[validation["role"] == role], sim)
        wanted = [rows[rows["phase"] == "before"]]
        if len(sim.phases) > 1:
            wanted.append(rows[(rows["phase"] == f"after_{sim.variant}") & (rows["failure_kind"] == sim.failure_kind)])
        checked = all(len(w) == 1 and same(phase_ratio(p), w.iloc[0]) for w, p in zip(wanted, sim.phases))
    if role != "nastrojone ACO":
        return checked, *tuning_times(sim, results, role)
    times = read(results / "aco_colony_time.csv")
    if times is None:
        return checked, [None] * len(sim.phases), None
    rows = rows_for(times, sim)
    variants = ["pre20x50", "pre20x50|warm10x50" if sim.variant == "warm" else "cold10x50"]
    found = []
    for k, phase in enumerate(sim.phases):
        match = rows[(rows["variant"] == variants[min(k, 1)])
                     & ((rows["failure_kind"] == sim.failure_kind) if k else True)]
        found.append(time_of(match.iloc[0]) if len(match) == 1 and same(phase_ratio(phase), match.iloc[0]) else None)
    return checked, found, "aco_colony_time.csv" if any(found) else None


def tuning_times(sim, results, role):
    """Czasy innych konfiguracji walidacji: pomiar etapu C (łącza, przed awarią i warm)."""
    times = read(results / "aco_tuning_time.csv")
    found = [None] * len(sim.phases)
    if times is None:
        return found, None
    rows = rows_for(times[times["role"] == role], sim)
    for k, phase in enumerate(sim.phases):
        if k and (sim.variant != "warm" or sim.failure_kind != "edge"):
            continue
        match = rows[rows["phase"] == ("before" if k == 0 else "after_warm")]
        if len(match) == 1 and same(phase_ratio(phase), match.iloc[0]):
            found[k] = time_of(match.iloc[0])
    return found, "aco_tuning_time.csv" if any(found) else None


def sequence(sim, results):
    """(zgodność z etapem E, czasy z tego samego pliku: przebieg oficjalny liczony w jednym procesie)."""
    raw = read(results / "aco_multi_failure_raw.csv")
    if raw is None:
        return None, [None] * len(sim.phases), None
    rows = rows_for(raw, sim)
    checked, found = True, []
    for k, phase in enumerate(sim.phases):
        name = "before" if k == 0 else f"failure_{k}_{sim.variant}"
        match = rows[rows["phase"] == name]
        ok = len(match) == 1 and same(phase_ratio(phase), match.iloc[0])
        checked &= ok
        found.append(time_of(match.iloc[0]) if ok else None)
    return checked, found, "aco_multi_failure_raw.csv"


def describe(sim, results=RESULTS):
    reasons = demo_reasons(sim, results)
    if reasons:
        return Official("demo", "DEMONSTRACJA", reasons, times=[None] * len(sim.phases))
    if sim.n_failures == 1:
        role = validation_role(sim, results)
        checked, times, source = single_failure(sim, Path(results), role)
        label = "PRZEBIEG Z WALIDACJI (etap C)" + ("" if role == "nastrojone ACO" else f", konfiguracja: {role}")
    else:
        checked, times, source = sequence(sim, Path(results))
        label = "PRZEBIEG Z ETAPU E"
    if checked is False:
        # rozbieżność z CSV to błąd, nie demonstracja: nie ukrywamy jej
        return Official("demo", "NIEZGODNY Z CSV", ["trasa różni się od zapisanej w wynikach"],
                        checked=False, times=[None] * len(sim.phases))
    return Official("official", label, [], checked, times, source)
