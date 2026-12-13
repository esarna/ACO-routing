"""Wznawianie strojenia: części z manifestami w aco_tuning_parts/ i flaga --resume."""
import json
import shutil

import pandas as pd
import pytest

from src.experiments import aco_tuning as tuning
from src.structures_and_data.topology import load_topology

SMALL_GRID = {"alpha": [0.5, 1.0], "beta": [0.5], "rho": [0.1], "q": [0.01]}
OFAT = {**tuning.BASELINE, "alpha": 0.5}
FINAL = [f"aco_tuning_{name}.csv" for name in tuning.RESULTS_FILES]
PARTS = ["grid_Ans", "validation_Ans", "time_Ans"]


def pairs():
    return tuning.split_pairs(load_topology("Ans"), 2, 2)


def run(out, resume, tuning_seeds=(0,)):
    tuning_pairs, validation_pairs = pairs()
    return tuning.run_tuning(out, SMALL_GRID, {"Ans": tuning_pairs}, {"Ans": validation_pairs}, list(tuning_seeds),
                             [0], [0], workers=1, resume=resume, ofat_best=OFAT)


def read(out, name):
    frame = pd.read_csv(out / name, dtype={"source": str, "target": str})
    # czasy działania różnią się między uruchomieniami, reszta musi być identyczna
    return frame.drop(columns=[c for c in frame.columns if c.endswith("_ms")])


def assert_same_results(left, right):
    for name in FINAL:
        pd.testing.assert_frame_equal(read(left, name), read(right, name))


@pytest.fixture(scope="module")
def full_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("full")
    run(out, resume=False)
    return out


@pytest.fixture
def copy_of_full(full_run, tmp_path):
    out = tmp_path / "results"
    shutil.copytree(full_run, out)
    return out


class Counter:
    """Zlicza zadania siatki i walidacji (run_task) oraz pomiary czasu, nie zmieniając ich wyników."""

    def __init__(self, monkeypatch):
        self.tasks, self.timings = 0, 0
        run_task, measure_time = tuning.run_task, tuning.measure_time

        def counted_task(task):
            self.tasks += 1
            return run_task(task)

        def counted_time(*args):
            self.timings += 1
            return measure_time(*args)

        monkeypatch.setattr(tuning, "run_task", counted_task)
        monkeypatch.setattr(tuning, "measure_time", counted_time)


def test_full_run_writes_final_files_parts_and_manifests(full_run):
    for name in FINAL:
        assert (full_run / name).exists()
    for name in PARTS:
        manifest = json.loads((full_run / "aco_tuning_parts" / f"{name}.json").read_text(encoding="utf-8"))
        assert manifest["fingerprint"]["topology"] == "Ans"
        assert manifest["fingerprint"]["failure"] == "dijkstra_fixed"
    assert not list(full_run.rglob("*.tmp"))


def test_resume_skips_complete_parts(copy_of_full, monkeypatch):
    counter = Counter(monkeypatch)
    run(copy_of_full, resume=True)
    assert (counter.tasks, counter.timings) == (0, 0)


def test_resume_after_interruption_gives_the_same_results(full_run, copy_of_full, monkeypatch):
    # przerwanie po siatce: walidacja i czas nie zostały zapisane
    for name in ("validation_Ans", "time_Ans"):
        for suffix in (".csv", ".json"):
            (copy_of_full / "aco_tuning_parts" / f"{name}{suffix}").unlink()
    counter = Counter(monkeypatch)
    run(copy_of_full, resume=True)
    # liczona tylko walidacja (konfiguracje × 2 pary) i czas; siatki nie liczono od nowa
    validation = pd.read_csv(full_run / "aco_tuning_validation.csv")
    assert counter.tasks == validation["config"].nunique() * 2 and counter.timings == 1
    assert_same_results(full_run, copy_of_full)


def test_without_resume_everything_is_recomputed(copy_of_full, monkeypatch):
    counter = Counter(monkeypatch)
    run(copy_of_full, resume=False)
    assert counter.tasks > 0 and counter.timings == 1


@pytest.mark.parametrize("damage", ["truncated_csv", "missing_manifest", "broken_manifest", "edited_csv",
                                    "csv_without_manifest_after_crash"])
def test_damaged_part_is_rejected_and_recomputed(full_run, copy_of_full, monkeypatch, damage):
    parts = copy_of_full / "aco_tuning_parts"
    csv, manifest = parts / "grid_Ans.csv", parts / "grid_Ans.json"
    lines = csv.read_text(encoding="utf-8").splitlines(keepends=True)
    if damage == "truncated_csv":
        csv.write_text("".join(lines[:-3]), encoding="utf-8")
    elif damage == "missing_manifest":
        manifest.unlink()
    elif damage == "broken_manifest":
        manifest.write_text("{niedokończony", encoding="utf-8")
    elif damage == "edited_csv":
        csv.write_text("".join(lines[:-1] + [lines[-1].replace("True", "False", 1)]), encoding="utf-8")
    else:
        # proces przerwany między zapisem CSV a manifestu: save_part() usuwa stary manifest przed zapisem
        manifest.unlink()
        (parts / "grid_Ans.csv.tmp").write_text("niepełny zapis", encoding="utf-8")

    fingerprint = json.loads((full_run / "aco_tuning_parts" / "grid_Ans.json").read_text(encoding="utf-8"))
    names = [tuning.config_name(c) for c in tuning.grid_configurations(SMALL_GRID)]
    expected = tuning.expected_keys(names, pairs()[0], [0])
    key = ["config", "source", "target", "seed"]
    assert tuning.load_part(full_run / "aco_tuning_parts", "grid_Ans", fingerprint["fingerprint"], expected,
                            key)[1] is None                                  # nieuszkodzona część jest dobra
    frame, reason = tuning.load_part(parts, "grid_Ans", fingerprint["fingerprint"], expected, key)
    assert frame is None and reason

    counter = Counter(monkeypatch)
    run(copy_of_full, resume=True)
    assert counter.tasks > 0
    assert_same_results(full_run, copy_of_full)


def test_part_from_a_different_experiment_is_not_reused(copy_of_full, monkeypatch):
    counter = Counter(monkeypatch)
    run(copy_of_full, resume=True, tuning_seeds=(0, 1))       # inne seedy siatki = inny eksperyment
    assert counter.tasks > 0
    grid = pd.read_csv(copy_of_full / "aco_tuning_parts" / "grid_Ans.csv")
    assert sorted(grid["seed"].unique()) == [0, 1]


@pytest.mark.parametrize("change", ["pairs", "code", "budget"])
def test_fingerprint_depends_on_pairs_code_and_budget(monkeypatch, change):
    tuning_pairs, _ = pairs()
    before = tuning.fingerprint("grid", "Ans", [[None, "x"]], tuning_pairs, [0])
    if change == "pairs":
        after = tuning.fingerprint("grid", "Ans", [[None, "x"]], tuning_pairs[:1], [0])
    elif change == "code":
        monkeypatch.setattr(tuning, "digest", lambda paths, root=None: "inny kod")
        after = tuning.fingerprint("grid", "Ans", [[None, "x"]], tuning_pairs, [0])
    else:
        monkeypatch.setattr(tuning, "REROUTE_ITERATIONS", tuning.REROUTE_ITERATIONS + 1)
        after = tuning.fingerprint("grid", "Ans", [[None, "x"]], tuning_pairs, [0])
    assert before != after


def test_code_digest_ignores_line_endings(tmp_path):
    (tmp_path / "b.py").write_bytes(b"x = 1\ny = 2\n")
    lf = tuning.digest(["b.py"], root=tmp_path)
    (tmp_path / "b.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    assert tuning.digest(["b.py"], root=tmp_path) == lf


def test_quick_mode_writes_only_to_its_own_folder(tmp_path):
    assert tuning.output_dir(quick=True) == tuning.output_dir(quick=False) / "quick"
    out = tmp_path / "results" / "quick"
    run(out, resume=False)
    outside = [p for p in tmp_path.rglob("*") if p.is_file() and out not in p.parents]
    assert outside == []
    assert not (tmp_path / "results" / "aco_tuning_grid.csv").exists()
