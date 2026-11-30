import os

import pytest

from src.algorithms.dijkstra.dijkstra import dijkstra
from src.simulation import run_scenario
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology
from src.visualization.frames import dijkstra_trace, simulate

SCENARIOS = [("Geant2010", "0", "20", "edge"), ("Geant2010", "16", "25", "node")]


@pytest.mark.parametrize("topology, source, target, failure_kind", SCENARIOS)
def test_frames_match_run_scenario(topology, source, target, failure_kind):
    graph = load_topology(topology)
    sim = simulate(graph, source, target, failure_kind, seed=0)
    rows = {(r["algorithm"], r["phase"]): r for r in run_scenario(graph, topology, source, target, failure_kind, seed=0)}

    assert [f.iteration for f in sim.frames_before()] == list(range(51))
    assert [f.iteration for f in sim.frames_after()] == list(range(11))
    assert sim.failed_element == rows[("dijkstra", "before")]["failed_element"]
    assert sim.frames_before()[-1].best_path == rows[("aco", "before")]["path"]
    assert sim.frames_after()[-1].best_path == rows[("aco", "after")]["path"]
    assert sim.frames_after()[-1].route_survived == rows[("aco", "after")]["route_survived"]
    for phase, frames, limit in (("before", sim.frames_before(), 50), ("after", sim.frames_after(), 10)):
        assert frames[-1].stable_iteration == rows[("aco", phase)]["stable_iteration"]
        assert rows[("aco", phase)]["max_iterations"] == limit
    assert sim.dijkstra_after.cost == rows[("dijkstra", "after")]["cost"]


@pytest.mark.parametrize("topology", ["Ans", "Geant2010"])
def test_dijkstra_trace_ends_with_same_route_as_dijkstra(topology):
    graph = load_topology(topology)
    for source, target in sample_pairs(graph, n_pairs=30, seed=0):
        trace = dijkstra_trace(graph, source, target)
        last = trace.steps[-1]
        assert last.current == target
        prev = {v: p for p, v in last.tree}
        path = [target]
        while path[-1] != source:
            path.append(prev[path[-1]])
        assert path[::-1] == dijkstra(graph, source, target).path
        assert trace.steps[0].current is None and trace.steps[0].frontier == {source}
        visited = [step.current for step in trace.steps[1:]]
        assert len(visited) == len(set(visited))


@pytest.mark.parametrize("topology, source, target, failure_kind", SCENARIOS)
def test_ticks_cover_both_algorithms(topology, source, target, failure_kind):
    sim = simulate(load_topology(topology), source, target, failure_kind, seed=0)
    for phase, frames in (("before", sim.frames_before()), ("after", sim.frames_after())):
        ticks = [t for t in sim.ticks if t.phase == phase]
        assert len(ticks) == max(len(sim.trace(phase).steps), len(frames))
        assert ticks[-1].dijkstra_step == len(sim.trace(phase).steps) - 1
        assert sim.frames[ticks[-1].aco_frame] is frames[-1]
    assert sim.ticks[sim.failure_tick()].phase == "after"


@pytest.mark.parametrize("topology, source, target, failure_kind", SCENARIOS)
def test_best_cost_never_increases_within_phase(topology, source, target, failure_kind):
    sim = simulate(load_topology(topology), source, target, failure_kind, seed=0)
    for frames in (sim.frames_before(), sim.frames_after()):
        costs = [f.best_cost for f in frames if f.best_cost is not None]
        assert costs == sorted(costs, reverse=True)


@pytest.mark.parametrize("topology, source, target, failure_kind", SCENARIOS)
def test_aco_time_grows_only_when_route_changes(topology, source, target, failure_kind):
    sim = simulate(load_topology(topology), source, target, failure_kind, seed=0)
    for frames in (sim.frames_before(), sim.frames_after()):
        for previous, current in zip(frames, frames[1:]):
            assert (current.time_ms > previous.time_ms) == (current.best_path != previous.best_path)


def test_initial_frame_has_only_starting_pheromone():
    graph = load_topology("Geant2010")
    sim = simulate(graph, "0", "20", "edge", seed=0)
    first = sim.frames_before()[0]
    assert first.best_path is None and first.time_ms == 0
    n_edges = graph.number_of_edges()
    for (u, v), tau in ((tuple(e), tau) for e, tau in first.pheromones.items()):
        assert tau == pytest.approx(1 / (graph[u][v]["weight"] * n_edges))


def test_failed_edge_has_no_pheromone_after_failure():
    sim = simulate(load_topology("Geant2010"), "0", "20", "edge", seed=0)
    assert frozenset(sim.failed_element) in sim.frames_before()[-1].pheromones
    assert frozenset(sim.failed_element) not in sim.frames_after()[0].pheromones


@pytest.fixture
def pygame_module():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame = pytest.importorskip("pygame")
    pygame.init()
    yield pygame
    pygame.quit()


def test_player_controls(pygame_module):
    from src.visualization.app import Player

    sim = simulate(load_topology("Ans"), "0", "10", "edge", seed=0)
    player = Player(sim.ticks)
    player.update(0.5 / player.speed)
    assert player.index == 0
    player.update(0.6 / player.speed)
    assert player.index == 1

    player.press_step(1)
    assert not player.playing and player.index == 2
    player.update(1.0)
    assert player.index > 3
    player.release_step()
    held = player.index
    player.update(1.0)
    assert player.index == held

    player.seek(10_000)
    assert player.index == player.last
    player.toggle()
    assert player.playing and player.index == 0


def test_renderer_draws_every_tick(pygame_module):
    from src.visualization.app import HEIGHT, WIDTH, Player, Renderer

    surface = pygame_module.Surface((WIDTH, HEIGHT))
    sim = simulate(load_topology("Ans"), "0", "10", "node", seed=0)
    renderer = Renderer(sim, "Ans")
    player = Player(sim.ticks)
    for index in range(len(sim.ticks)):
        player.seek(index)
        renderer.draw(surface, player)


def test_trails_show_exactly_what_ants_left(pygame_module):
    from src.visualization.app import PheromoneScale

    graph = load_topology("Geant2010")
    for q in (0.01, 100.0):
        sim = simulate(graph, "8", "36", "edge", seed=0, aco_params={"alpha": 0.5, "beta": 0.5, "q": q})
        scale = PheromoneScale(sim)
        start, first = sim.frames_before()[:2]
        assert scale.trails(start) == {}
        # po 1. iteracji widać każde łącze najlepszej trasy, a ślad każdego łącza jest dodatni
        trails = scale.trails(first)
        assert {frozenset(edge) for edge in zip(first.best_path, first.best_path[1:])} <= set(trails)
        assert all(0 < scale.position(trail) <= 1 for trail in trails.values())
        for frame in sim.frames:
            assert set(scale.trails(frame)) <= set(frame.pheromones)


def test_first_iteration_trails_do_not_depend_on_q(pygame_module):
    """Przed pierwszym śladem mrówki chodzą tak samo przy każdym Q, więc powinny być widoczne te same łącza."""
    from src.visualization.app import PheromoneScale

    visible = []
    for q in (0.0001, 0.01, 100.0):
        sim = simulate(load_topology("Geant2010"), "8", "36", "edge", seed=0, aco_params={"q": q})
        visible.append(set(PheromoneScale(sim).trails(sim.frames_before()[1])))
    assert visible[0] and visible[0] == visible[1] == visible[2]


def test_no_trails_when_ants_leave_nothing(pygame_module):
    from src.visualization.app import PheromoneScale

    sim = simulate(load_topology("Ans"), "0", "10", "edge", seed=0, aco_params={"q": 0.0})
    scale = PheromoneScale(sim)
    assert all(scale.trails(frame) == {} for frame in sim.frames)
