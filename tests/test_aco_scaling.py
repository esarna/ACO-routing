"""Skalowalność na większych topologiach (src/experiments/aco_scaling.py)."""
import pandas as pd
import pytest

from src.experiments import aco_scaling as scaling
from src.experiments import aco_tuning as tuning
from src.experiments.aco_multi_failure import FINAL_CONFIG, N_PAIRS, N_TUNING_PAIRS
from src.experiments.aco_parameters import build_scenarios

TOPOLOGY = "Ans"
SEEDS = [0, 1]


def validation_pairs(topology=TOPOLOGY, n=2):
    return tuning.split_pairs(tuning.cached_topology(topology), N_TUNING_PAIRS, N_PAIRS)[1][:n]


@pytest.fixture(scope="module")
def experiment(tmp_path_factory):
    out = tmp_path_factory.mktemp("scaling")
    return out, scaling.run_experiment(out, {TOPOLOGY: validation_pairs()}, SEEDS)


def test_reference_budget_repeats_validation_protocol():
    """Budżet referencyjny to dokładnie run_task z walidacji strojenia (te same trasy przed i po awarii)."""
    graph = tuning.cached_topology("Geant2010")
    source, target = validation_pairs("Geant2010", 2)[1]
    scenarios, _ = build_scenarios(graph, "Geant2010", N_PAIRS, pairs=validation_pairs("Geant2010", N_PAIRS))
    own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
    ours = pd.DataFrame(scaling.run_pair(("Geant2010", 1, source, target, own, [3])))
    ours = ours[ours["budget"] == "ref"]
    theirs = pd.DataFrame(tuning.run_task(("Geant2010", source, target, own, FINAL_CONFIG, [3], True)))
    key = ["phase", "failure_kind"]
    merged = ours.merge(theirs, on=key, suffixes=("", "_c"), validate="one_to_one")
    assert len(merged) == len(theirs) == 1 + 2 * len(own)
    for column in ("cost_ratio", "stable_iteration", "within_5"):
        assert merged[column].tolist() == pytest.approx(merged[f"{column}_c"].tolist())


def test_both_budgets_complete_and_valid(experiment):
    _, raw = experiment
    assert set(raw["budget"]) == {"ref", "x4"}
    x4 = raw[raw["budget"] == "x4"]
    assert set(x4.loc[x4["phase"] == "before", "constructions"]) == {4000}
    assert set(x4.loc[x4["phase"] != "before", "constructions"]) == {2000}
    assert x4["within_5_at_100"].notna().all()
    assert raw["route_valid"].eq(raw["found"]).all()
    assert (raw["max_iterations"] == raw["iterations"]).all()
    # ta sama awaria w obu budżetach i obu wariantach
    after = raw[raw["phase"] != "before"]
    assert after.groupby(["source", "target", "failure_kind"])["scenario_id"].nunique().eq(1).all()


def test_resume_skips_saved_part(experiment, capsys):
    out, raw = experiment
    again = scaling.run_experiment(out, {TOPOLOGY: validation_pairs()}, SEEDS, resume=True)
    assert "gotowe, pomijam" in capsys.readouterr().out
    pd.testing.assert_frame_equal(again, raw)


def test_hyperedge_columns():
    hyper = scaling.hyperedge_nodes("Cogentco")
    assert len(hyper) == 11 and not scaling.hyperedge_nodes("Ans")
    node = next(iter(hyper))
    assert scaling.inner_hyperedges(["a", node, "b"], hyper) == 1
    assert scaling.inner_hyperedges([node, "b"], hyper) == 0
    assert scaling.inner_hyperedges(None, hyper) is None
