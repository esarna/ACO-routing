"""Test dymny analizy: wszystkie eksperymenty w małej skali (3 topologie, 2 pary, 1 seed) i pełna analiza."""
import pytest

from src.config import TOPOLOGIES
from src.experiments import analysis
from src.experiments import aco_colony as colony
from src.experiments import aco_multi_failure as multi
from src.experiments import aco_scaling as scaling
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
           "08_czas.png", "09_oplacalnosc.png", "10_jakosc_nastrojonego_aco.png", "11_kolejne_awarie.png",
           "12_kolonia_i_budzet.png", "13_skalowanie_dlugosc_trasy.png", "14_skalowanie_czas.png"]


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

    # ta sama ścieżka co tuning.main(), tylko mała siatka i jeden proces
    ofat_best, _, _ = tuning.load_ofat_best(out)
    tuning.run_tuning(out, SMALL_GRID, tuning_pairs, validation_pairs, [0], [0], [0], workers=1, resume=False,
                      ofat_best=ofat_best)
    multi.run_experiment(out, validation_pairs, [0])
    colony.run_experiment(out, validation_pairs, [0], [0])
    larger = {t: tuning.split_pairs(tuning.cached_topology(t), 2, 2)[1][:1] for t in scaling.TOPOLOGIES}
    scaling.run_experiment(out, larger, [0])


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
