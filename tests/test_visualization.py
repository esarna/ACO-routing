import os

import pytest

from src.simulation import run_scenario
from src.structures_and_data.topology import load_topology
from src.visualization.frames import simulate

SCENARIOS = [("Geant2010", "0", "20", "edge"), ("Geant2010", "16", "25", "node")]


@pytest.mark.parametrize("topology, source, target, failure_kind", SCENARIOS)
def test_frames_match_run_scenario(topology, source, target, failure_kind):
    graph = load_topology(topology)
    sim = simulate(graph, source, target, failure_kind, seed=0)
    rows = {(r["algorithm"], r["phase"]): r for r in run_scenario(graph, topology, source, target, failure_kind, seed=0)}

    assert len(sim.frames_before()) == 50
    assert len(sim.frames_after()) == 10
    assert sim.failed_element == rows[("dijkstra", "before")]["failed_element"]
    assert sim.frames_before()[-1].best_path == rows[("aco", "before")]["path"]
    assert sim.frames_after()[-1].best_path == rows[("aco", "after")]["path"]
    assert sim.frames_after()[-1].route_survived == rows[("aco", "after")]["route_survived"]
    assert sim.dijkstra_after.cost == rows[("dijkstra", "after")]["cost"]


@pytest.mark.parametrize("topology, source, target, failure_kind", SCENARIOS)
def test_best_cost_never_increases_within_phase(topology, source, target, failure_kind):
    sim = simulate(load_topology(topology), source, target, failure_kind, seed=0)
    for frames in (sim.frames_before(), sim.frames_after()):
        costs = [f.best_cost for f in frames if f.best_cost is not None]
        assert costs == sorted(costs, reverse=True)


def test_failed_edge_has_no_pheromone_after_failure():
    sim = simulate(load_topology("Geant2010"), "0", "20", "edge", seed=0)
    assert frozenset(sim.failed_element) in sim.frames_before()[-1].pheromones
    assert frozenset(sim.failed_element) not in sim.frames_after()[0].pheromones


def test_renderer_draws_every_frame():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame = pytest.importorskip("pygame")
    from src.visualization.app import HEIGHT, WIDTH, Renderer

    pygame.init()
    try:
        surface = pygame.Surface((WIDTH, HEIGHT))
        sim = simulate(load_topology("Ans"), "0", "10", "node", seed=0)
        renderer = Renderer(sim, "Ans")
        for index in range(len(sim.frames)):
            renderer.draw(surface, index, paused=False)
    finally:
        pygame.quit()
