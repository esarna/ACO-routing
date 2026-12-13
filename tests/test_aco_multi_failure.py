"""Eksperyment trzech kolejnych awarii łączy (src/experiments/aco_multi_failure.py)."""
import networkx as nx
import pandas as pd
import pytest

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.experiments import aco_multi_failure as multi
from src.experiments import aco_tuning as tuning
from src.experiments.aco_parameters import FAILURE_SEED, build_scenarios
from src.structures_and_data.result import RouteResult
from src.structures_and_data.topology import load_topology

TOPOLOGY = "Ans"
SEEDS = [0, 1]


def validation_pairs(n=3):
    return tuning.split_pairs(load_topology(TOPOLOGY), multi.N_TUNING_PAIRS, multi.N_PAIRS)[1][:n]


def run_pair(index=0, seeds=SEEDS):
    source, target = validation_pairs(index + 1)[index]
    rows, sequence = multi.run_sequence((TOPOLOGY, index, source, target, seeds))
    return pd.DataFrame(rows), pd.DataFrame(sequence)


def without_times(frame):
    return frame.drop(columns=[c for c in frame.columns if c.endswith("_ms")])


@pytest.fixture(scope="module")
def experiment(tmp_path_factory):
    out = tmp_path_factory.mktemp("multi")
    raw, sequences = multi.run_experiment(out, {TOPOLOGY: validation_pairs()}, SEEDS)
    return out, raw, sequences


def ring_with_tail():
    """Cykl 0-1-2-3-0 (każde łącze można uszkodzić raz) i łącze-most 3-4 do celu 4."""
    graph = nx.Graph()
    for u, v, w in [("0", "1", 1), ("1", "2", 1), ("2", "3", 1), ("0", "3", 5), ("3", "4", 1)]:
        graph.add_edge(u, v, weight=w)
    return graph


# --- sekwencja awarii --------------------------------------------------------------------------

def test_sequence_is_deterministic():
    graph = load_topology(TOPOLOGY)
    source, target = validation_pairs(1)[0]
    first = multi.failure_sequence(graph, source, target, FAILURE_SEED)
    second = multi.failure_sequence(load_topology(TOPOLOGY), source, target, FAILURE_SEED)
    assert [p["failed_edges"] for p in first[0]] == [p["failed_edges"] for p in second[0]]
    assert first[1] == second[1]


def test_failures_accumulate_and_optimum_is_recomputed_on_the_damaged_graph():
    graph = load_topology(TOPOLOGY)
    for index, (source, target) in enumerate(validation_pairs()):
        phases, status = multi.failure_sequence(graph, source, target, FAILURE_SEED + index)
        assert status == "complete" and len(phases) == multi.N_FAILURES + 1
        for previous, current in zip(phases, phases[1:]):
            assert current["failed_edges"] == (*previous["failed_edges"], current["failed_edge"])
            # awaria k leży na trasie Dijkstry po awariach 1..k-1
            assert nx.is_path(graph, previous["optimum"].path)
            assert current["failed_edge"] in {tuple(sorted(e)) for e in zip(previous["optimum"].path,
                                                                             previous["optimum"].path[1:])}
            copy = nx.Graph(graph)
            copy.remove_edges_from(current["failed_edges"])
            assert dijkstra(copy, source, target).cost == pytest.approx(current["optimum"].cost)


def test_first_failure_is_the_validation_edge_failure():
    graph = load_topology(TOPOLOGY)
    pairs = validation_pairs()
    scenarios, _ = build_scenarios(graph, TOPOLOGY, len(pairs), failure_kinds=("edge",), pairs=pairs)
    for index, (source, target) in enumerate(pairs):
        phases, _ = multi.failure_sequence(graph, source, target, FAILURE_SEED + index)
        expected = [s["failed_element"] for s in scenarios if (s["source"], s["target"]) == (source, target)]
        assert [phases[1]["failed_edge"]] == expected


def test_cut_edges_are_rejected_and_sequence_stops_without_disconnecting():
    phases, status = multi.failure_sequence(ring_with_tail(), "0", "4", 0)
    # z celu 4 prowadzi tylko most 3-4; cykl daje jedną zapasową drogę, więc po jednej awarii cyklu
    # każde łącze trasy odcina cel i sekwencja się kończy
    assert status == "no_next_failure"
    assert len(phases) == 2
    assert all(("3", "4") not in p["failed_edges"] for p in phases)
    rows = multi.sequence_rows("test", 0, "0", "4", phases, status, ring_with_tail())
    assert not any(row["disconnected"] for row in rows)
    assert rows[1]["rejected_cut_edges"] in ("", "3-4")      # most mógł zostać odrzucony przed awarią 1


def test_every_run_of_a_pair_has_the_same_failures(experiment):
    _, raw, sequences = experiment
    after = raw[raw["variant"] != "before"]
    per_phase = after.groupby(["source", "target", "failure_number"])["failed_edges"].nunique()
    assert (per_phase == 1).all()
    # warm i cold w każdej fazie: ta sama awaria, optimum i liczba faz
    pivot = after.pivot_table(index=["source", "target", "seed", "failure_number"], columns="variant",
                              values="optimal_cost", aggfunc="first")
    assert pivot["warm"].equals(pivot["cold"])
    assert len(sequences) == len(validation_pairs()) * (multi.N_FAILURES + 1)


# --- warm i cold ---------------------------------------------------------------------------------

def test_phase_one_repeats_the_validation_protocol():
    raw, _ = run_pair()
    graph = load_topology(TOPOLOGY)
    pairs = validation_pairs(1)
    scenarios, _ = build_scenarios(graph, TOPOLOGY, 1, failure_kinds=("edge",), pairs=pairs)
    reference = pd.DataFrame(tuning.run_task((TOPOLOGY, *pairs[0], scenarios, multi.FINAL_CONFIG, SEEDS, True)))
    columns = ["seed", "found", "cost_ratio", "within_5", "stable_iteration", "adaptation_iteration"]
    for old, new in (("before", "before"), ("after_warm", "failure_1_warm"), ("after_cold", "failure_1_cold")):
        left = reference[reference["phase"] == old][columns].reset_index(drop=True)
        right = raw[raw["phase"] == new][columns].reset_index(drop=True)
        pd.testing.assert_frame_equal(left, right, check_dtype=False)


def test_warm_keeps_pheromone_and_cold_starts_from_scratch(monkeypatch):
    seen = []
    original_reroute, original_find = AntColonyRouteFinder.reroute, AntColonyRouteFinder.find_route

    def reroute(self, new_graph, *args, **kwargs):
        seen.append(("reroute", id(self), dict(self.pheromones), new_graph))
        result = original_reroute(self, new_graph, *args, **kwargs)
        seen.append(("after", id(self), dict(self.pheromones), new_graph))
        return result

    def find_route(self, *args, **kwargs):
        seen.append(("find", id(self), dict(self.pheromones), self.graph))
        return original_find(self, *args, **kwargs)

    monkeypatch.setattr(AntColonyRouteFinder, "reroute", reroute)
    monkeypatch.setattr(AntColonyRouteFinder, "find_route", find_route)
    run_pair(seeds=[0])

    reroutes = [item for item in seen if item[0] == "reroute"]
    afters = [item for item in seen if item[0] == "after"]
    assert len(reroutes) == multi.N_FAILURES and len({item[1] for item in reroutes}) == 1   # jeden obiekt warm
    for previous, current in zip(afters, reroutes[1:]):
        assert current[2] == previous[2]            # warm zaczyna fazę ze stanem z końca poprzedniej
    for _, _, pheromones, graph in afters:
        assert all(graph.has_edge(u, v) for u, v in pheromones)   # bez feromonu na uszkodzonych łączach

    # cold: osobny obiekt w każdej fazie, z feromonem początkowym dla grafu po awariach
    finds = [item for item in seen if item[0] == "find"]
    colds = [item for item in finds[1:] if item[1] not in {r[1] for r in reroutes}]
    assert len(colds) == multi.N_FAILURES
    for _, _, pheromones, graph in colds:
        assert pheromones == AntColonyRouteFinder(graph).pheromones


def test_cold_phase_equals_a_fresh_colony_on_the_damaged_graph():
    raw, sequences = run_pair(seeds=[0])
    graph = load_topology(TOPOLOGY)
    source, target = validation_pairs(1)[0]
    phases, _ = multi.failure_sequence(graph, source, target, FAILURE_SEED)
    for k in range(1, multi.N_FAILURES + 1):
        view = nx.restricted_view(graph, [], phases[k]["failed_edges"])
        fresh = AntColonyRouteFinder(view, seed=1000 * k, **multi.FINAL_CONFIG).find_route(
            source, target, tuning.REROUTE_ANTS, tuning.REROUTE_ITERATIONS)
        row = raw[raw["phase"] == f"failure_{k}_cold"].iloc[0]
        assert row["path"] == multi.path_text(fresh.path)


def test_previous_route_survival_is_checked_the_same_way_for_both_variants(experiment):
    _, raw, _ = experiment
    graph = load_topology(TOPOLOGY)
    raw = raw.sort_values(["source", "target", "seed", "failure_number"])
    for (source, target, seed), group in raw.groupby(["source", "target", "seed"]):
        before = group[group["variant"] == "before"].iloc[0]
        for variant in ("warm", "cold"):
            previous = before["path"]
            for row in group[group["variant"] == variant].itertuples():
                failed = [tuple(e.split("-")) for e in row.failed_edges.split(";")]
                view = nx.restricted_view(graph, [], failed)
                survived = isinstance(previous, str) and nx.is_path(view, previous.split(">"))
                assert row.previous_route_survived == survived
                assert row.failure_hit_previous_route == (isinstance(previous, str) and not survived)
                if not survived:
                    assert not row.previous_route_within_5
                previous = row.path


def test_previous_route_fields():
    graph = ring_with_tail()
    view = nx.restricted_view(graph, [], [("0", "1")])
    hit = multi.previous_route_fields(["0", "1", "2"], view, 2.0)
    assert hit["failure_hit_previous_route"] and not hit["previous_route_survived"]
    kept = multi.previous_route_fields(["0", "3", "4"], view, 6.0)
    assert kept["previous_route_survived"] and kept["previous_route_cost_ratio"] == pytest.approx(1.0)
    assert kept["previous_route_within_5"]
    assert not multi.previous_route_fields(None, view, 6.0)["failure_hit_previous_route"]


def test_no_aco_route_counts_as_failure_while_target_is_reachable(monkeypatch):
    def no_route(self, start, target, num_ants=10, num_iterations=10):
        history = [{"iteration": i, "best_cost": None, "best_path": None, "time_ms": 0.1 * (i + 1)}
                   for i in range(num_iterations)]
        return RouteResult(path=None, cost=float("inf"), time=1.0, history=history)

    monkeypatch.setattr(AntColonyRouteFinder, "reroute", lambda self, g, *a, **k: no_route(self, *a, **k))
    original = AntColonyRouteFinder.find_route
    monkeypatch.setattr(AntColonyRouteFinder, "find_route",
                        lambda self, s, t, num_ants=20, num_iterations=50:
                        original(self, s, t, num_ants, num_iterations) if num_ants == tuning.PRE_ANTS
                        else no_route(self, s, t, num_ants, num_iterations))
    raw, _ = run_pair(seeds=[0])
    after = raw[raw["variant"] != "before"]
    assert len(after) == 2 * multi.N_FAILURES
    assert not after["found"].any() and not after["within_5"].any()
    assert after["cost_ratio"].isna().all() and not after["disconnected"].any()
    # po fazie bez trasy nie ma czego "uszkodzić": poprzednia trasa nie istnieje
    later = after[after["failure_number"] > 1]
    assert not later["failure_hit_previous_route"].any() and not later["previous_route_survived"].any()


# --- cały eksperyment ----------------------------------------------------------------------------

def test_experiment_is_complete_and_valid(experiment):
    out, raw, sequences = experiment
    n_runs = len(validation_pairs()) * len(SEEDS)
    assert (raw["variant"] == "before").sum() == n_runs
    assert len(raw) == n_runs * (1 + 2 * multi.N_FAILURES)
    assert not raw.duplicated(["source", "target", "seed", "phase"]).any()
    assert raw.loc[raw["found"], "route_valid"].all()
    assert (raw["within_5"] == (raw["cost_ratio"] <= tuning.WITHIN)).all()
    saved = pd.read_csv(out / "aco_multi_failure_raw.csv", dtype={"source": str, "target": str})
    assert len(saved) == len(raw)
    assert (out / "aco_multi_failure_parts" / f"raw_{TOPOLOGY}.json").exists()


def test_experiment_is_reproducible_and_does_not_depend_on_workers(experiment, tmp_path):
    out, raw, _ = experiment
    again, _ = multi.run_experiment(tmp_path, {TOPOLOGY: validation_pairs()}, SEEDS, workers=2)
    pd.testing.assert_frame_equal(without_times(raw), without_times(again))


def test_resume_skips_a_complete_part(experiment, tmp_path, monkeypatch):
    out, raw, _ = experiment
    calls = []
    monkeypatch.setattr(multi, "run_topology", lambda *args: calls.append(args))
    again, _ = multi.run_experiment(out, {TOPOLOGY: validation_pairs()}, SEEDS, resume=True)
    assert calls == []
    pd.testing.assert_frame_equal(without_times(raw), without_times(again))


def test_seeds_change_aco_but_not_failures():
    raw, _ = run_pair(seeds=[0, 1, 2])
    after = raw[raw["variant"] != "before"]
    assert after.groupby("failure_number")["failed_edges"].nunique().eq(1).all()
    # seedy rzeczywiście zmieniają przebieg ACO (inaczej test niczego by nie sprawdzał)
    assert raw.groupby("phase")["path"].nunique().gt(1).any() or raw["stable_iteration"].nunique() > 1
