import math

import pandas as pd
import pytest

from src.config import TOPOLOGIES
from src.experiments.aco_parameters import BASELINE as OFAT_BASELINE
from src.experiments.aco_parameters import build_scenarios, run_configuration
from src.experiments.aco_tuning import (BASELINE, GRID, OFAT_ROLE, PARAMS, config_name, grid_configurations, rank_configurations,
                                        measure_time, result_fields, run_task, select_configurations, split_pairs,
                                        summarize)
from src.experiments.analysis import bootstrap_mean, paired_difference
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.result import RouteResult
from src.structures_and_data.topology import load_topology


@pytest.mark.parametrize("topology", TOPOLOGIES)
def test_validation_pairs_are_new_also_when_reversed(topology):
    graph = load_topology(topology)
    tuning, validation = split_pairs(graph, 20, 30)
    assert tuning == sample_pairs(graph, 20, seed=0)
    assert len(validation) == 30
    assert not {frozenset(p) for p in tuning} & {frozenset(p) for p in validation}


def test_grid_has_unique_configurations_with_baseline_and_controls():
    configs = grid_configurations(GRID)
    names = [config_name(config) for config in configs]
    assert len(names) == len(set(names))
    assert BASELINE in configs
    assert [c["beta"] for c in configs if c["alpha"] == 0] == GRID["beta"]


def test_missing_route_counts_as_failure():
    history = [{"iteration": 0, "best_cost": None, "best_path": None}]
    fields = result_fields(RouteResult(None, math.inf, 1.0, history), optimal_cost=10.0)
    assert fields["within_5"] is False and fields["optimal"] is False and fields["found"] is False
    assert fields["within_5_at_1"] is False


def run_small(with_cold):
    graph = load_topology("Geant2010")
    pairs = sample_pairs(graph, 3, seed=0)
    scenarios, _ = build_scenarios(graph, "Geant2010", 3, pairs=pairs)
    source, target = scenarios[0]["source"], scenarios[0]["target"]
    own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
    rows = run_task(("Geant2010", source, target, own, BASELINE, [0, 1], with_cold))
    return graph, own, rows


def test_task_runs_every_phase_and_is_repeatable():
    _, scenarios, rows = run_small(with_cold=True)
    phases = [row["phase"] for row in rows]
    assert phases.count("before") == 2
    assert phases.count("after_warm") == phases.count("after_cold") == 2 * len(scenarios)
    assert rows == run_small(with_cold=True)[2]


def test_warm_reroute_matches_aco_parameters():
    """Trening raz na parę i kopiowanie feromonów daje to samo co osobny trening dla każdej awarii."""
    graph, scenarios, rows = run_small(with_cold=False)
    for scenario in scenarios:
        for seed in (0, 1):
            expected = run_configuration(graph, scenario, OFAT_BASELINE, seed)
            row = next(r for r in rows if r["phase"] == "after_warm" and r["seed"] == seed
                       and r["failure_kind"] == scenario["failure_kind"])
            # aco_parameters liczy 100 iteracji po awarii, strojenie 50, więc porównujemy wspólne punkty
            for checkpoint in (10, 20, 50):
                ratio = expected[f"cost_ratio_at_{checkpoint}"]
                assert row[f"within_5_at_{checkpoint}"] == (ratio is not None and ratio <= 1.05)


def failures_by_run(rows):
    return {(row["seed"], row["failure_kind"], row["phase"]): (row["scenario_id"], row["failed_element"])
            for row in rows if row["phase"] != "before"}


def test_all_configurations_and_warm_cold_share_the_failure():
    graph, scenarios, base_rows = run_small(with_cold=True)
    source, target = scenarios[0]["source"], scenarios[0]["target"]
    other = {"alpha": 0.25, "beta": 0.5, "rho": 0.3, "q": 0.01}
    other_rows = run_task(("Geant2010", source, target, scenarios, other, [0, 1], True))
    assert failures_by_run(base_rows) == failures_by_run(other_rows)

    expected = {s["failure_kind"]: (s["scenario_id"], s["failed_element"]) for s in scenarios}
    for (_, kind, phase), failure in failures_by_run(base_rows).items():
        assert phase in ("after_warm", "after_cold")
        assert failure == expected[kind]
    assert all(row["failure_source"] == "dijkstra_fixed" for row in base_rows if row["phase"] != "before")


def test_time_measurement_uses_the_same_failure_for_every_role():
    graph = load_topology("Ans")
    pairs = sample_pairs(graph, 3, seed=0)
    selected = {"bazowa": BASELINE, "inna": {"alpha": 0.5, "beta": 0.5, "rho": 0.1, "q": 0.01}}
    times = measure_time(selected, {"Ans": pairs}, [0, 1])
    scenarios, _ = build_scenarios(graph, "Ans", len(pairs), failure_kinds=("edge",), pairs=pairs)
    expected = {(s["source"], s["target"]): (s["scenario_id"], s["failed_element"]) for s in scenarios}

    after = times[times["phase"] == "after_warm"]
    assert len(after) == len(scenarios) * len(selected) * 2
    assert (after["failure_source"] == "dijkstra_fixed").all()
    for (source, target), group in after.groupby(["source", "target"]):
        assert set(zip(group["scenario_id"], group["failed_element"])) == {expected[source, target]}
    assert len(times[times["phase"] == "before"]) == len(after)


def test_selection_keeps_aco_and_control_separate():
    configs = [BASELINE, {**BASELINE, "q": 0.01}, {**BASELINE, "alpha": 0.0}]
    scores = [0.2, 0.6, 0.9]
    raw = pd.DataFrame([
        {"topology": "Ans", "phase": phase, "config": config_name(config), **config, "found": True,
         "within_5": score, "optimal": score, "cost_ratio": 1.0}
        for config, score in zip(configs, scores) for phase in ("before", "after_warm")])
    ofat = {**BASELINE, "beta": 1.0, "reroute_ants": 10, "config": "beta=1.0"}
    selected = select_configurations(rank_configurations(summarize(raw)), ofat)
    assert selected[OFAT_ROLE] == {**BASELINE, "beta": 1.0}
    assert selected["nastrojone ACO"] == {name: configs[1][name] for name in PARAMS}
    assert selected["bez feromonu"]["alpha"] == 0
    same_beta = selected["bez feromonu, to samo beta"]
    assert same_beta["alpha"] == 0 and same_beta["beta"] == selected["nastrojone ACO"]["beta"]


def test_bootstrap_resamples_pairs_and_ignores_direction():
    # dwie pary (jedna zapisana w obu kierunkach), w każdej identyczne wyniki
    frame = pd.DataFrame({"source": ["1", "2", "3", "3"], "target": ["2", "1", "4", "4"], "ok": [1, 1, 0, 0]})
    mean, low, high = bootstrap_mean(frame, "ok")
    assert (mean, low, high) == (0.5, 0.0, 1.0)


def test_paired_difference_uses_matching_runs():
    keys = ["source", "target", "seed"]
    left = pd.DataFrame({"source": "1", "target": "2", "seed": [0, 1], "within_5": [True, True]})
    right = pd.DataFrame({"source": "1", "target": "2", "seed": [1, 0], "within_5": [True, False]})
    assert paired_difference(left, right, keys)[0] == 0.5


def test_time_measurement_follows_the_validation_protocol():
    """Po awarii czas mierzymy na tym samym przebiegu co jakość w walidacji (seed 1000 + seed)."""
    graph = load_topology("Ans")
    pairs = sample_pairs(graph, 3, seed=0)
    config = {"alpha": 0.5, "beta": 0.5, "rho": 0.1, "q": 0.01}
    times = measure_time({"rola": config}, {"Ans": pairs}, [0, 1])
    scenarios, _ = build_scenarios(graph, "Ans", len(pairs), pairs=pairs)
    for scenario in (s for s in scenarios if s["failure_kind"] == "edge"):
        source, target = scenario["source"], scenario["target"]
        rows = run_task(("Ans", source, target, [scenario], config, [0, 1], False))
        for seed in (0, 1):
            for phase in ("before", "after_warm"):
                expected = next(r for r in rows if r["seed"] == seed and r["phase"] == phase)
                measured = times[(times["source"] == source) & (times["target"] == target)
                                 & (times["seed"] == seed) & (times["phase"] == phase)].iloc[0]
                for field in ("found", "within_5", "stable_iteration", "max_iterations"):
                    assert measured[field] == expected[field] or (pd.isna(measured[field])
                                                                  and pd.isna(expected[field])), (phase, field)
                assert measured["cost_ratio"] == pytest.approx(expected["cost_ratio"], nan_ok=True)
