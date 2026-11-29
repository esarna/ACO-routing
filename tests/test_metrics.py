import math

import pytest

from src.metrics import time_metrics
from src.structures_and_data.result import RouteResult


def history(*steps):
    return [{"iteration": i, "best_cost": cost, "best_path": path, "time_ms": 10.0 * (i + 1)}
            for i, (cost, path) in enumerate(steps)]


def test_time_stops_at_last_route_change():
    steps = [(None, None), (20.0, ["a", "x", "b"]), (10.4, ["a", "y", "b"]), (10.0, ["a", "b"]), (10.0, ["a", "b"])]
    times = time_metrics(RouteResult(["a", "b"], 10.0, 51.0, history(*steps)), optimal_cost=10.0)
    assert times == {"time_ms": 40.0, "stable_iteration": 4, "max_iterations": 5, "first_route_time_ms": 20.0,
                     "adaptation_time_ms": 30.0, "total_time_ms": 51.0}


def test_longer_budget_without_changes_keeps_the_same_time():
    route = (10.0, ["a", "b"])
    short, long = (time_metrics(RouteResult(["a", "b"], 10.0, 10.0 * n, history(*[route] * n)), 10.0)
                   for n in (5, 500))
    assert short["time_ms"] == long["time_ms"] == 10.0
    assert short["stable_iteration"] == long["stable_iteration"] == 1
    assert (short["max_iterations"], long["max_iterations"]) == (5, 500)
    assert long["total_time_ms"] == 5000.0


def test_stable_but_bad_route_never_adapts():
    times = time_metrics(RouteResult(["a", "x"], 20.0, 10.0, history((20.0, ["a", "x"]))), optimal_cost=10.0)
    assert times["time_ms"] == 10.0 and times["adaptation_time_ms"] is None


def test_no_route_has_no_time_except_budget():
    times = time_metrics(RouteResult(None, math.inf, 12.0, history((None, None))), optimal_cost=10.0)
    assert times == {"time_ms": None, "stable_iteration": None, "max_iterations": 1,
                     "first_route_time_ms": None,
                     "adaptation_time_ms": None, "total_time_ms": 12.0}


def test_setup_time_is_added():
    times = time_metrics(RouteResult(["a", "b"], 10.0, 10.0, history((10.0, ["a", "b"]))), 10.0, setup_ms=3.0)
    assert times["time_ms"] == times["first_route_time_ms"] == times["total_time_ms"] == pytest.approx(13.0)
