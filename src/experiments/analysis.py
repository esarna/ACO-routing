"""Analiza wyników eksperymentów: wykresy PNG i raport z tabelami.

    python -m src.experiments.analysis                          # results/ -> results/analysis/
    python -m src.experiments.analysis --results results/quick

Niczego nie liczy od nowa, tylko czyta pliki CSV. Jeśli danego eksperymentu brakuje, pomija jego część.

within_5 to odsetek wszystkich przebiegów z trasą najwyżej 5% droższą od optimum (brak trasy = porażka).
Przedziały w nawiasach to 95% bootstrap po parach źródło-cel: seedy i awarie tej samej pary są zależne,
więc losujemy całe pary, a nie pojedyncze przebiegi.
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter

from src.config import TOPOLOGIES
from src.experiments.aco_tuning import OFAT_ROLE
from src.metrics import OPTIMAL_RATIO

WITHIN = 1.05
BLUE, ORANGE, AQUA, VIOLET, GRAY = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#8a8a8a"
PINK = "#d6409f"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e7"
SEQUENTIAL = LinearSegmentedColormap.from_list("blues", ["#eef5fd", "#257de0", "#0b3d78"])
TOPOLOGY_COLORS = dict(zip(TOPOLOGIES, (BLUE, ORANGE, AQUA)))
ROLE_COLORS = {"bazowa": GRAY, OFAT_ROLE: BLUE, "nastrojone ACO": ORANGE, "bez feromonu": AQUA,
               "bez feromonu, to samo beta": PINK}
ROLES = list(ROLE_COLORS)
ROLE_MARKERS = dict(zip(ROLES, "osD^v"))       # kształt, żeby konfiguracji nie rozróżniał sam kolor
PHASES = {"before": "przed awarią", "after_warm": "po awarii, warm", "after_cold": "po awarii, cold"}
FAILURES = {"edge": "łącze", "node": "węzeł"}
CLUSTER = ["source", "target"]

plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": 160, "font.size": 10, "axes.titlesize": 11,
    "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "lines.linewidth": 2,
})


# --- dane i statystyka -----------------------------------------------------------------------------

def bootstrap_mean(frame, column, n_boot=2000, seed=0):
    """Średnia i 95% przedział, losowanie całych par (kierunek pary nie ma znaczenia)."""
    pairs = frame[CLUSTER].astype(str).itertuples(index=False, name=None)
    key = np.array(["-".join(sorted(pair)) for pair in pairs])
    grouped = frame[column].astype(float).groupby(key).agg(["sum", "size"])
    sums, sizes = grouped["sum"].to_numpy(), grouped["size"].to_numpy()
    picks = np.random.default_rng(seed).integers(0, len(sums), size=(n_boot, len(sums)))
    means = sums[picks].sum(axis=1) / sizes[picks].sum(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return sums.sum() / sizes.sum(), low, high


def paired_difference(left, right, keys, column="within_5"):
    """Różnica left - right na tych samych przebiegach (średnia i przedział)."""
    paired = left[[*keys, column]].merge(right[[*keys, column]], on=keys, suffixes=("_l", "_r"),
                                         validate="one_to_one")
    paired["difference"] = paired[f"{column}_l"].astype(float) - paired[f"{column}_r"].astype(float)
    return bootstrap_mean(paired, "difference")


def pct(value):
    return "–" if pd.isna(value) else f"{100 * value:.1f}%"


def iteration(frame):
    """Mediana iteracji, w której znaleziono końcową trasę (tylko przebiegi z trasą)."""
    median = frame["stable_iteration"].median()
    return "–" if pd.isna(median) else f"{median:g}"


def points(values):
    mean, low, high = (100 * v for v in values)
    return f"{mean:+.1f} p.p. [{low:+.1f}; {high:+.1f}]"


def role_labels(raw):
    """Podpisy ról. Rola OFAT dostaje nazwę od zmiany, którą faktycznie wybrano (różnica względem bazowej)."""
    if "config" not in raw:
        return {role: role for role in ROLES}
    configs = raw.drop_duplicates("role").set_index("role")["config"]
    base, ofat = (dict(item.split("=") for item in configs[role].split()) for role in ("bazowa", OFAT_ROLE))
    change = ", ".join(f"{name}={value}" for name, value in ofat.items() if base.get(name) != value)
    return {role: f"OFAT: {change or 'bez zmian'}" if role == OFAT_ROLE else role for role in ROLES}


def md_table(rows):
    frame = pd.DataFrame(rows)
    lines = ["| " + " | ".join(frame.columns) + " |", "|" + "---|" * len(frame.columns)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in frame.itertuples(index=False, name=None)]
    return "\n".join(lines) + "\n"


class Report:
    def __init__(self, results, out):
        self.results, self.out = results, out
        self.lines = ["# Analiza eksperymentów ACO i Dijkstry\n", __doc__.split("\n\n")[-1].strip() + "\n"]
        self.missing = []

    def read(self, name):
        """Jeden plik albo None (i wpis na listę braków)."""
        path = self.results / name
        if not path.exists():
            self.missing.append(name)
            return None
        return pd.read_csv(path, dtype={"source": str, "target": str})

    def read_all(self, pattern):
        """Pliki wszystkich topologii złączone w jedną tabelę albo None, jeśli któregoś brakuje."""
        frames = [self.read(pattern.format(topology)) for topology in TOPOLOGIES]
        return None if any(frame is None for frame in frames) else pd.concat(frames, ignore_index=True)

    def add(self, *blocks):
        self.lines += blocks

    def save(self, fig, name, caption):
        fig.savefig(self.out / name, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        self.add(f"![{caption}]({name})\n")
        print(f"  {self.out / name}")


def panels(n, width=4.3, height=3.6, **kwargs):
    return plt.subplots(1, n, figsize=(width * n, height), layout="constrained", squeeze=False, **kwargs)


def finish(fig, title):
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold")


def percent_axis(axis):
    axis.set_major_formatter(PercentFormatter(1.0, decimals=0))


# --- 1. konfiguracja bazowa ------------------------------------------------------------------------

def baseline_section(report):
    aco = report.read_all("aco_{}.csv")
    failures = report.read_all("aco_failures_{}.csv")
    dijkstra = report.read_all("dijkstra_{}.csv")
    if aco is None or failures is None or dijkstra is None:
        return
    aco["within_5"] = aco["cost_ratio"] <= WITHIN
    after = failures[~failures["disconnected"]].copy()
    after["within_5"] = after["cost_ratio_vs_optimal"] <= WITHIN

    rows = []
    for topology in TOPOLOGIES:
        b, a = aco[aco["topology"] == topology], after[after["topology"] == topology]
        d = dijkstra[dijkstra["topology"] == topology]
        rows.append({
            "topologia": topology,
            "znaleziona trasa": pct(b["found"].mean()),
            "optimum": pct((b["cost_ratio"] <= OPTIMAL_RATIO).mean()),
            "within_5": pct(b["within_5"].mean()),
            "mediana kosztu / opt.": f"{b['cost_ratio'].median():.3f}",
            "within_5 po awarii": pct(a["within_5"].mean()),
            "awaria na wspólnym łączu": pct((a["failure_source"] == "common").mean()),
            "czas ACO / Dijkstra": f"{b['time_ms'].median() / d['time_ms'].median():.0f}×",
            "iteracja końcowej trasy, przed / po": f"{iteration(b)} / {iteration(a)}",
            "maks. iteracji, przed / po": f"{b['max_iterations'].max():g} / {a['max_iterations'].max():g}",
            "czas po awarii": f"{a['time_ms'].median() / a['dijkstra_time_ms'].median():.0f}×",
        })
    report.add("## 1. ACO bazowe a Dijkstra\n", md_table(rows),
               "Awaria trafia w łącze wspólne dla tras ACO i Dijkstry, a jeśli takiego nie ma, w łącze trasy ACO. "
               "Wiersze po awarii obejmują tylko przebiegi, w których ACO miało trasę przed awarią i cel jest "
               "osiągalny. Czas ACO to czas do ustabilizowania trasy, mediana z przebiegów, które znalazły trasę.\n")

    fig, axes = panels(2, width=5.6, sharey=True)
    for ax, frame, column, title in ((axes[0, 0], aco, "cost_ratio", "przed awarią"),
                                     (axes[0, 1], after, "cost_ratio_vs_optimal", "po awarii łącza")):
        for topology, color in TOPOLOGY_COLORS.items():
            values = frame.loc[frame["topology"] == topology, column]
            gaps = np.sort(100 * (values.dropna().to_numpy() - 1))
            # dzielimy przez wszystkie przebiegi, więc brak trasy obniża krzywą
            share = np.arange(1, len(gaps) + 1) / len(values)
            ax.step(np.append(gaps, 1e6), np.append(share, share[-1]), where="post", color=color, label=topology)
        ax.axvline(5, color=MUTED, linewidth=1, linestyle="--")
        ax.text(6.5, 0.03, "5%", color=MUTED)
        ax.set(xlim=(-1, 150), ylim=(0, 1.02), title=title, xlabel="o ile % trasa ACO jest droższa od optimum")
    percent_axis(axes[0, 0].yaxis)
    axes[0, 0].set_ylabel("odsetek przebiegów")
    axes[0, 1].legend(loc="lower right")
    finish(fig, "Jak daleko od optimum jest bazowe ACO")
    report.save(fig, "01_odleglosc_od_optimum.png", "Dystrybuanta różnicy kosztu")

    merged = aco.merge(dijkstra[["topology", *CLUSTER, "hops"]], on=["topology", *CLUSTER], suffixes=("", "_opt"))
    edges, labels = [0, 2, 4, 6, 9, 99], ["1–2", "3–4", "5–6", "7–9", "10+"]
    merged["bin"] = pd.cut(merged["hops_opt"], edges, labels=labels)
    fig, axes = panels(len(TOPOLOGIES), sharey=True)
    for ax, topology in zip(axes[0], TOPOLOGIES):
        groups = [(label, g) for label, g in merged[merged["topology"] == topology].groupby("bin", observed=True)]
        stats = [bootstrap_mean(g, "within_5") for _, g in groups]
        mean, low, high = np.array(stats).T
        ax.bar([label for label, _ in groups], mean, width=0.6, color=BLUE)
        ax.errorbar(range(len(groups)), mean, yerr=[mean - low, high - mean], fmt="none", ecolor=INK, elinewidth=1)
        for i, (_, g) in enumerate(groups):
            ax.text(i, 0.015, f"{g[CLUSTER].drop_duplicates().shape[0]} par", ha="center", fontsize=8, color="white")
        ax.set(title=topology, xlabel="liczba skoków trasy optymalnej", ylim=(0, 1.02))
        ax.grid(axis="x", visible=False)
    percent_axis(axes[0, 0].yaxis)
    axes[0, 0].set_ylabel("within_5")
    finish(fig, "Jakość bazowego ACO a długość trasy (przed awarią)")
    report.save(fig, "02_jakosc_a_dlugosc_trasy.png", "within_5 a liczba skoków")


# --- 2. warm vs cold -------------------------------------------------------------------------------

def memory_section(report):
    raw = report.read_all("aco_memory_raw_{}.csv")
    if raw is None:
        return
    raw = raw[~raw["disconnected"]].rename(columns={"adaptation_success": "within_5"})
    keys = ["topology", *CLUSTER, "seed", "failure_kind"]
    rows, labels, data = [], [], []
    for topology in TOPOLOGIES:
        for kind, kind_name in FAILURES.items():
            part = raw[(raw["topology"] == topology) & (raw["failure_kind"] == kind)]
            warm, cold = (part[part["algorithm"] == f"aco_{name}"] for name in ("warm", "cold"))
            labels.append(f"{topology}, {kind_name}")
            data.append((warm, cold))
            rows.append({
                "topologia": topology, "awaria": kind_name,
                "trasa warm / cold": f"{pct(warm['found'].mean())} / {pct(cold['found'].mean())}",
                "warm − cold (trasa)": points(paired_difference(warm, cold, keys, "found")),
                "within_5 warm / cold": f"{pct(warm['within_5'].mean())} / {pct(cold['within_5'].mean())}",
                "warm − cold (within_5)": points(paired_difference(warm, cold, keys)),
            })
    report.add("## 2. Pamięć feromonów: warm i cold (parametry bazowe)\n", md_table(rows))

    fig, axes = panels(2, width=5.6, sharey=True)
    y = np.arange(len(labels))[::-1]
    for ax, column, title in ((axes[0, 0], "found", "znaleziona trasa"), (axes[0, 1], "within_5", "within_5")):
        warm = [w[column].mean() for w, _ in data]
        cold = [c[column].mean() for _, c in data]
        ax.hlines(y, warm, cold, color=GRID, linewidth=3)
        ax.scatter(warm, y, s=60, color=ORANGE, label="warm (stare feromony)", zorder=3)
        ax.scatter(cold, y, s=60, color=BLUE, label="cold (od zera)", zorder=3)
        ax.set(xlim=(0, 1.02), title=title)
        ax.set_yticks(y, labels)
        percent_axis(ax.xaxis)
    axes[0, 0].legend(loc="lower left")
    finish(fig, "Czy stare feromony pomagają po awarii trasy ACO?")
    report.save(fig, "03_warm_vs_cold.png", "Warm i cold")


# --- 3. parametry pojedynczo -----------------------------------------------------------------------

def parameters_section(report):
    raw = report.read_all("aco_parameters_raw_{}.csv")
    if raw is None:
        return
    raw = raw.rename(columns={"adaptation_success": "within_5"})
    keys = ["scenario_id", *CLUSTER, "seed"]
    configs = [c for c in raw["config"].unique() if c != "baseline"]
    rows = []
    fig, axes = panels(len(TOPOLOGIES), height=4.2, sharey=True, sharex=True)
    y = np.arange(len(configs))[::-1]
    for ax, topology in zip(axes[0], TOPOLOGIES):
        part = raw[raw["topology"] == topology]
        base = part[part["config"] == "baseline"]
        stats = []
        rows.append({"topologia": topology, "konfiguracja": "baseline", "trasa": pct(base["found"].mean()),
                     "within_5": pct(base["within_5"].mean()), "różnica within_5": "–",
                     "iteracja końcowej trasy": iteration(base), "maks. iteracji": f"{base['max_iterations'].max():g}",
                     "czas do stabilizacji [ms]": f"{base['time_ms'].median():.0f}"})
        for config in configs:
            group = part[part["config"] == config]
            stats.append(paired_difference(group, base, keys))
            rows.append({"topologia": topology, "konfiguracja": config, "trasa": pct(group["found"].mean()),
                         "within_5": pct(group["within_5"].mean()), "różnica within_5": points(stats[-1]),
                         "iteracja końcowej trasy": iteration(group),
                         "maks. iteracji": f"{group['max_iterations'].max():g}",
                         "czas do stabilizacji [ms]": f"{group['time_ms'].median():.0f}"})
        mean, low, high = 100 * np.array(stats).T
        ax.axvline(0, color=MUTED, linewidth=1)
        ax.errorbar(mean, y, xerr=[mean - low, high - mean], fmt="o", color=BLUE, markersize=7, elinewidth=1.5)
        ax.set(title=f"{topology} (bazowo {pct(base['within_5'].mean())})", xlabel="zmiana within_5 [p.p.]")
        ax.set_yticks(y, configs)
    finish(fig, "Zmiana jednego parametru względem konfiguracji bazowej (po awarii)")
    report.add("## 3. Zmiana jednego parametru naraz (po awarii)\n", md_table(rows))
    report.save(fig, "04_parametry_pojedynczo.png", "Efekt pojedynczych parametrów")


# --- 4. siatka -------------------------------------------------------------------------------------

def heatmap(ax, frame, row, column):
    table = frame.pivot_table(index=row, columns=column, values="within_5", aggfunc="mean").sort_index(ascending=False)
    ax.imshow(table, cmap=SEQUENTIAL, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(table.shape[1]), [f"{v:g}" for v in table.columns])
    ax.set_yticks(range(table.shape[0]), [f"{v:g}" for v in table.index])
    ax.set(xlabel=column, ylabel=row)
    ax.grid(False)
    for (i, j), value in np.ndenumerate(table.to_numpy()):
        ax.text(j, i, f"{100 * value:.0f}%", ha="center", va="center", color="white" if value > 0.45 else INK)


def grid_section(report):
    summary = report.read("aco_tuning_grid.csv")
    ranking = report.read("aco_tuning_ranking.csv")
    if summary is None or ranking is None:
        return
    params = ["alpha", "beta", "rho", "q"]
    used = summary[summary["phase"].isin(["before", "after_warm"])]
    per_topology = used.groupby(["topology", "config", *params], as_index=False)[["within_5", "found_rate"]].mean()
    report.add("## 4. Siatka parametrów (pary strojące)\n",
               "Każda wartość to średnia z faz: przed awarią i po awarii (warm). `alpha=0` to mrówki bez "
               "feromonu. Wyniki z siatki są zawyżone przez sam wybór najlepszych, uczciwa ocena jest w punkcie 5.\n")
    top = ranking.head(10)
    report.add("### Najlepsze konfiguracje\n", md_table([
        {"miejsce": i + 1, "konfiguracja": r.config, "within_5": pct(r.within_5), "optimum": pct(r.optimal_rate),
         "trasa": pct(r.found_rate)} for i, r in enumerate(top.itertuples())]))

    rows = []
    for topology in TOPOLOGIES:
        part = per_topology[per_topology["topology"] == topology].sort_values("within_5", ascending=False)
        aco, control = part[part["alpha"] > 0].iloc[0], part[part["alpha"] == 0].iloc[0]
        rows.append({"topologia": topology, "najlepsze z feromonem": aco["config"], "within_5": pct(aco["within_5"]),
                     "najlepsze bez feromonu": f"beta={control['beta']:g}", "within_5 ": pct(control["within_5"])})
    report.add("### Najlepsza konfiguracja w każdej topologii\n", md_table(rows))

    with_pheromone = per_topology[per_topology["alpha"] > 0]
    rows = []
    for param in params:
        for value, group in with_pheromone.groupby(param):
            row = {"parametr": param, "wartość": f"{value:g}"}
            row.update({t: pct(group.loc[group["topology"] == t, "within_5"].mean()) for t in TOPOLOGIES})
            rows.append(row)
    report.add("### Średni wpływ każdego parametru (uśredniony po pozostałych, alpha > 0)\n", md_table(rows))

    pairs = [("alpha", "q"), ("alpha", "beta"), ("q", "rho")]
    fig, axes = plt.subplots(len(pairs), len(TOPOLOGIES), figsize=(12, 9.6), layout="constrained")
    for line, (row, column) in zip(axes, pairs):
        for ax, topology in zip(line, TOPOLOGIES):
            heatmap(ax, with_pheromone[with_pheromone["topology"] == topology], row, column)
            ax.set_title(topology)
    finish(fig, "within_5 dla par parametrów (średnia po pozostałych, alpha > 0)")
    report.save(fig, "05_siatka_interakcje.png", "Interakcje parametrów")


# --- 5. walidacja ----------------------------------------------------------------------------------

def validation_section(report):
    raw = report.read("aco_tuning_validation.csv")
    if raw is None:
        return
    if set(raw["role"]) != set(ROLES):
        report.missing.append("aco_tuning_validation.csv w nowym formacie (uruchom krok tuning)")
        return
    keys = [*CLUSTER, "seed", "failure_kind"]
    configs = raw.drop_duplicates("role").set_index("role")["config"]
    labels = role_labels(raw)
    report.add("## 5. Walidacja na nowych parach\n",
               md_table([{"rola": labels[role], "konfiguracja": configs[role]} for role in ROLES]))

    rows, differences, memory = [], [], []
    fig, axes = panels(len(TOPOLOGIES), height=4.4, sharey=True)
    offsets = dict(zip(PHASES, (0.22, 0.0, -0.22)))
    phase_colors = dict(zip(PHASES, (AQUA, ORANGE, BLUE)))
    y = {role: len(ROLES) - 1 - i for i, role in enumerate(ROLES)}
    for ax, topology in zip(axes[0], TOPOLOGIES):
        part = raw[raw["topology"] == topology]
        groups = {key: group for key, group in part.groupby(["role", "phase"])}
        for role in ROLES:
            row = {"topologia": topology, "rola": labels[role]}
            for phase, name in PHASES.items():
                group = groups[role, phase]
                mean, low, high = bootstrap_mean(group, "within_5")
                row[name] = f"{pct(mean)} [{pct(low)}; {pct(high)}]"
                ax.errorbar(mean, y[role] + offsets[phase], xerr=[[mean - low], [high - mean]], fmt="o",
                            color=phase_colors[phase], markersize=7, elinewidth=1.5,
                            label=name if role == ROLES[0] else None)
            rows.append(row)
            memory.append({"topologia": topology, "rola": labels[role], "warm − cold": points(
                paired_difference(groups[role, "after_warm"], groups[role, "after_cold"], keys))})
        for phase in ("before", "after_warm"):
            tuned = groups["nastrojone ACO", phase]
            differences.append({
                "topologia": topology, "faza": PHASES[phase],
                "nastrojone − bazowa": points(paired_difference(tuned, groups["bazowa", phase], keys)),
                "nastrojone − bez feromonu": points(paired_difference(tuned, groups["bez feromonu", phase], keys)),
                "wpływ samego feromonu (to samo beta)": points(
                    paired_difference(tuned, groups["bez feromonu, to samo beta", phase], keys)),
            })
        ax.set(title=topology, xlabel="within_5", xlim=(0, 1.02))
        ax.set_yticks(list(y.values()), [labels[role] for role in y])
        percent_axis(ax.xaxis)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    finish(fig, "Walidacja: within_5 z 95% przedziałem")
    report.add("### within_5 i 95% przedział\n", md_table(rows))
    report.add("### Różnice na tych samych przebiegach\n",
               "Jeśli przedział zawiera 0, dane nie rozstrzygają, która konfiguracja jest lepsza.\n",
               md_table(differences))
    report.add("### Czy pamięć feromonów pomaga? (within_5 po awarii)\n", md_table(memory))
    report.save(fig, "06_walidacja.png", "Walidacja konfiguracji")

    checkpoints = sorted(int(c.rsplit("_", 1)[1]) for c in raw.columns if c.startswith("within_5_at_"))
    fig, axes = plt.subplots(2, len(TOPOLOGIES), figsize=(12.9, 6.8), layout="constrained", sharex=True, sharey=True)
    for line, phase in zip(axes, ("before", "after_warm")):
        for ax, topology in zip(line, TOPOLOGIES):
            part = raw[(raw["topology"] == topology) & (raw["phase"] == phase)]
            for role, color in ROLE_COLORS.items():
                group = part[part["role"] == role]
                ax.plot(checkpoints, [group[f"within_5_at_{c}"].mean() for c in checkpoints], marker="o",
                        markersize=5, color=color, label=labels[role])
            ax.set(title=f"{topology}, {PHASES[phase]}", xscale="log", ylim=(0, 1.02))
            ax.set_xticks(checkpoints, [str(c) for c in checkpoints])
            ax.minorticks_off()
    for ax in axes[1]:
        ax.set_xlabel("iteracja")
    for ax in axes[:, 0]:
        ax.set_ylabel("within_5")
        percent_axis(ax.yaxis)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncols=5)
    finish(fig, "Zbieżność: jakość najlepszej dotąd trasy w kolejnych iteracjach")
    report.save(fig, "07_zbieznosc.png", "Zbieżność")


# --- 6. czas ---------------------------------------------------------------------------------------

def time_section(report):
    raw = report.read("aco_tuning_time.csv")
    if raw is None:
        return
    if "max_iterations" not in raw or set(raw["role"]) != set(ROLES):
        report.missing.append("aco_tuning_time.csv w nowym formacie (uruchom krok tuning)")
        return
    labels = role_labels(raw)

    def ms(value):
        return "–" if pd.isna(value) else f"{value:.3g}"

    phases = ("before", "after_warm")
    rows = []
    fig, axes = plt.subplots(len(phases), len(TOPOLOGIES), figsize=(12.9, 7), layout="constrained",
                             sharex=True, sharey=True)
    names = ["Dijkstra", *(labels[role] for role in ROLES)]
    for line, phase in zip(axes, phases):
        for ax, topology in zip(line, TOPOLOGIES):
            part = raw[(raw["topology"] == topology) & (raw["phase"] == phase)]
            reference = part["dijkstra_time_ms"].median()
            points_to_draw = [("Dijkstra", VIOLET, reference, None)]
            for role in ROLES:
                group = part[part["role"] == role]
                stable = group["time_ms"].median()
                points_to_draw.append((role, ROLE_COLORS[role], stable, group["first_route_time_ms"].median()))
                rows.append({
                    "topologia": topology, "faza": PHASES[phase], "konfiguracja": labels[role],
                    "Dijkstra [ms]": ms(reference),
                    "znaleziona trasa": pct(group["time_ms"].notna().mean()),
                    "pierwsza trasa [ms]": ms(group["first_route_time_ms"].median()),
                    "stabilizacja [ms]": ms(stable),
                    "iteracja końcowej trasy": iteration(group),
                    "maks. iteracji": f"{group['max_iterations'].max():g}",
                    "stabilizacja / Dijkstra": "–" if pd.isna(stable) else f"{stable / reference:.0f}×",
                    "do 5% od optimum": pct(group["adaptation_time_ms"].notna().mean()),
                    "czas do 5% [ms]": ms(group["adaptation_time_ms"].median()),
                    "cały budżet [ms]": ms(group["total_time_ms"].median()),
                })
            for i, (_, color, value, first) in enumerate(reversed(points_to_draw)):
                if first is not None:
                    ax.hlines(i, first, value, color=GRID, linewidth=3)
                    ax.scatter(first, i, s=45, facecolor="white", edgecolor=color, linewidth=1.5, zorder=3)
                ax.scatter(value, i, s=60, color=color, zorder=4)
                ax.annotate(f"{ms(value)} ms", (value, i), xytext=(0, 8), textcoords="offset points", ha="center",
                            fontsize=9)
            ax.set(title=f"{topology}, {PHASES[phase]}", xscale="log", ylim=(-0.5, len(names) - 0.3))
            ax.set_yticks(range(len(names)), list(reversed(names)))
    for ax in axes[-1]:
        ax.set_xlabel("mediana czasu [ms], skala log")
    marks = [plt.Line2D([], [], marker="o", linestyle="", color=MUTED, markerfacecolor=face, label=label)
             for face, label in (("white", "pierwsza działająca trasa ACO"),
                                 (MUTED, "ustabilizowana trasa ACO (Dijkstra: gotowy wynik)"))]
    fig.legend(handles=marks, loc="outside lower center", ncols=2)
    finish(fig, "Czas do trasy: Dijkstra i ACO")
    report.add("## 6. Czas do trasy\n",
               "- **Stabilizacja**: koniec iteracji, po której najlepsza trasa już się nie zmieniła. Wiadomo to "
               "dopiero po całym budżecie. Krótki czas może też oznaczać, że ACO szybko utknęło na złej trasie, "
               "dlatego trzeba go czytać razem z kolumną „do 5% od optimum”. „Iteracja końcowej trasy” to numer tej "
               "iteracji, a „maks. iteracji” to budżet.\n"
               "- **Czas do 5%**: pierwsza trasa najwyżej 5% droższa od optimum. Kolumna obok mówi, jaka część "
               "przebiegów w ogóle ją znalazła.\n"
               "- Każda mediana czasu obejmuje tylko przebiegi, w których dane zdarzenie nastąpiło, więc jej "
               "wartości dla różnych konfiguracji mogą pochodzić z różnych przebiegów.\n",
               md_table(rows))
    report.save(fig, "08_czas.png", "Czas do trasy")


# --- 7. opłacalność --------------------------------------------------------------------------------

def value_section(report):
    """Jakość i czas razem: ile razy dłużej niż Dijkstra liczy ACO i jak często dostajemy za to dobrą trasę."""
    path = report.results / "aco_tuning_time.csv"
    raw = pd.read_csv(path, dtype={"source": str, "target": str}) if path.exists() else pd.DataFrame()
    if "max_iterations" not in raw or set(raw["role"]) != set(ROLES):
        return      # brak pliku lub stary format zgłasza już time_section()
    labels = role_labels(raw)
    raw["good"] = raw["adaptation_time_ms"].notna()
    # nieudany przebieg kosztuje cały budżet iteracji
    raw["spent_ms"] = raw["adaptation_time_ms"].fillna(raw["total_time_ms"])
    raw["faster"] = raw["good"] & (raw["adaptation_time_ms"] < raw["dijkstra_time_ms"])

    rows = []
    phases = ("before", "after_warm")
    fig, axes = plt.subplots(len(phases), len(TOPOLOGIES), figsize=(12.9, 7.4), layout="constrained",
                             sharex=True, sharey=True)
    for line, phase in zip(axes, phases):
        for ax, topology in zip(line, TOPOLOGIES):
            part = raw[(raw["topology"] == topology) & (raw["phase"] == phase)]
            ax.scatter(1, 1, s=170, marker="*", color=VIOLET, zorder=5, label="Dijkstra")
            for role, color in ROLE_COLORS.items():
                group = part[part["role"] == role]
                mean, low, high = bootstrap_mean(group, "good")
                slowdown = group["time_ms"].median() / group["dijkstra_time_ms"].median()
                ax.errorbar(slowdown, mean, yerr=[[mean - low], [high - mean]], fmt=ROLE_MARKERS[role],
                            color=color, markersize=8, elinewidth=1.2, markeredgecolor="white", label=labels[role])
                successes = group["good"].sum()
                expected = (group["spent_ms"].sum() / successes / group["dijkstra_time_ms"].mean()
                            if successes else None)
                rows.append({
                    "topologia": topology, "faza": PHASES[phase], "konfiguracja": labels[role],
                    "przebiegi": len(group),
                    "trasa do 5% od optimum": f"{pct(mean)} [{pct(low)}; {pct(high)}]",
                    "stabilizacja / Dijkstra": "–" if pd.isna(slowdown) else f"{slowdown:.0f}×",
                    "koszt jednej dobrej trasy / Dijkstra": "brak dobrych tras" if expected is None
                    else f"{expected:.0f}×",
                    "dobra trasa szybciej niż Dijkstra": pct(group["faster"].mean()),
                })
            ax.set(title=f"{topology}, {PHASES[phase]}", xscale="log", ylim=(-0.03, 1.06))
    for ax in axes[-1]:
        ax.set_xlabel("ile razy dłużej niż Dijkstra (czas stabilizacji, skala log)")
    for ax in axes[:, 0]:
        ax.set_ylabel("trasa do 5% od optimum")
        percent_axis(ax.yaxis)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=6)
    finish(fig, "Opłacalność: im bliżej lewego górnego rogu, tym lepiej")
    report.add("## 7. Opłacalność ACO względem Dijkstry\n",
               "Dijkstra to punkt odniesienia: czas 1× i zawsze optimum, także po awarii.\n\n"
               "- **Stabilizacja / Dijkstra**: iloraz median czasu. Mediana ACO obejmuje tylko przebiegi z trasą.\n"
               "- **Koszt jednej dobrej trasy**: łączny czas wszystkich przebiegów podzielony przez liczbę tych, "
               "które znalazły trasę do 5% od optimum, i odniesiony do średniego czasu Dijkstry. Udany przebieg "
               "liczy się do znalezienia takiej trasy, a nieudany jako cały budżet. To ocena korzystna dla ACO, "
               "bo w praktyce bez optimum nie wiadomo, kiedy można przerwać.\n"
               "- **Dobra trasa szybciej niż Dijkstra**: odsetek wszystkich przebiegów, w których ACO znalazło "
               "trasę do 5% od optimum, zanim Dijkstra skończyłaby liczyć.\n",
               md_table(rows))
    report.save(fig, "09_oplacalnosc.png", "Opłacalność ACO względem Dijkstry")


# --- 8. topologie ----------------------------------------------------------------------------------

SCALING = ["Cogentco", "Kdl"]
ALL_TOPOLOGIES = [*TOPOLOGIES, *SCALING]
ALL_COLORS = {**TOPOLOGY_COLORS, "Cogentco": VIOLET, "Kdl": PINK}
TUNED = "nastrojone ACO"


def topology_rows():
    """Charakterystyka sieci po wczytaniu przez load_topology (i surowego pliku dla hyperedge)."""
    import networkx as nx

    from src.experiments.aco_multi_failure import N_PAIRS, N_TUNING_PAIRS
    from src.experiments.aco_tuning import cached_topology, split_pairs
    from src.structures_and_data.topology import DATA_DIR

    rows = []
    for topology in ALL_TOPOLOGIES:
        graph = cached_topology(topology)
        raw = nx.read_graphml(DATA_DIR / f"{topology}.graphml")
        weights = np.array([d["weight"] for _, _, d in graph.edges(data=True)])
        degrees = np.array([d for _, d in graph.degree()])
        pairs = split_pairs(graph, N_TUNING_PAIRS, N_PAIRS)[1]
        hops = [len(nx.dijkstra_path(graph, s, t)) - 1 for s, t in pairs]
        rows.append({
            "topologia": topology, "węzły": graph.number_of_nodes(), "łącza": graph.number_of_edges(),
            "gęstość": f"{nx.density(graph):.3f}", "stopień śr. / maks.": f"{degrees.mean():.2f} / {degrees.max()}",
            "mosty": sum(1 for _ in nx.bridges(graph)),
            "węzły bez współrzędnych": sum(1 for _, d in graph.nodes(data=True) if d.get("imputed")),
            "hyperedge": sum(1 for _, d in raw.nodes(data=True) if d.get("hyperedge")),
            "waga mediana / maks. [ms]": f"{np.median(weights):.2f} / {weights.max():.2f}",
            "skoki optimum (pary walid.) mediana / maks.": f"{np.median(hops):g} / {max(hops)}",
        })
    return rows


def topology_section(report):
    report.add("## 8. Topologie\n",
               "Wszystkie sieci po przetworzeniu przez `load_topology` (graf prosty, spójny, wagi w ms). "
               "Cogentco i Kdl są używane tylko w teście skalowalności (punkt 12).\n",
               md_table(topology_rows()))


# --- 9. jakość nastrojonego ACO --------------------------------------------------------------------

def ecdf(ax, ratios, total, **style):
    """Dystrybuanta odchylenia od optimum; mianownik to wszystkie przebiegi (brak trasy obniża krzywą)."""
    gaps = np.sort(100 * (ratios.dropna().to_numpy() - 1))
    share = np.arange(1, len(gaps) + 1) / total
    ax.step(np.concatenate([[-1], gaps, [1e6]]), np.concatenate([[0], share, [share[-1] if len(share) else 0]]),
            where="post", **style)


def quality_section(report):
    raw = report.read("aco_tuning_validation.csv")
    if raw is None:
        return
    tuned = raw[raw["role"] == TUNED]
    rows = []
    for topology in TOPOLOGIES:
        part = tuned[tuned["topology"] == topology]
        for phase, name in PHASES.items():
            group = part[part["phase"] == phase]
            kinds = [("wszystkie", group)] if phase == "before" else [
                ("wszystkie", group), *((FAILURES[k], group[group["failure_kind"] == k]) for k in FAILURES)]
            for kind, g in kinds:
                mean, low, high = bootstrap_mean(g, "within_5")
                found = g[g["found"]]
                rows.append({"topologia": topology, "faza": name, "awaria": kind if phase != "before" else "–",
                             "n": len(g), "trasa": pct(g["found"].mean()), "optimum": pct(g["optimal"].mean()),
                             "within_5 [95% CI]": f"{pct(mean)} [{pct(low)}; {pct(high)}]",
                             "mediana / 95. centyl kosztu": f"{found['cost_ratio'].median():.3f} / "
                                                            f"{found['cost_ratio'].quantile(0.95):.3f}"})
    edge_node = []
    for topology in TOPOLOGIES:
        part = tuned[(tuned["topology"] == topology) & (tuned["phase"] == "after_warm")]
        edge, node = part[part["failure_kind"] == "edge"], part[part["failure_kind"] == "node"]
        both = edge.merge(node[[*CLUSTER, "seed", "within_5"]], on=[*CLUSTER, "seed"], suffixes=("", "_node"))
        both["difference"] = both["within_5"].astype(float) - both["within_5_node"].astype(float)
        edge_node.append({"topologia": topology, "par z obiema awariami": both[CLUSTER].drop_duplicates().shape[0],
                          "łącze − węzeł (warm, te same pary i seedy)": points(bootstrap_mean(both, "difference"))})
    report.add("## 9. Nastrojone ACO na parach walidacyjnych\n",
               "Konfiguracja α=0,5, β=0,5, ρ=0,1, Q=0,01, budżet 20×50 przed awarią i 10×50 po niej. "
               "Koszt to koszt trasy ACO podzielony przez optimum Dijkstry na tym samym grafie (mediana i 95. centyl "
               "tylko z przebiegów z trasą).\n", md_table(rows),
               "Awaria łącza a awaria węzła: różnica na tych samych parach i seedach (w parze, w której są oba "
               "scenariusze). Awaria węzła usuwa kilka łączy naraz, więc nowa trasa bywa dłuższa.\n",
               md_table(edge_node))

    fig, axes = panels(3, width=4.4, sharey=True)
    for ax, phase in zip(axes[0], PHASES):
        for topology in TOPOLOGIES:
            group = tuned[(tuned["topology"] == topology) & (tuned["phase"] == phase)]
            ecdf(ax, group["cost_ratio"], len(group), color=TOPOLOGY_COLORS[topology], label=topology)
        ax.axvline(5, color=MUTED, linewidth=1, linestyle="--")
        ax.text(5.6, 0.04, "5%", color=MUTED)
        ax.set(xlim=(-0.5, 40), ylim=(0, 1.02), title=PHASES[phase], xlabel="odchylenie trasy ACO od optimum [%]")
    percent_axis(axes[0, 0].yaxis)
    axes[0, 0].set_ylabel("odsetek wszystkich przebiegów")
    axes[0, 2].legend(loc="lower right")
    finish(fig, "Nastrojone ACO: rozkład odchylenia od optimum (walidacja, brak trasy obniża krzywą)")
    report.save(fig, "10_jakosc_nastrojonego_aco.png", "Rozkład odchylenia od optimum")


# --- 10. trzy kolejne awarie i liczebność kolonii --------------------------------------------------

def multi_failure_section(report):
    raw = report.read("aco_multi_failure_raw.csv")
    if raw is None:
        return
    keys = [*CLUSTER, "seed", "failure_number"]
    start = raw[raw["failure_number"] == 0].drop_duplicates(CLUSTER).set_index(CLUSTER)["optimal_cost"]
    raw = raw.assign(optimal_growth=raw["optimal_cost"] / start.reindex(
        pd.MultiIndex.from_frame(raw[CLUSTER])).to_numpy())
    rows = []
    fig, axes = panels(len(TOPOLOGIES), width=4.3, sharey=True)
    for ax, topology in zip(axes[0], TOPOLOGIES):
        part = raw[raw["topology"] == topology]
        for variant, color, shift in (("warm", ORANGE, -0.08), ("cold", BLUE, 0.08)):
            xs, stats = [], []
            for k in range(4):
                group = part[(part["failure_number"] == k) & (part["variant"] == ("before" if k == 0 else variant))]
                xs.append(k + (shift if k else 0))
                stats.append(bootstrap_mean(group, "within_5"))
            mean, low, high = np.array(stats).T
            ax.errorbar(xs, mean, yerr=[mean - low, high - mean], color=color, marker="o", markersize=6,
                        elinewidth=1.2, capsize=0, label=variant)
        for k in range(1, 4):
            group = part[part["failure_number"] == k]
            warm, cold = group[group["variant"] == "warm"], group[group["variant"] == "cold"]
            row = {"topologia": topology, "awaria": k, "sekwencje": warm[CLUSTER].drop_duplicates().shape[0],
                   "optimum / optimum przed awarią": f"{group['optimal_growth'].median():.2f}",
                   "skoki optimum (mediana)": f"{group['optimal_hops'].median():g}"}
            for name, g in (("warm", warm), ("cold", cold)):
                mean, low, high = bootstrap_mean(g, "within_5")
                row[f"within_5 {name}"] = f"{pct(mean)} [{pct(low)}; {pct(high)}]"
            row["warm − cold"] = points(paired_difference(warm, cold, keys))
            rows.append(row)
        ax.set(title=topology, xlabel="awaria w sekwencji (0 = przed)", ylim=(0, 1.02))
        ax.set_xticks(range(4), ["przed", "1", "2", "3"])
        ax.grid(axis="x", visible=False)
    percent_axis(axes[0, 0].yaxis)
    axes[0, 0].set_ylabel("within_5")
    axes[0, 0].legend(loc="lower left")
    finish(fig, "Trzy kolejne awarie łączy: jakość trasy ACO po każdej awarii (95% CI)")
    report.add("## 10. Trzy kolejne awarie łączy\n",
               "Każda awaria trafia w łącze aktualnej trasy Dijkstry (bez łączy odcinających cel). Warm zachowuje "
               "feromon z poprzedniej fazy, cold zaczyna od zera. Budżet po każdej awarii 10×50.\n", md_table(rows))
    report.save(fig, "11_kolejne_awarie.png", "Trzy kolejne awarie")


def colony_section(report):
    raw = report.read("aco_colony_raw.csv")
    if raw is None:
        return
    keys = [*CLUSTER, "seed", "failure_kind"]
    size_runs = [(5, 50), (10, 50), (20, 50), (40, 50)]
    fixed = [(5, 100), (10, 50), (20, 25), (50, 10)]
    variant = {"warm": lambda a, i: f"pre20x50|warm{a}x{i}", "cold": lambda a, i: f"cold{a}x{i}"}
    rows = []
    fig, axes = panels(2, width=5.6, sharey=True)
    for ax, runs, title, label in ((axes[0, 0], size_runs, "mrówki po awarii (50 iteracji)", "mrówki na iterację"),
                                   (axes[0, 1], fixed, "stały budżet 500 konstrukcji tras",
                                    "mrówki × iteracje")):
        ticks = [f"{a}×{i}" for a, i in runs]
        for topology in TOPOLOGIES:
            part = raw[raw["topology"] == topology]
            for name, style in (("warm", "-"), ("cold", ":")):
                stats = [bootstrap_mean(part[part["variant"] == variant[name](a, i)], "within_5") for a, i in runs]
                mean = [m for m, _, _ in stats]
                ax.plot(range(len(runs)), mean, linestyle=style, marker="o", markersize=5,
                        color=TOPOLOGY_COLORS[topology], label=f"{topology}, {name}")
        ax.set(title=title, xlabel=label, ylim=(0.4, 1.02))
        ax.set_xticks(range(len(runs)), ticks)
        ax.grid(axis="x", visible=False)
    for topology in TOPOLOGIES:
        part = raw[raw["topology"] == topology]
        for name in ("warm", "cold"):
            reference = part[part["variant"] == variant[name](10, 50)]
            for a, i in dict.fromkeys(size_runs + fixed):
                group = part[part["variant"] == variant[name](a, i)]
                mean, low, high = bootstrap_mean(group, "within_5")
                rows.append({"topologia": topology, "wariant": name, "budżet po awarii": f"{a}×{i}",
                             "konstrukcje": a * i, "within_5 [95% CI]": f"{pct(mean)} [{pct(low)}; {pct(high)}]",
                             "względem 10×50": "ref." if (a, i) == (10, 50)
                             else points(paired_difference(group, reference, keys))})
    percent_axis(axes[0, 0].yaxis)
    axes[0, 0].set_ylabel("within_5 po awarii")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncols=6)
    finish(fig, "Liczebność kolonii i podział budżetu po awarii (warm: linia ciągła, cold: kropkowana)")
    report.add("## 11. Liczebność kolonii i stały budżet\n",
               "Przed awarią zawsze 20×50. Różnice względem 10×50 na tych samych przebiegach (para, seed, awaria).\n",
               md_table(rows))
    report.save(fig, "12_kolonia_i_budzet.png", "Liczebność kolonii i podział budżetu")


# --- 12. skalowalność ------------------------------------------------------------------------------

BUDGET_NAMES = {"ref": "20×50 / 10×50", "x4": "40×100 / 20×100"}


def scaling_runs(report):
    """Przebiegi nastrojonego ACO z budżetem referencyjnym ze wszystkich pięciu sieci (wspólne kolumny)."""
    validation, scaling = report.read("aco_tuning_validation.csv"), report.read("aco_scaling_raw.csv")
    if validation is None or scaling is None:
        return None, None
    small = validation[validation["role"] == TUNED].assign(budget="ref")
    columns = ["topology", *CLUSTER, "seed", "phase", "failure_kind", "budget", "optimal_hops", "found",
               "within_5", "cost_ratio"]
    return pd.concat([small[columns], scaling[columns]], ignore_index=True), scaling


def scaling_section(report):
    runs, scaling = scaling_runs(report)
    if runs is None:
        return
    keys = [*CLUSTER, "seed", "phase", "failure_kind"]
    rows = []
    for topology in SCALING:
        part = scaling[scaling["topology"] == topology]
        for phase, name in PHASES.items():
            ref = part[(part["budget"] == "ref") & (part["phase"] == phase)]
            for budget in BUDGET_NAMES:
                g = part[(part["budget"] == budget) & (part["phase"] == phase)]
                mean, low, high = bootstrap_mean(g, "within_5")
                rows.append({"topologia": topology, "faza": name, "budżet": BUDGET_NAMES[budget], "n": len(g),
                             "trasa": pct(g["found"].mean()),
                             "within_5 [95% CI]": f"{pct(mean)} [{pct(low)}; {pct(high)}]",
                             "mediana kosztu": f"{g['cost_ratio'].median():.3f}",
                             "x4 − ref": "ref." if budget == "ref" else points(paired_difference(g, ref, keys))})
    report.add("## 12. Skalowalność: Cogentco i Kdl\n",
               "Te same reguły co w walidacji (30 par, seedy 0–9, awaria łącza i węzła z trasy Dijkstry), "
               "konfiguracja bez ponownego strojenia. Budżet referencyjny jak w walidacji i zwiększony 4×.\n",
               md_table(rows))

    # wrażliwość na węzły hyperedge: źródło/cel, wnętrze trasy optymalnej, uszkodzony element
    hyper = []
    for topology in SCALING:
        part = scaling[(scaling["topology"] == topology) & (scaling["budget"] == "ref")]
        on_path = part["optimal_path_hyperedges"].fillna(0) > 0
        failed = part["failed_hyperedge"].fillna(False).astype(bool)
        endpoint = part["endpoint_hyperedge"].astype(bool)
        for name, mask in (("wszystkie przebiegi", pd.Series(True, index=part.index)),
                           ("bez hyperedge jako źródła lub celu", ~endpoint),
                           ("bez hyperedge na trasie optymalnej", ~on_path),
                           ("bez awarii hyperedge", ~failed),
                           ("bez żadnego z powyższych", ~endpoint & ~on_path & ~failed)):
            g = part[mask]
            mean, low, high = bootstrap_mean(g, "within_5")
            hyper.append({"topologia": topology, "podzbiór": name, "przebiegi": len(g),
                          "par": g[CLUSTER].drop_duplicates().shape[0],
                          "within_5 [95% CI]": f"{pct(mean)} [{pct(low)}; {pct(high)}]"})
    report.add("### Wrażliwość na węzły hyperedge (budżet referencyjny, wszystkie fazy)\n", md_table(hyper))

    times = []
    for topology in SCALING:
        for budget in BUDGET_NAMES:
            for phase, name in PHASES.items():
                g = scaling[(scaling["topology"] == topology) & (scaling["budget"] == budget)
                            & (scaling["phase"] == phase)]
                dij = g["dijkstra_time_ms"].median()
                times.append({"topologia": topology, "budżet": BUDGET_NAMES[budget], "faza": name,
                              "Dijkstra [ms]": f"{dij:.3f}",
                              "pierwsza trasa [ms]": f"{g['first_route_time_ms'].median():.2f}",
                              "do 5% [ms]*": f"{g['adaptation_time_ms'].median():.2f}",
                              "cały budżet [ms]": f"{g['total_time_ms'].median():.1f}",
                              "budżet / Dijkstra": f"{g['total_time_ms'].median() / dij:.0f}×"})
    report.add("### Czas obliczeń (mediany, serwer, jeden proces)\n", md_table(times),
               "\\* tylko przebiegi, które osiągnęły trasę do 5% od optimum.\n")

    fig, axes = panels(2, width=5.8, sharey=True)
    edges, labels = [0, 2, 4, 7, 11, 16, 24, 99], ["1–2", "3–4", "5–7", "8–11", "12–16", "17–24", "25+"]
    runs["bin"] = pd.cut(runs["optimal_hops"], edges, labels=labels)
    for ax, phase in zip(axes[0], ("before", "after_warm")):
        for topology in ALL_TOPOLOGIES:
            part = runs[(runs["topology"] == topology) & (runs["phase"] == phase) & (runs["budget"] == "ref")]
            groups = [(label, g) for label, g in part.groupby("bin", observed=True) if len(g) >= 20]
            xs = [labels.index(label) for label, _ in groups]
            ax.plot(xs, [g["within_5"].mean() for _, g in groups], marker="o", markersize=5,
                    color=ALL_COLORS[topology], label=topology)
        ax.set(title=PHASES[phase], xlabel="liczba skoków trasy optymalnej", ylim=(0, 1.02))
        ax.set_xticks(range(len(labels)), labels)
        ax.grid(axis="x", visible=False)
    percent_axis(axes[0, 0].yaxis)
    axes[0, 0].set_ylabel("within_5 (budżet referencyjny)")
    axes[0, 1].legend(loc="upper right")
    finish(fig, "Jakość ACO a długość trasy optymalnej w pięciu sieciach (grupy z co najmniej 20 przebiegami)")
    report.save(fig, "13_skalowanie_dlugosc_trasy.png", "within_5 a liczba skoków w pięciu sieciach")

    timing = report.read("aco_colony_time.csv")
    if timing is None:
        return
    small = timing[timing["variant"].isin(["pre20x50", "pre20x50|warm10x50"])].assign(budget="ref")
    small["phase"] = small["phase"].where(small["phase"] == "before", "after_warm")
    both = pd.concat([small, scaling[scaling["phase"].isin(["before", "after_warm"])]], ignore_index=True)
    nodes = {row["topologia"]: row["węzły"] for row in topology_rows()}
    fig, axes = panels(2, width=5.8, sharey=True)
    for ax, phase in zip(axes[0], ("before", "after_warm")):
        part = both[both["phase"] == phase]
        series = [("Dijkstra", VIOLET, "o", lambda g: g["dijkstra_time_ms"], "ref"),
                  ("ACO: pierwsza trasa", AQUA, "^", lambda g: g["first_route_time_ms"], "ref"),
                  ("ACO: cały budżet (ref.)", ORANGE, "s", lambda g: g["total_time_ms"], "ref"),
                  ("ACO: cały budżet (×4)", ORANGE, "D", lambda g: g["total_time_ms"], "x4")]
        for name, color, marker, column, budget in series:
            xs, ys = [], []
            for topology in ALL_TOPOLOGIES:
                g = part[(part["topology"] == topology) & (part["budget"] == budget)]
                if len(g):
                    xs.append(nodes[topology])
                    ys.append(column(g).median())
            ax.plot(xs, ys, marker=marker, color=color, linestyle="-" if budget == "ref" else "--", label=name)
        ax.set(title=PHASES[phase], xscale="log", yscale="log", xlabel="sieć i liczba węzłów (skala log)")
        ax.set_xticks([nodes[t] for t in ALL_TOPOLOGIES], [f"{t}\n{nodes[t]}" for t in ALL_TOPOLOGIES],
                      fontsize=8)
        ax.minorticks_off()
    axes[0, 0].set_ylabel("mediana czasu [ms], skala log")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncols=4)
    finish(fig, "Czas obliczeń a rozmiar sieci (serwer, jeden proces)")
    report.save(fig, "14_skalowanie_czas.png", "Czas a rozmiar sieci")


def analyze(results, out=None):
    out = out or results / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    report = Report(results, out)
    for section in (baseline_section, memory_section, parameters_section, grid_section,
                    validation_section, time_section, value_section, topology_section, quality_section,
                    multi_failure_section, colony_section, scaling_section):
        section(report)
    (out / "raport.md").write_text("\n".join(report.lines), encoding="utf-8")
    print(f"  {out / 'raport.md'}")
    if report.missing:
        print("Pominięte, bo brakuje plików: " + ", ".join(report.missing))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Wykresy i raport z wyników eksperymentów")
    parser.add_argument("--results", type=Path, default=Path("results"))
    parser.add_argument("--out", type=Path, default=None, help="katalog wykresów (domyślnie RESULTS/analysis)")
    args = parser.parse_args()
    analyze(args.results, args.out)
