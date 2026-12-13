"""Analiza eksperymentu wielu przepływów: Dijkstra (niezależne najkrótsze trasy) a ACO (wspólny przydział tras).

    python -m src.experiments.multiflow_analysis                       # results/ -> analysis/przeplywy/

Optimum w zbiorze tras kandydackich pochodzi z zapisanych danych referencyjnych (data/multiflow/milp_reference.csv,
pochodzenie w data/multiflow/zrodlo.json). Luka = MLU / MLU_opt - 1; ACO uśrednione po 5 seedach w obrębie
instancji. Przedziały 95%: bootstrap po scenariuszach ruchu (poziomy, fazy i seedy jednego scenariusza są zależne).
"""
import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize

from src.experiments.analysis import GRAY, GRID, INK, MUTED, ORANGE, VIOLET, finish, md_table, panels
from src.experiments.aco_tuning import cached_topology
from src.experiments.multiflow import ACO_CONFIG, ANTS, ITERATIONS, MULTIPLIERS, scaled, scenarios
from src.multiflow.aco import AssignmentColony
from src.multiflow.methods import shortest
from src.multiflow.model import build_instance, edge_key, without_edge

COLORS = {"Dijkstra": GRAY, "ACO": ORANGE, "optimum": VIOLET}
MARKERS = {"Dijkstra": "o", "ACO": "^"}
TOPOLOGIES = ["Geant2010", "Deltacom"]
PHASES = ["przed awarią", "po awarii"]
LEVELS = ["niskie", "bliskie", "wysokie"]
MAIN_LEVEL = "bliskie"
INSTANCE = ["topology", "scenario", "level", "phase"]
CHECKPOINTS = [1, 2, 5, 10, 20, 50, 100, 200, 500]
LOAD_MAP = LinearSegmentedColormap.from_list(   # do 100% odcienie niebieskiego, powyżej czerwień
    "load", [(0, "#dbe9f8"), (0.666, "#0b3d78"), (0.667, "#f47230"), (1, "#a1221a")])
DARK = "#a1221a"
ROOT = Path(__file__).resolve().parent.parent.parent
REFERENCE = ROOT / "data" / "multiflow" / "milp_reference.csv"


def cluster_mean(frame, column, cluster="scenario", n_boot=2000, seed=0):
    grouped = frame[column].astype(float).groupby(frame[cluster]).agg(["sum", "size"])
    sums, sizes = grouped["sum"].to_numpy(), grouped["size"].to_numpy()
    picks = np.random.default_rng(seed).integers(0, len(sums), size=(n_boot, len(sums)))
    means = sums[picks].sum(axis=1) / sizes[picks].sum(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return sums.sum() / sizes.sum(), low, high


def ci(values, scale=100, unit=" p.p."):
    mean, low, high = (scale * v for v in values)
    return f"{mean:+.1f}{unit} [{low:+.1f}; {high:+.1f}]"


def load(results):
    raw = pd.read_csv(results / "multiflow_raw.csv")
    archive = raw[~raw["method"].isin(["najkrótsze", "ACO"])]
    raw = raw[raw["method"].isin(["najkrótsze", "ACO"])].replace({"method": {"najkrótsze": "Dijkstra"}})
    ref = pd.read_csv(REFERENCE)
    idx = pd.MultiIndex.from_frame(raw[INSTANCE])
    by = ref.set_index(INSTANCE)
    raw = raw.assign(mlu_opt=by["mlu"].reindex(idx).to_numpy(), mlu_opt_exact=by["mlu_exact"].reindex(idx).to_numpy())
    return raw, ref, archive


def per_instance(raw, ref):
    sp = raw[raw["method"] == "Dijkstra"].set_index(INSTANCE)["delay"]
    data = raw.assign(
        gap=raw["mlu"] / raw["mlu_opt"] - 1, at_opt=(raw["mlu_exact"] == raw["mlu_opt_exact"]).astype(float),
        no_overload=(raw["overloaded_edges"] == 0).astype(float),
        longer=raw["delay"] / sp.reindex(pd.MultiIndex.from_frame(raw[INSTANCE])).to_numpy() - 1)
    cols = ["gap", "at_opt", "no_overload", "longer", "mlu", "mlu_opt", "overloaded_edges", "excess_mbps", "delay"]
    out = data.groupby([*INSTANCE, "method"], as_index=False)[cols].mean()
    opt = ref.assign(method="optimum", gap=0.0, at_opt=1.0, no_overload=(ref["overloaded_edges"] == 0).astype(float),
                     mlu_opt=ref["mlu"])
    opt["longer"] = opt["delay"] / sp.reindex(pd.MultiIndex.from_frame(opt[INSTANCE])).to_numpy() - 1
    out = pd.concat([out, opt[[*INSTANCE, "method", *cols]]], ignore_index=True)
    out["topology"] = pd.Categorical(out["topology"], TOPOLOGIES, ordered=True)
    out["phase"] = pd.Categorical(out["phase"], PHASES, ordered=True)
    out["level"] = pd.Categorical(out["level"], LEVELS, ordered=True)
    return out


def paired(inst, column, left="ACO", right="Dijkstra"):
    a = inst[inst["method"] == left].set_index(INSTANCE)[column]
    b = inst[inst["method"] == right].set_index(INSTANCE)[column]
    return cluster_mean((a - b).rename("diff").reset_index(), "diff")


def pick(part, method, **where):
    mask = part["method"] == method
    for column, value in where.items():
        mask &= part[column] == value
    return part[mask]


class Report:
    def __init__(self, out):
        self.out = out
        self.lines = ["# Routing wielu przepływów: Dijkstra a ACO\n", __doc__.split("\n\n")[-1].strip() + "\n"]

    def add(self, *blocks):
        self.lines += blocks

    def save(self, fig, name, caption):
        fig.savefig(self.out / name, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        self.add(f"![{caption}]({name})\n")
        print(f"  {self.out / name}")


def setup_section(report, raw, ref):
    rows = []
    for topology, part in raw.groupby("topology", sort=False):
        before = part[(part["phase"] == "przed awarią") & (part["method"] == "Dijkstra")]
        rows.append({
            "topologia": topology, "scenariusze": part["scenario"].nunique(),
            "mnożniki poziomów": " / ".join(f"{m:g}" for m in MULTIPLIERS[topology].values()),
            "zapotrzebowanie łączne, bliskie [Mb/s] (mediana)":
                f"{before[before['level'] == MAIN_LEVEL]['total_demand'].median():.0f}",
            "tras kandydackich / przepływ": f"{part['candidates_mean'].mean():.2f}",
            "podobieństwo tras kandydackich (Jaccard)": f"{part['candidate_overlap'].mean():.2f}",
            "optimum potwierdzone": f"{ref[ref['topology'] == topology]['milp_confirmed'].mean():.0%}"})
    report.add("## 1. Dane i instancje\n", md_table(rows),
               "20 przepływów, przepustowość 100 Mb/s, awaria najbardziej obciążonego łącza routingu Dijkstrą, "
               "które nie rozłącza żadnej pary. Poziomy ruchu to wspólne przeskalowanie tych samych zapotrzebowań, "
               "więc optymalny przydział jest na każdym poziomie (prawie) ten sam; zmienia się wartość MLU i to, "
               "czy przeciążenia da się uniknąć. Nie są to trzy niezależne problemy.\n")


def results_section(report, inst):
    rows = []
    for (topology, level, phase), part in inst.groupby(["topology", "level", "phase"], observed=True):
        d, a, o = (pick(part, m) for m in ("Dijkstra", "ACO", "optimum"))
        rows.append({"sieć": topology, "poziom": level, "faza": phase,
                     "MLU med. D / ACO / opt": f"{d.mlu.median():.0%} / {a.mlu.median():.0%} / {o.mlu.median():.0%}",
                     "bez przeciążeń D / ACO / opt": f"{d.no_overload.mean():.0%} / {a.no_overload.mean():.0%} / "
                                                     f"{o.no_overload.mean():.0%}",
                     "przeciążone łącza D / ACO": f"{d.overloaded_edges.mean():.2f} / {a.overloaded_edges.mean():.2f}",
                     "nadmiar [Mb/s] D / ACO": f"{d.excess_mbps.mean():.1f} / {a.excess_mbps.mean():.1f}",
                     "koszt tras ACO wzgl. D": f"{a.longer.mean():+.1%}",
                     "luka do opt. D / ACO": f"{d.gap.mean():.1%} / {a.gap.mean():.1%}",
                     "ACO = opt.": f"{a.at_opt.mean():.0%}"})
    report.add("## 2. Wyniki wszystkich sieci, poziomów i faz\n",
               "D = Dijkstra (niezależne najkrótsze trasy), opt. = optimum w zbiorze tras kandydackich (dane "
               "referencyjne). Przeciążone łącza i nadmiar to średnie po scenariuszach; nadmiar to suma "
               "max(0, L_e − C_e). ACO = opt.: odsetek przebiegów z MLU równym optimum.\n", md_table(rows))

    rows = []
    for (topology, level, phase), part in inst.groupby(["topology", "level", "phase"], observed=True):
        rows.append({"sieć": topology, "poziom": level, "faza": phase,
                     "MLU: ACO − Dijkstra": ci(paired(part, "mlu")),
                     "bez przeciążeń: ACO − Dijkstra": ci(paired(part, "no_overload")),
                     "nadmiar: ACO − Dijkstra [Mb/s]": ci(paired(part, "excess_mbps"), scale=1, unit="")})
    report.add("### Różnice ACO − Dijkstra na tych samych instancjach (95% CI)\n", md_table(rows))

    main = inst[inst["level"] == MAIN_LEVEL]
    rows = []
    for (topology, phase), part in main.groupby(["topology", "phase"], observed=True):
        part = part.assign(avoidable=part["mlu_opt"] <= 1)
        for avoidable, sub in part.groupby("avoidable"):
            rows.append({"sieć": topology, "faza": phase,
                         "optimum": "≤ 100% (da się uniknąć)" if avoidable else "> 100% (nieuniknione)",
                         "instancje": sub["scenario"].nunique(),
                         "luka Dijkstra": f"{pick(sub, 'Dijkstra').gap.mean():.1%}",
                         "luka ACO": f"{pick(sub, 'ACO').gap.mean():.1%}"})
    report.add(f"### Luka do optimum według tego, czy przeciążenia da się uniknąć (poziom {MAIN_LEVEL})\n",
               md_table(rows))

    rows = []
    for topology, part in main.groupby("topology", observed=True):
        for method in ("Dijkstra", "ACO", "optimum"):
            m = pick(part, method).pivot_table(index="scenario", columns="phase", values="mlu", observed=True)
            rows.append({"sieć": topology, "metoda": method, "MLU przed (mediana)": f"{m['przed awarią'].median():.0%}",
                         "MLU po (mediana)": f"{m['po awarii'].median():.0%}",
                         "po / przed (mediana)": f"{(m['po awarii'] / m['przed awarią']).median():.2f}"})
    report.add(f"### Wpływ awarii (poziom {MAIN_LEVEL})\n", md_table(rows))


def time_section(report, raw):
    main = raw[raw["level"] == MAIN_LEVEL]
    rows = []
    for (topology, phase), part in main.groupby(["topology", "phase"], sort=False):
        d, a = pick(part, "Dijkstra"), pick(part, "ACO")
        rows.append({"sieć": topology, "faza": phase, "Dijkstra, 20 przepływów [ms]": f"{d.total_time_ms.median():.2f}",
                     "trasy kandydackie (Yen) [ms]": f"{a.candidate_time_ms.median():.1f}",
                     "ACO: optymalizacja [ms]": f"{a.optimization_time_ms.median():.1f}",
                     "ACO: do końcowego najlepszego [ms]": f"{a.best_time_ms.median():.1f}",
                     "ACO: całość [ms]": f"{a.total_time_ms.median():.1f}",
                     "ACO / Dijkstra": f"{a.total_time_ms.median() / d.total_time_ms.median():.0f}×"})
    report.add(f"## 3. Czas obliczeń (mediany, poziom {MAIN_LEVEL}, serwer, jeden proces)\n", md_table(rows),
               "Czas do końcowego najlepszego rozwiązania jest znany dopiero po całym budżecie (500 przydziałów) "
               "i nie jest momentem, w którym ACO mogłoby się samo zatrzymać.\n")


def convergence_section(report, raw):
    rows = []
    for row in raw[(raw["method"] == "ACO") & (raw["level"] == MAIN_LEVEL)].itertuples(index=False):
        hist = json.loads(row.history)
        ks = np.array([h[0] for h in hist])
        gaps = np.array([h[2] for h in hist]) / row.mlu_opt - 1
        idx = np.searchsorted(ks, CHECKPOINTS, side="right") - 1
        rows += [(row.topology, row.phase, k, gaps[i]) for k, i in zip(CHECKPOINTS, idx)]
    curve = pd.DataFrame(rows, columns=["topology", "phase", "point", "gap"]).groupby(
        ["topology", "phase", "point"], sort=False)["gap"].mean()
    table = [{"sieć": t, "faza": ph, **{str(k): f"{100 * v:.1f}%" for (*_, k), v in s.items()}}
             for (t, ph), s in curve.groupby(level=[0, 1], sort=False)]
    report.add(f"## 4. Zbieżność ACO (średnia luka najlepszego dotąd przydziału po k konstrukcjach, "
               f"poziom {MAIN_LEVEL})\n", md_table(table))
    return curve


def archive_section(report, archive, ref):
    """Metody porównawcze z pierwotnego przebiegu (usunięte z kodu), tylko do dyskusji ograniczeń."""
    main = archive[(archive["level"] == MAIN_LEVEL) & archive["method"].isin(["zachłanna", "wielokrotna zachłanna"])]
    if main.empty:
        return
    opt = ref.set_index(INSTANCE)["mlu"]
    main = main.assign(gap=main["mlu"] / opt.reindex(pd.MultiIndex.from_frame(main[INSTANCE])).to_numpy() - 1)
    rows = []
    for (topology, phase, method), part in main.groupby(["topology", "phase", "method"], sort=False):
        rows.append({"sieć": topology, "faza": phase, "metoda": method, "luka do optimum": f"{part.gap.mean():.1%}",
                     "optymalizacja [ms] (mediana)": f"{part.optimization_time_ms.median():.2f}"})
    report.add("## 5. Metody porównawcze z pierwotnego przebiegu (archiwalnie)\n",
               "Te same instancje, budżet wielokrotnej zachłannej 500 konstrukcji jak ACO. Metody nie są częścią "
               "końcowego kodu; liczby służą tylko dyskusji ograniczeń.\n", md_table(rows))


def bars(ax, groups, values_for, labels):
    for j, method in enumerate(["Dijkstra", "ACO", "optimum"]):
        ax.bar(np.arange(len(groups)) + (j - 1) * 0.27, [values_for(method, g) for g in groups], width=0.25,
               color=COLORS[method], alpha=0.45 if method == "optimum" else 1,
               label=method + (" (odniesienie)" if method == "optimum" else ""))
    ax.set_xticks(range(len(groups)), labels, fontsize=8.5)


def figures(report, inst, raw, curve):
    fig, axes = panels(2, width=5.6, height=3.9)
    offsets = {("Dijkstra", "przed awarią"): -0.27, ("Dijkstra", "po awarii"): -0.09,
               ("ACO", "przed awarią"): 0.09, ("ACO", "po awarii"): 0.27}
    for ax, topology in zip(axes[0], TOPOLOGIES):
        part = inst[inst["topology"] == topology]
        for i, level in enumerate(LEVELS):
            for (method, phase), dx in offsets.items():
                m = pick(part, method, phase=phase, level=level)["mlu"]
                q1, med, q3 = m.quantile([0.25, 0.5, 0.75])
                filled = phase == "po awarii"
                ax.plot([i + dx] * 2, [q1, q3], color=COLORS[method], lw=3, alpha=1 if filled else 0.55)
                ax.plot(i + dx, med, MARKERS[method], ms=9, color=COLORS[method],
                        mfc=COLORS[method] if filled else "white", mew=2,
                        label=f"{method}, {phase}" if i == 0 else None)
            o = pick(part, "optimum", level=level, phase="po awarii")["mlu"].median()
            ax.plot([i - 0.38, i + 0.38], [o, o], color=VIOLET, lw=1.4, ls=":",
                    label="optimum po awarii (mediana)" if i == 0 else None)
        ax.axhline(1, color=MUTED, ls="--", lw=1)
        ax.set_xticks(range(3), [f"ruch {lv}" for lv in LEVELS])
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        ax.set_title(topology, loc="left")
        ax.set_ylabel("MLU (mediana i rozstęp ćwiartkowy)")
    axes[0][0].legend(fontsize=7.5, loc="upper left")
    finish(fig, "Maksymalne wykorzystanie łącza przed awarią i po niej (przerywana linia = 100%)")
    report.save(fig, "m1_mlu.png", "MLU Dijkstry i ACO na trzech poziomach ruchu")

    fig, axes = panels(2, width=5.6, height=3.6, sharey=True)
    groups = [(lv, ph) for lv in LEVELS for ph in PHASES]
    for ax, topology in zip(axes[0], TOPOLOGIES):
        part = inst[inst["topology"] == topology]
        bars(ax, groups, lambda m, g, p=part: pick(p, m, level=g[0], phase=g[1]).no_overload.mean(),
             [f"{lv}\n{'przed' if ph == PHASES[0] else 'po'}" for lv, ph in groups])
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
        ax.set_title(topology, loc="left")
    axes[0][0].set_ylabel("instancje bez przeciążonego łącza")
    axes[0][1].legend(fontsize=8)
    finish(fig, "Odsetek instancji bez przeciążenia (poziom ruchu, przed / po awarii)")
    report.save(fig, "m2_bez_przeciazen.png", "Odsetek instancji bez przeciążenia")

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.7), layout="constrained")
    after = inst[inst["phase"] == "po awarii"]
    groups = [(t, lv) for t in TOPOLOGIES for lv in LEVELS]
    for ax, (column, label) in zip(axes, (("overloaded_edges", "przeciążone łącza (średnio)"),
                                          ("excess_mbps", "suma przeciążeń [Mb/s] (średnio)"))):
        bars(ax, groups, lambda m, g, c=column: pick(after, m, topology=g[0], level=g[1])[c].mean(),
             [f"{t}\n{lv}" for t, lv in groups])
        ax.set_ylabel(label)
    axes[0].legend(fontsize=8)
    finish(fig, "Przeciążenia po awarii: liczba łączy powyżej przepustowości i nadmiar ruchu")
    report.save(fig, "m3_przeciazenia.png", "Liczba i wielkość przeciążeń po awarii")

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 3.7), layout="constrained")
    ax = axes[0]
    main = inst[inst["level"] == MAIN_LEVEL]
    keys = [(t, ph) for t in TOPOLOGIES for ph in PHASES]
    for j, method in enumerate(["ACO", "optimum"]):
        ax.bar(np.arange(len(keys)) + (j - 0.5) * 0.36,
               [pick(main, method, topology=t, phase=ph).longer.mean() for t, ph in keys], width=0.34,
               color=COLORS[method], alpha=0.45 if method == "optimum" else 1,
               label=method + (" (odniesienie)" if j else ""))
    ax.set_xticks(range(len(keys)), [f"{t}\n{ph}" for t, ph in keys], fontsize=8.5)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:+.0%}")
    ax.set_ylabel("ważony koszt tras D względem Dijkstry")
    ax.set_title(f"Koszt tras (poziom {MAIN_LEVEL})", loc="left")
    ax.legend(fontsize=8)
    ax = axes[1]
    sel = raw[raw["level"] == MAIN_LEVEL]
    for k, topology in enumerate(TOPOLOGIES):
        d, a = pick(sel, "Dijkstra", topology=topology), pick(sel, "ACO", topology=topology)
        items = [("Dijkstra (20 przepływów)", d.total_time_ms, GRAY), ("trasy kandydackie (Yen)", a.candidate_time_ms,
                 MUTED), ("ACO: optymalizacja", a.optimization_time_ms, ORANGE), ("ACO: całość", a.total_time_ms, DARK)]
        for j, (label, series, color) in enumerate(items):
            ax.bar(k + (j - 1.5) * 0.2, series.median(), width=0.18, color=color, label=label if k == 0 else None)
    ax.set_yscale("log")
    ax.set_ylim(0.3, 2000)
    ax.set_xticks([0, 1], TOPOLOGIES)
    ax.set_ylabel("mediana czasu [ms] (skala log)")
    ax.set_title("Czas obliczeń (serwer, jeden proces)", loc="left")
    ax.legend(fontsize=8, ncol=2, loc="upper left")
    finish(fig, "Cena równoważenia obciążenia: dłuższe trasy i dodatkowe obliczenia")
    report.save(fig, "m4_koszt_i_czas.png", "Koszt tras i czas obliczeń")

    fig, ax = plt.subplots(figsize=(6.4, 3.8), layout="constrained")
    for (topology, phase), s in curve.groupby(level=[0, 1], sort=False):
        ax.plot(s.index.get_level_values(-1), 100 * s.values, color=ORANGE if topology == TOPOLOGIES[0] else DARK,
                ls="--" if phase == PHASES[0] else "-", marker="^", ms=4, label=f"{topology}, {phase}")
    ax.set_xscale("log")
    ax.set_xlabel("liczba skonstruowanych przydziałów (10 mrówek × 50 iteracji)")
    ax.set_ylabel("luka MLU do optimum [%] (średnia)")
    ax.legend(fontsize=8)
    finish(fig, f"Zbieżność ACO (poziom {MAIN_LEVEL})")
    report.save(fig, "m5_zbieznosc.png", "Zbieżność ACO")


def example_section(report, raw):
    """Deltacom, poziom bliskie, po awarii: scenariusz z medianą ilorazu MLU Dijkstry do MLU ACO (seed 0)."""
    topology = "Deltacom"
    sel = raw[(raw["topology"] == topology) & (raw["level"] == MAIN_LEVEL) & (raw["phase"] == "po awarii")]
    sel = sel[(sel["method"] == "Dijkstra") | (sel["seed"] == 0)]
    piv = sel.pivot_table(index="scenario", columns="method", values="mlu")
    gain = (piv["Dijkstra"] / piv["ACO"]).sort_values(kind="stable")
    name = gain.index[(len(gain) - 1) // 2]
    _, profile, units, edge = {s[0]: s for s in scenarios(topology)[0]}[name]
    graph = cached_topology(topology)
    inst = build_instance(without_edge(graph, edge), scaled(units, MULTIPLIERS[topology][MAIN_LEVEL]))
    sols = {"Dijkstra": shortest(inst),
            "ACO": AssignmentColony(inst, **ACO_CONFIG, ants=ANTS, iterations=ITERATIONS, seed=0).run()["solution"]}
    saved = sel[sel["scenario"] == name].set_index("method")["mlu_exact"]
    for method, sol in sols.items():
        if str(sol.mlu) != saved[method]:
            raise RuntimeError(f"{method}: odtworzone MLU {sol.mlu} różni się od zapisanego {saved[method]}")
    pos = {n: (graph.nodes[n]["lon"], graph.nodes[n]["lat"]) for n in graph}
    norm = Normalize(0, 1.5)
    fig, axes = panels(2, width=5.8, height=4.6)
    for ax, (method, sol) in zip(axes[0], sols.items()):
        ax.grid(False)
        ax.set_xticks([])
        ax.set_yticks([])
        util = {e: load / cap for e, load, cap in zip(inst.edges, sol.loads, inst.capacity)}
        for u, v in graph.edges:
            (x1, y1), (x2, y2) = pos[u], pos[v]
            if edge_key(u, v) == edge_key(*edge):
                ax.plot([x1, x2], [y1, y2], color="#c0392b", lw=1.2, ls=":")
                ax.plot((x1 + x2) / 2, (y1 + y2) / 2, "x", color="#c0392b", ms=9, mew=2.5)
                continue
            value = util[edge_key(u, v)]
            ax.plot([x1, x2], [y1, y2], color=LOAD_MAP(norm(min(value, 1.5))) if value > 0 else GRID,
                    lw=0.8 + 3 * min(value, 1.5), solid_capstyle="round", zorder=2)
        ax.scatter(*zip(*pos.values()), s=6, color=INK, zorder=3)
        ax.set_title(f"{method}: MLU {float(sol.mlu):.0%}, przeciążone łącza: {sol.overloaded}, "
                     f"nadmiar {sol.excess} Mb/s", loc="left", fontsize=10)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=LOAD_MAP)
    bar = fig.colorbar(sm, ax=axes[0].tolist(), shrink=0.8, label="wykorzystanie łącza (≥150% jednym kolorem)")
    bar.ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    finish(fig, f"Przykład: {topology}, {name}, ruch {MAIN_LEVEL}, po awarii (×: uszkodzone łącze)")
    report.save(fig, "m6_mapa_obciazen.png", "Przykładowy rozkład obciążenia łączy po awarii")
    report.add(f"Przykład wybrano regułą: {topology}, poziom {MAIN_LEVEL}, po awarii, scenariusz z medianą ilorazu "
               f"MLU Dijkstry do MLU ACO (seed 0) — {name}, profil {profile}. Przydziały odtworzono z zapisanego "
               "seeda i sprawdzono zgodność MLU z zapisanym wynikiem. Rysunek ilustruje wynik, nie zastępuje "
               "wyników zbiorczych.\n")


def analyze(results, out):
    out.mkdir(parents=True, exist_ok=True)
    raw, ref, archive = load(results)
    inst = per_instance(raw, ref)
    report = Report(out)
    setup_section(report, raw, ref)
    results_section(report, inst)
    time_section(report, raw)
    curve = convergence_section(report, raw)
    archive_section(report, archive, ref)
    report.add("## 6. Wykresy\n")
    figures(report, inst, raw, curve)
    example_section(report, raw)
    (out / "raport.md").write_text("\n".join(report.lines), encoding="utf-8")
    print(f"  {out / 'raport.md'}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=ROOT / "results")
    parser.add_argument("--out", type=Path, default=ROOT / "analysis" / "przeplywy")
    args = parser.parse_args(argv)
    analyze(args.results, args.out)


if __name__ == "__main__":
    main()
