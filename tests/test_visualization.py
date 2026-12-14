"""Wizualizacja (src/visualization): zgodność z protokołem eksperymentów C-E, zapis mrówek, rysowanie, sterowanie."""
import os
import shlex
from functools import lru_cache
from pathlib import Path

import networkx as nx
import pandas as pd
import pytest

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.experiments import aco_multi_failure as multi
from src.experiments import aco_tuning as tuning
from src.experiments.aco_multi_failure import FINAL_CONFIG
from src.experiments.aco_parameters import build_scenarios
from src.visualization import official, story, timing
from src.visualization.frames import RecordingColony, dijkstra_trace, simulate, trails

TOPOLOGIES = ["Ans", "Geant2010", "Deltacom"]
ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"


@lru_cache(maxsize=None)
def pairs(topology):
    return tuple(tuning.split_pairs(tuning.cached_topology(topology), multi.N_TUNING_PAIRS, multi.N_PAIRS)[1])


@lru_cache(maxsize=None)
def sim_for(topology, index, failure="edge", failures=1, variant="warm", seed=0):
    graph = tuning.cached_topology(topology)
    source, target = pairs(topology)[index]
    return simulate(topology, graph, source, target, index, list(pairs(topology)), failure, failures, variant, seed)


def ratio(phase):
    final = phase.final
    return None if final.best_cost is None else final.best_cost / phase.optimum.cost


# zgodność z protokołem eksperymentów
@pytest.mark.parametrize("topology", TOPOLOGIES)
@pytest.mark.parametrize("failure", ["edge", "node"])
def test_single_failure_reproduces_stage_c_validation(topology, failure):
    """Ta sama para, seed i awaria co w walidacji C: te same trasy przed awarią i po niej, warm i cold."""
    index, seed = 1, 2
    source, target = pairs(topology)[index]
    graph = tuning.cached_topology(topology)
    scenarios, _ = build_scenarios(graph, topology, len(pairs(topology)), failure_kinds=(failure,),
                                   pairs=list(pairs(topology)))
    own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
    rows = pd.DataFrame(tuning.run_task((topology, source, target, own, FINAL_CONFIG, [seed], True)))
    for variant in ("warm", "cold"):
        sim = sim_for(topology, index, failure, 1, variant, seed)
        expected = [rows[rows["phase"] == "before"].iloc[0]]
        if own:
            expected.append(rows[rows["phase"] == f"after_{variant}"].iloc[0])
            element = own[0]["failed_element"]
            assert sim.phases[1].new_failure == (tuple(element) if failure == "edge" else element)
        assert len(sim.phases) == len(expected)
        for phase, row in zip(sim.phases, expected):
            assert ratio(phase) == pytest.approx(row["cost_ratio"], rel=1e-12)
            assert phase.final.best_iteration == row["stable_iteration"]


@pytest.mark.parametrize("topology", TOPOLOGIES)
@pytest.mark.parametrize("variant", ["warm", "cold"])
def test_three_failures_reproduce_stage_e(topology, variant):
    index, seed = 0, 1
    source, target = pairs(topology)[index]
    rows, sequence = multi.run_sequence((topology, index, source, target, [seed]))
    rows = pd.DataFrame(rows)
    sim = sim_for(topology, index, "edge", 3, variant, seed)
    assert len(sim.phases) == len(sequence)
    for k, phase in enumerate(sim.phases):
        row = rows[rows["phase"] == ("before" if k == 0 else f"failure_{k}_{variant}")].iloc[0]
        assert (">".join(phase.final.best_path) if phase.final.best_path else None) == row["path"]
        assert phase.optimum.cost == pytest.approx(sequence[k]["optimal_cost"])
        assert ";".join("-".join(e) for e in phase.failed_edges) == sequence[k]["failed_edges"]


@pytest.mark.skipif(not (RESULTS / "aco_multi_failure_raw.csv").exists(), reason="brak wyników eksperymentów")
@pytest.mark.parametrize("topology", TOPOLOGIES)
def test_matches_official_csv_and_is_labelled_official(topology):
    for failures in (1, 3):
        sim = sim_for(topology, 2, "edge", failures, "warm", 0)
        described = official.describe(sim, RESULTS)
        assert described.kind == "official" and described.checked is True
        if (RESULTS / "aco_colony_time.csv").exists():
            assert all(t is not None for t in described.times)


def test_no_route_is_reported_as_failure_not_as_route():
    """Przypadek z aco_multi_failure: Geant2010, para 22, seed 4, cold, awaria 3 bez trasy ACO."""
    sim = sim_for("Geant2010", 22, "edge", 3, "cold", 4)
    last = sim.phases[3]
    assert last.final.best_path is None and last.optimum.path is not None
    title, body = story.narrate(sim, len(sim.ticks) - 1)
    assert "nie znalazło trasy" in body and "porażka" in body
    assert story.phase_result(sim, 3) == "ACO bez trasy"


def test_stepping_reproduces_experiment_rows():
    """Jedna klatka = find_route(..., 1); suma klatek = jedno wywołanie na cały budżet."""
    graph = tuning.cached_topology("Geant2010")
    source, target = pairs("Geant2010")[3]
    whole = AntColonyRouteFinder(graph, seed=5, **FINAL_CONFIG).find_route(source, target, 20, 50)
    sim = sim_for("Geant2010", 3, "edge", 1, "warm", 5)
    assert sim.phases[0].final.best_path == whole.path
    assert sim.phases[0].final.best_cost == pytest.approx(whole.cost)


def test_recording_does_not_change_results():
    graph = tuning.cached_topology("Deltacom")
    source, target = pairs("Deltacom")[0]
    plain = AntColonyRouteFinder(graph, seed=3, **FINAL_CONFIG)
    recorded = RecordingColony(graph, seed=3, **FINAL_CONFIG)
    for _ in range(5):
        a = plain.find_route(source, target, 10, 3)
        b = recorded.find_route(source, target, 10, 3)
        assert a.path == b.path and a.cost == b.cost
        assert plain.pheromones == recorded.pheromones
        assert plain.rng.getstate() == recorded.rng.getstate()
    assert len(recorded.walks) == 5 * 10 * 3
    assert recorded.graph is graph


# mrówki, feromon, awarie
@pytest.mark.parametrize("args", [("Ans", 0, "node", 1, "warm"), ("Geant2010", 1, "edge", 3, "warm"),
                                  ("Deltacom", 0, "edge", 1, "cold")])
def test_ant_walks_use_only_working_links(args):
    sim = sim_for(*args)
    for phase in sim.phases:
        for frame in phase.frames[1:]:
            assert len(frame.walks) == phase.ants
            for walk, reached in frame.walks:
                assert walk[0] == sim.source and len(set(walk)) == len(walk)
                assert len(walk) == 1 or nx.is_path(phase.graph, list(walk))
                assert reached == (walk[-1] == sim.target)


@pytest.mark.parametrize("variant", ["warm", "cold"])
def test_pheromone_follows_evaporation_and_ant_deposits(variant):
    """Każda klatka: tau = tau_poprzednie * (1 - rho) + Q / koszt za każdą mrówkę, która doszła tym łączem."""
    sim = sim_for("Geant2010", 1, "edge", 3, variant, 0)
    q, kept = FINAL_CONFIG["q"], 1 - FINAL_CONFIG["rho"]
    for phase in sim.phases:
        for previous, frame in zip(phase.frames, phase.frames[1:]):
            expected = {e: tau * kept for e, tau in previous.pheromones.items()}
            for walk, reached in frame.walks:
                if reached:
                    cost = nx.path_weight(phase.graph, list(walk), "weight")
                    for u, v in zip(walk, walk[1:]):
                        expected[frozenset((u, v))] += q / cost
            assert frame.pheromones.keys() == expected.keys()
            for edge, tau in frame.pheromones.items():
                assert tau == pytest.approx(expected[edge], rel=1e-9)


def test_failures_accumulate_and_remove_pheromone():
    sim = sim_for("Geant2010", 1, "edge", 3, "warm", 0)
    for previous, phase in zip(sim.phases, sim.phases[1:]):
        assert phase.failed_edges[:-1] == previous.failed_edges
        assert tuple(phase.failed_edges[-1]) == tuple(phase.new_failure)
        for edge in phase.failed_edges:
            assert frozenset(edge) not in phase.frames[0].pheromones
            assert not phase.graph.has_edge(*edge)
        # warm: na pozostałych łączach dokładnie feromon z końca poprzedniej fazy
        carried = {e: tau for e, tau in previous.final.pheromones.items() if e in phase.frames[0].pheromones}
        assert carried == phase.frames[0].pheromones


def test_node_failure_removes_node_and_its_pheromone():
    index = next(i for i in range(len(pairs("Ans"))) if len(sim_for("Ans", i, "node").phases) == 2)
    sim = sim_for("Ans", index, "node", 1, "warm", 0)
    node = sim.phases[1].new_failure
    assert node not in sim.phases[1].graph
    assert all(node not in edge for edge in sim.phases[1].frames[0].pheromones)


def test_cold_starts_every_phase_from_initial_pheromone():
    sim = sim_for("Geant2010", 1, "edge", 3, "cold", 0)
    for phase in sim.phases[1:]:
        fresh = AntColonyRouteFinder(phase.graph, seed=0, **FINAL_CONFIG).pheromones
        assert phase.frames[0].pheromones == {frozenset((u, v)): fresh[(u, v)] for u, v in phase.graph.edges()}
        assert all(t == 0 for t in trails(phase, phase.frames[0], FINAL_CONFIG["rho"]).values())


def test_trails_never_exceed_pheromone_and_start_at_zero():
    sim = sim_for("Deltacom", 0, "edge", 3, "warm", 0)
    rho = FINAL_CONFIG["rho"]
    assert all(t == 0 for t in trails(sim.phases[0], sim.phases[0].frames[0], rho).values())
    for phase in sim.phases:
        for frame in phase.frames:
            for edge, trail in trails(phase, frame, rho).items():
                assert 0 <= trail <= frame.pheromones[edge] * (1 + 1e-9)


def test_optimum_is_recomputed_on_every_phase():
    sim = sim_for("Deltacom", 0, "edge", 3, "warm", 0)
    graph = tuning.cached_topology("Deltacom")
    for phase in sim.phases:
        copy = nx.Graph(graph)
        copy.remove_edges_from(phase.failed_edges)
        assert phase.optimum.cost == pytest.approx(nx.dijkstra_path_length(copy, sim.source, sim.target))
        assert dijkstra_trace(copy, sim.source, sim.target).cost == pytest.approx(phase.optimum.cost)


def test_failure_does_not_depend_on_aco_seed_or_variant():
    reference = sim_for("Geant2010", 1, "edge", 3, "warm", 0)
    for variant, seed in (("cold", 0), ("warm", 7)):
        other = sim_for("Geant2010", 1, "edge", 3, variant, seed)
        assert [p.failed_edges for p in other.phases] == [p.failed_edges for p in reference.phases]


def test_warm_does_not_inherit_previous_route():
    """Najlepsza trasa fazy pochodzi z tej fazy: w iteracji 0 trasy nie ma, nawet gdy stara przetrwała."""
    for topology in TOPOLOGIES:
        sim = sim_for(topology, 0, "edge", 3, "warm", 0)
        for phase in sim.phases:
            assert phase.frames[0].best_path is None
            assert phase.final.best_iteration is None or phase.final.best_iteration >= 1


def test_pair_without_possible_failure_shows_only_before():
    """Ans, para 16->15: każde łącze trasy Dijkstry odcina cel, więc awarii nie ma."""
    index = pairs("Ans").index(("16", "15"))
    sim = sim_for("Ans", index, "edge", 3, "warm", 0)
    assert sim.status == "no_failure" and len(sim.phases) == 1
    assert "brak awarii możliwej bez odcięcia celu" in official.demo_reasons(sim)


# opis i oznaczenia
def test_custom_configuration_is_labelled_demo(tmp_path):
    graph = tuning.cached_topology("Ans")
    source, target = pairs("Ans")[0]
    sim = simulate("Ans", graph, source, target, 0, list(pairs("Ans")), config={"alpha": 2.0})
    described = official.describe(sim, tmp_path)
    assert described.kind == "demo" and "konfiguracja" in described.reasons[0]
    assert described.times == [None] * len(sim.phases)
    budget = simulate("Ans", graph, source, target, 0, list(pairs("Ans")), budget={"reroute_iterations": 10})
    assert official.describe(budget, tmp_path).kind == "demo"
    other = simulate("Ans", graph, "0", "1", None, None)
    assert "para spoza walidacji" in official.describe(other, tmp_path).reasons


def test_without_results_official_run_has_no_times(tmp_path):
    described = official.describe(sim_for("Ans", 0), tmp_path)
    assert described.kind == "official" and described.checked is None
    assert all(t is None for t in described.times)


def test_narration_separates_route_delay_from_computation_time():
    sim = sim_for("Geant2010", 1, "edge", 3, "warm", 0)
    for tick in range(len(sim.ticks)):
        title, body = story.narrate(sim, tick)
        assert title and body and "None" not in title + body
    _, body = story.narrate(sim, sim.phase_start(1))
    assert "optimum" in body and "ms" in body
    end = story.narrate(sim, len(sim.ticks) - 1)[1]
    assert "optimum Dijkstry" in end and "iteracji" in end


# rysowanie i sterowanie
@pytest.fixture
def pygame_module():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame = pytest.importorskip("pygame")
    pygame.init()
    yield pygame
    pygame.quit()


@pytest.mark.parametrize("topology", TOPOLOGIES)
def test_renderer_draws_key_frames_at_1280x800(pygame_module, topology):
    from src.visualization.app import Player, Renderer

    sim = sim_for(topology, 0, "edge", 3, "warm", 0)
    surface = pygame_module.Surface((1280, 800))
    renderer = Renderer(sim, (1280, 800))
    player = Player(sim)
    keys = [sim.phase_start(k) + i for k in range(len(sim.phases)) for i in (0, 1, len(sim.phases[k].frames) - 1)]
    for split in (False, True):
        renderer.split = split
        for index in keys:
            player.seek(index)
            renderer.draw(surface, player)
    player.seek(1)
    player.playing, player.elapsed = True, 0.5 / player.speed
    assert player.progress() is not None
    renderer.draw(surface, player)                      # mrówki w ruchu


def test_renderer_draws_node_failure_and_no_route(pygame_module):
    from src.visualization.app import Player, Renderer

    surface = pygame_module.Surface((1280, 800))
    for sim in (sim_for("Ans", 0, "node", 1, "cold", 0), sim_for("Geant2010", 22, "edge", 3, "cold", 4)):
        renderer, player = Renderer(sim, (1280, 800)), Player(sim)
        player.seek(player.last)
        renderer.draw(surface, player)


def test_graph_takes_most_of_the_working_area(pygame_module):
    from src.visualization.app import Renderer

    layout = Renderer(sim_for("Ans", 0), (1280, 800)).layout
    working = 1280 * (layout.controls.top - layout.header.bottom)
    assert layout.graph.width * layout.graph.height >= 0.6 * working


def test_node_positions_do_not_change_between_phases(pygame_module):
    from src.visualization.app import Player, Renderer

    sim = sim_for("Deltacom", 0, "edge", 3, "warm", 0)
    renderer = Renderer(sim, (1280, 800))
    rect = renderer.graph_area()
    before = dict(renderer.positions(rect))
    surface = pygame_module.Surface((1280, 800))
    player = Player(sim)
    for k in range(len(sim.phases)):
        player.seek_phase(k)
        renderer.draw(surface, player)
        assert renderer.positions(rect) == before


def test_player_controls(pygame_module):
    from src.visualization.app import FAILURE_HOLD_S, Player

    sim = sim_for("Ans", 0, "edge", 1, "warm", 0)
    player = Player(sim)
    assert not player.playing
    player.toggle()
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

    speed = player.speed
    player.change_speed(1)
    assert player.speed > speed
    player.seek_phase(1)
    assert sim.ticks[player.index] == (1, 0)
    assert player.hold() == FAILURE_HOLD_S           # postój na momencie awarii
    player.seek(0)
    player.next_failure()
    assert sim.ticks[player.index] == (1, 0)
    player.seek(10_000)
    assert player.index == player.last
    player.toggle()
    assert player.playing and player.index == 0


def test_keys_switch_dijkstra_panel_and_zoom(pygame_module):
    from src.visualization.app import Player, Renderer, handle_key

    sim = sim_for("Ans", 0)
    renderer, player = Renderer(sim, (1280, 800)), Player(sim)
    zoom = renderer.zoom
    handle_key(player, renderer, pygame_module.K_d, 0)
    handle_key(player, renderer, pygame_module.K_z, 0)
    assert renderer.split and renderer.zoom != zoom
    handle_key(player, renderer, pygame_module.K_f, 0)
    assert sim.ticks[player.index] == (1, 0)
    handle_key(player, renderer, pygame_module.K_r, 0)
    assert player.index == 0 and player.playing


@pytest.mark.parametrize("args", [("Ans", 0, "node", 1, "warm"), ("Deltacom", 0, "edge", 3, "warm"),
                                  ("Geant2010", 22, "edge", 3, "cold", 4)])
def test_comparison_view_draws_every_phase(pygame_module, args):
    from src.visualization.app import Player, views

    sim = sim_for(*args)
    for size in ((1280, 800), (1600, 900)):
        surface = pygame_module.Surface(size)
        main, comparison = views(sim, size)
        player = Player(sim)
        for k, phase in enumerate(sim.phases):
            for iteration in (0, 1, phase.iterations):
                player.seek(sim.phase_start(k) + iteration)
                comparison.draw(surface, player)
                assert comparison.table_rows(player.index) == main.table_rows(player.index)
        player.seek(1)
        player.playing, player.elapsed = True, 0.5 / player.speed
        comparison.draw(surface, player)                # mrówki w ruchu
        for rect in (comparison.left, comparison.right, comparison.chart, comparison.table, comparison.controls.rect):
            assert surface.get_rect().contains(rect)


def test_comparison_dijkstra_starts_at_source_and_finishes(pygame_module):
    from src.visualization.app import views

    for topology in TOPOLOGIES:
        sim = sim_for(topology, 0, "edge", 3, "warm", 0)
        comparison = views(sim, (1280, 800))[1]
        for phase in sim.phases:
            steps = [comparison.dijkstra_step(phase, i) for i in range(phase.iterations + 1)]
            assert steps == sorted(steps)
            assert steps[0] == 0 and steps[-1] == len(phase.optimum.steps) - 1


def test_views_draw_graph_with_the_same_sizes_and_zoom(pygame_module, monkeypatch):
    """Na tym samym prostokącie oba widoki rysują te same węzły i łącza: te same miejsca, promienie i grubości."""
    from src.visualization import app

    calls = []

    def record(name, size_at):
        original = getattr(pygame_module.draw, name)

        def wrapper(surface, color, *args, **kwargs):
            calls.append((name, *args[:size_at]))
            return original(surface, color, *args, **kwargs)
        monkeypatch.setattr(pygame_module.draw, name, wrapper)

    record("line", 3)
    record("aaline", 2)
    surface = pygame_module.Surface((1280, 800))
    for args in (("Deltacom", 0, "edge", 3, "warm"), ("Ans", 1, "edge", 1, "warm")):
        sim = sim_for(*args)
        main, comparison = app.views(sim, (1280, 800))
        assert main.zoom == comparison.zoom and main.node_radius() == comparison.node_radius()
        rect = main.graph_area()
        assert main.positions(rect) == comparison.positions(rect)
        for tick in (0, 5, sim.phase_start(1) - 1):      # przed awarią (trasę sprzed awarii ma tylko porównanie)
            drawn = []
            for view in (main, comparison):
                calls.clear()
                view.draw_aco(surface, rect, tick, None)
                view.draw_dijkstra_graph(surface, rect, tick)
                drawn.append(list(calls))
            assert drawn[0] and drawn[0] == drawn[1]


def test_p_key_switches_view_in_window(pygame_module, monkeypatch):
    """Pętla okna: P przełącza widok i zachowuje miejsce w przebiegu."""
    from src.visualization import app, comparison

    seen = []
    main_draw, comparison_draw = app.Renderer.draw, comparison.ComparisonRenderer.draw
    monkeypatch.setattr(app.Renderer, "draw", lambda self, s, p, m: (seen.append(("main", p.index)), main_draw(self, s, p, m)))
    monkeypatch.setattr(comparison.ComparisonRenderer, "draw",
                        lambda self, s, p, m: (seen.append(("comparison", p.index)), comparison_draw(self, s, p, m)))
    zooms = []
    monkeypatch.setattr(app.Renderer, "time_note", lambda self: zooms.append(self.zoom) or "")
    key = lambda k: [pygame_module.event.Event(pygame_module.KEYDOWN, key=k, mod=0)]  # noqa: E731
    batches = iter([key(pygame_module.K_f) + key(pygame_module.K_z), key(pygame_module.K_p), key(pygame_module.K_p), key(pygame_module.K_ESCAPE)])
    monkeypatch.setattr(pygame_module.event, "get", lambda: next(batches))
    sim = sim_for("Ans", 0)
    app.run(sim)
    start = sim.phase_start(1)
    assert seen[:3] == [("main", start), ("comparison", start), ("main", start)]
    assert len(set(zooms)) == 1                        # przybliżenie zmienione klawiszem Z zostaje po P


def demo_commands():
    path = ROOT / "DEMO.md"
    if not path.exists():
        return []
    return [line.strip().strip("`") for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip().strip("`").startswith("python run_visualization.py")]


@pytest.mark.parametrize("command", demo_commands())
def test_demo_commands_build(command):
    import run_visualization

    p = run_visualization.parser()
    args = p.parse_args(shlex.split(command)[2:])
    sim = run_visualization.build(args, p.error)
    assert sim.phases and sim.ticks


def test_official_times_include_first_route_and_threshold():
    """Czasy w panelu pochodzą z kolumn pomiaru: pierwsza trasa <= próg 5% <= cały budżet."""
    sim = sim_for("Geant2010", 1, "edge", 3, "warm", 0)
    times = official.describe(sim, RESULTS).times
    if not (RESULTS / "aco_multi_failure_raw.csv").exists():
        pytest.skip("brak wyników")
    for t in times:
        assert t.first_ms is not None and t.first_ms <= t.total_ms
        assert t.adapt_ms is None or t.first_ms <= t.adapt_ms <= t.total_ms


@pytest.mark.parametrize("args", [("Ans", 0, "node", 1, "warm"), ("Deltacom", 0, "edge", 3, "warm"),
                                  ("Deltacom", 0, "edge", 3, "cold"), ("Geant2010", 22, "edge", 3, "cold", 4)])
def test_local_timing_repeats_the_shown_run(args):
    """Pomiar dotyczy dokładnie tego przebiegu, który widać; czas jest pusty tylko przy braku trasy."""
    sim = sim_for(*args)
    for (result, _), phase in zip(timing.replay(sim), sim.phases, strict=True):
        assert result.path == phase.final.best_path
    for t, phase in zip(timing.measure(sim, repeats=1), sim.phases, strict=True):
        assert t.dijkstra_ms > 0
        assert (t.stable_ms is None) == (phase.final.best_path is None)
        assert t.stable_ms is None or 0 < t.first_ms <= t.stable_ms <= t.total_ms


def test_times_are_measured_only_when_results_are_missing(tmp_path, monkeypatch):
    sim = sim_for("Ans", 0)
    described = timing.describe_with_times(sim, tmp_path)
    assert described.time_source == timing.LOCAL and all(t is not None for t in described.times)
    ready = official.Official("official", "", times=[official.PhaseTime(1, 2, 3)] * 2, time_source="plik.csv")
    monkeypatch.setattr(timing, "describe", lambda sim: ready)
    monkeypatch.setattr(timing, "measure", lambda sim: pytest.fail("niepotrzebny pomiar"))
    assert timing.describe_with_times(sim).time_source == "plik.csv"


def test_table_has_times_for_every_finished_phase(pygame_module):
    from src.visualization.app import views

    sim = sim_for("Deltacom", 0, "edge", 3, "warm", 0)
    for view in views(sim, (1280, 800)):
        for _, values in view.table_rows(len(sim.ticks) - 1):
            assert "–" not in values


def test_chart_axis_covers_all_values():
    """Skala wykresu nie ucina dużych odchyleń (dawniej górna granica 30%)."""
    from src.visualization.app import axis_ticks, nice_top
    assert nice_top(0) == 10 and nice_top(4) == 10
    for value in (12, 30.1, 47, 99, 250, 1234):
        top = nice_top(value)
        assert value <= top <= 2.5 * value
        assert axis_ticks(top)[-1] == top


def test_screenshot_renders_without_window(tmp_path):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    from src.visualization.app import screenshot
    sim = sim_for("Ans", 0)
    path = tmp_path / "frame.png"
    screenshot(sim, path, phase=1, iteration=3)
    assert path.stat().st_size > 10_000
