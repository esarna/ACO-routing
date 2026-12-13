"""Test dymny analizy: wszystkie eksperymenty w małej skali (3 topologie, 2 pary, 1 seed) i pełna analiza."""
import pandas as pd
import pytest

from src.config import TOPOLOGIES
from src.experiments import analysis
from src.experiments import aco_tuning as tuning
from src.experiments.aco_baseline import run_aco
from src.experiments.aco_memory import run_experiment as run_memory
from src.experiments.aco_parameters import run_experiment as run_parameters
from src.experiments.dijkstra_baseline import run_baseline, run_failure_scenarios
from src.structures_and_data.pairs import sample_pairs
from src.structures_and_data.topology import load_topology

SMALL_GRID = {"alpha": [0.5, 1.0], "beta": [0.5], "rho": [0.1], "q": [0.01]}
FIGURES = ["01_odleglosc_od_optimum.png", "02_jakosc_a_dlugosc_trasy.png", "03_warm_vs_cold.png",
           "04_parametry_pojedynczo.png", "05_siatka_interakcje.png", "06_walidacja.png", "07_zbieznosc.png",
           "08_czas.png", "09_oplacalnosc.png"]


def write_small_results(out):
    """Te same funkcje i nazwy plików co w pełnych eksperymentach, ale 2 pary i 1 seed."""
    tuning_pairs, validation_pairs = {}, {}
    for topology in TOPOLOGIES:
        graph = load_topology(topology)
        pairs = sample_pairs(graph, 2, seed=0)
        run_baseline(graph, pairs, topology).to_csv(out / f"dijkstra_{topology}.csv", index=False)
        run_failure_scenarios(graph, pairs, topology).to_csv(out / f"dijkstra_failures_{topology}.csv", index=False)
        baseline, failures = run_aco(graph, pairs, topology, [0])
        baseline.to_csv(out / f"aco_{topology}.csv", index=False)
        failures.to_csv(out / f"aco_failures_{topology}.csv", index=False)
        run_memory(topology, 2, [0])[0].to_csv(out / f"aco_memory_raw_{topology}.csv", index=False)
        run_parameters(topology, 1, [0])[2].to_csv(out / f"aco_parameters_raw_{topology}.csv", index=False)
        tuning_pairs[topology], validation_pairs[topology] = tuning.split_pairs(graph, 2, 2)

    # jak tuning.main(), ale w jednym procesie roboczym
    grid_raw = tuning.run_configurations(tuning.grid_configurations(SMALL_GRID), tuning_pairs, [0], 1, False, "Siatka")
    summary = tuning.summarize(grid_raw)
    ranking = tuning.rank_configurations(summary)
    summary.to_csv(out / "aco_tuning_grid.csv", index=False)
    ranking.to_csv(out / "aco_tuning_ranking.csv", index=False)
    selected = tuning.select_configurations(ranking)
    unique = list({tuning.config_name(c): c for c in selected.values()}.values())
    validation_raw = tuning.run_configurations(unique, validation_pairs, [0], 1, True, "Walidacja")
    roles = pd.DataFrame([{"role": role, "config": tuning.config_name(c)} for role, c in selected.items()])
    roles.merge(validation_raw, on="config").to_csv(out / "aco_tuning_validation.csv", index=False)
    tuning.measure_time(selected, validation_pairs, [0]).to_csv(out / "aco_tuning_time.csv", index=False)


@pytest.fixture(scope="module")
def small_results(tmp_path_factory):
    out = tmp_path_factory.mktemp("results")
    write_small_results(out)
    return out


def test_analysis_draws_every_figure_without_missing_files(small_results, capsys):
    analysis.analyze(small_results)
    printed = capsys.readouterr().out
    assert "brakuje plików" not in printed
    out = small_results / "analysis"
    assert sorted(p.name for p in out.glob("*.png")) == FIGURES
    report = (out / "raport.md").read_text(encoding="utf-8")
    for name in FIGURES:
        assert f"]({name})" in report


def test_analysis_skips_sections_when_files_are_missing(tmp_path, capsys):
    analysis.analyze(tmp_path)
    assert "brakuje plików" in capsys.readouterr().out
    assert (tmp_path / "analysis" / "raport.md").exists()
    assert not list((tmp_path / "analysis").glob("*.png"))
