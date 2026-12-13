"""Eksperyment liczebności kolonii i podziału budżetu (src/experiments/aco_colony.py)."""
import networkx as nx
import pandas as pd
import pytest

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.experiments import aco_colony as colony
from src.experiments import aco_tuning as tuning
from src.experiments.aco_multi_failure import FINAL_CONFIG, N_PAIRS, N_TUNING_PAIRS
from src.structures_and_data.topology import load_topology

TOPOLOGY = "Ans"
SEEDS = [0, 1]


def validation_pairs(n=3):
    return tuning.split_pairs(load_topology(TOPOLOGY), N_TUNING_PAIRS, N_PAIRS)[1][:n]


@pytest.fixture(scope="module")
def experiment(tmp_path_factory):
    out = tmp_path_factory.mktemp("colony")
    raw, times = colony.run_experiment(out, {TOPOLOGY: validation_pairs()}, SEEDS, [0])
    return out, raw, times


def test_design_matches_the_three_questions():
    assert all(ants * iterations == 500 for ants, iterations in colony.FIXED_BUDGET)
    assert [ants for ants, _ in colony.ANTS_AFTER] == [5, 10, 20, 40]
    assert all(iterations == 50 for _, iterations in colony.ANTS_AFTER)
    assert colony.PRE_SIZES == (5, 10, 20, 40) and colony.PRE_ITERATIONS == 50
    assert (colony.REFERENCE_PRE, colony.REFERENCE_POST) == ((tuning.PRE_ANTS, tuning.PRE_ITERATIONS),
                                                             (tuning.REROUTE_ANTS, tuning.REROUTE_ITERATIONS))
    # warm 20x50 -> każdy budżet po awarii; pozostałe liczebności przed awarią tylko z budżetem 10x50
    warm = set(colony.WARM_RUNS)
    assert {(20, budget) for budget in colony.POST_BUDGETS} <= warm
    assert {(ants, (10, 50)) for ants in colony.PRE_SIZES} <= warm
    assert len(warm) == len(colony.WARM_RUNS) == len(colony.POST_BUDGETS) + 3


def test_reference_variant_reproduces_stage_c_validation(experiment):
    _, raw, _ = experiment
    validation = pd.DataFrame(tuning.run_configurations(
        [FINAL_CONFIG], {TOPOLOGY: validation_pairs()}, SEEDS, workers=1, with_cold=True, label="test"))
    validation["role"] = "nastrojone ACO"
    report = colony.check_reference(raw, validation)
    for phase in ("before", "after_warm", "after_cold"):
        assert report[phase]["rows"] > 0
        assert report[phase] == {**report[phase], "unmatched": 0, "differences": 0}


def test_every_variant_uses_the_same_failure_scenarios(experiment):
    _, raw, _ = experiment
    after = raw[raw["phase"] != "before"]
    per_variant = after.groupby("variant").apply(
        lambda g: frozenset(zip(g["seed"], g["scenario_id"], g["optimal_cost"])), include_groups=False)
    assert per_variant.nunique() == 1
    assert set(after["failure_kind"]) == {"edge", "node"}
    assert (after["failure_source"] == "dijkstra_fixed").all()


def test_results_are_complete_and_budgets_are_recorded(experiment):
    _, raw, _ = experiment
    assert set(raw["variant"]) == ({colony.before_variant(a) for a in colony.PRE_SIZES}
                                   | {colony.warm_variant(a, b) for a, b in colony.WARM_RUNS}
                                   | {colony.cold_variant(b) for b in colony.POST_BUDGETS})
    assert (raw["constructions"] == raw["ants"] * raw["iterations"]).all()
    assert (raw["max_iterations"] == raw["iterations"]).all()
    assert raw.loc[raw["phase"] == "before", "pre_ants"].eq(raw.loc[raw["phase"] == "before", "ants"]).all()
    assert raw.loc[raw["phase"] == "after_cold", "pre_ants"].isna().all()


def test_routes_and_costs_are_valid_on_the_damaged_graph(experiment):
    _, raw, _ = experiment
    graph = load_topology(TOPOLOGY)
    found = raw[raw["found"]]
    assert (found["cost_ratio"] >= 1 - 1e-9).all()
    assert found["cost"].tolist() == pytest.approx((found["cost_ratio"] * found["optimal_cost"]).tolist())
    assert raw.loc[~raw["found"], "within_5"].eq(False).all()          # brak trasy = porażka
    assert ((raw["within_5"]) == (raw["cost_ratio"] <= tuning.WITHIN)).all()
    # optimum po awarii = Dijkstra na zwykłej kopii grafu bez uszkodzonego elementu
    for _, row in raw[raw["phase"] == "after_cold"].drop_duplicates("scenario_id").iterrows():
        copy = nx.Graph(graph)
        element = row["scenario_id"].rsplit(":", 1)[1]
        if row["failure_kind"] == "edge":
            copy.remove_edge(*element.split("-"))
        else:
            copy.remove_node(element)
        assert nx.dijkstra_path_length(copy, row["source"], row["target"]) == pytest.approx(row["optimal_cost"])


def test_improvements_reconstruct_the_convergence_curve(experiment):
    _, raw, _ = experiment
    for _, row in raw.sample(40, random_state=0).iterrows():
        steps = [] if pd.isna(row["improvements"]) else [s.split(":") for s in row["improvements"].split(";")]
        iterations = [int(i) for i, _ in steps]
        ratios = [float(r) for _, r in steps]
        assert iterations == sorted(iterations) and ratios == sorted(ratios, reverse=True)
        if row["found"]:
            assert ratios[-1] == pytest.approx(row["cost_ratio"])
            assert iterations[0] == row["first_route_iteration"]
            assert iterations[-1] <= row["stable_iteration"]
        for checkpoint in tuning.CHECKPOINTS:
            if checkpoint <= row["iterations"]:
                best = min([r for i, r in zip(iterations, ratios) if i <= checkpoint], default=None)
                assert bool(row[f"within_5_at_{checkpoint}"]) == (best is not None and best <= tuning.WITHIN)


def test_warm_starts_from_trained_pheromone_and_cold_from_scratch(monkeypatch):
    source, target = validation_pairs(1)[0]
    graph = tuning.cached_topology(TOPOLOGY)          # ten sam obiekt, którego używa run_pair
    calls = []
    original_reroute, original_find = AntColonyRouteFinder.reroute, AntColonyRouteFinder.find_route

    def reroute(self, new_graph, *args):
        calls.append(("warm", self.graph is graph, dict(self.pheromones)))
        self._rerouting = True
        return original_reroute(self, new_graph, *args)

    def find_route(self, start, target_, num_ants=20, num_iterations=50):
        if self.graph is not graph and not getattr(self, "_rerouting", False):
            fresh = AntColonyRouteFinder(self.graph, seed=0, **FINAL_CONFIG).pheromones
            calls.append(("cold", self.pheromones == fresh, None))
        return original_find(self, start, target_, num_ants, num_iterations)

    monkeypatch.setattr(AntColonyRouteFinder, "reroute", reroute)
    monkeypatch.setattr(AntColonyRouteFinder, "find_route", find_route)
    scenarios = tuning.build_scenarios(graph, TOPOLOGY, 1, pairs=[(source, target)])[0]
    colony.run_pair((TOPOLOGY, 0, source, target, scenarios, [0], False))
    warm = [c for c in calls if c[0] == "warm"]
    cold = [c for c in calls if c[0] == "cold"]
    assert len(warm) == len(scenarios) * len(colony.WARM_RUNS)
    assert all(on_graph for _, on_graph, _ in warm)
    initial = AntColonyRouteFinder(graph, seed=0, **FINAL_CONFIG).pheromones
    assert all(pheromones != initial for _, _, pheromones in warm)      # feromon po treningu, nie startowy
    assert cold and all(fresh for _, fresh, _ in cold)


def test_pre_colony_size_changes_warm_but_not_cold(experiment):
    _, raw, _ = experiment
    warm = raw[raw["variant"].str.endswith("|warm10x50")]
    assert warm["pre_ants"].nunique() == len(colony.PRE_SIZES)
    cold = raw[raw["variant"] == colony.cold_variant((10, 50))]
    # cold nie zależy od fazy przed awarią: jeden przebieg na scenariusz i seed
    assert not cold.duplicated(["scenario_id", "seed"]).any()


def test_time_rows_repeat_the_quality_runs(experiment):
    _, raw, times = experiment
    assert set(times["seed"]) == {0}
    assert colony.check_time_rows(raw, times) == {"rows": len(times), "unmatched": 0, "differences": 0}
    for column in ("time_ms", "total_time_ms", "first_route_time_ms", "dijkstra_time_ms"):
        assert column in times
    after = times[times["phase"] != "before"]
    assert after["dijkstra_copy_time_ms"].notna().all()
    assert "total_time_ms" not in raw           # równoległe procesy: bez czasów w części jakościowej


def test_reproducible_and_independent_of_workers(experiment, tmp_path):
    _, raw, _ = experiment
    again, _ = colony.run_experiment(tmp_path, {TOPOLOGY: validation_pairs()}, SEEDS, [0], workers=2)
    pd.testing.assert_frame_equal(raw.reset_index(drop=True), again.reset_index(drop=True))


def test_resume_skips_complete_parts(experiment, capsys):
    out, raw, _ = experiment
    again, _ = colony.run_experiment(out, {TOPOLOGY: validation_pairs()}, SEEDS, [0], resume=True)
    assert capsys.readouterr().out.count("gotowe, pomijam") == 2
    pd.testing.assert_frame_equal(raw, again)
