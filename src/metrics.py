import math

OPTIMAL_RATIO = 1.000001
TIE_TOLERANCE = 1e-9


def cost_ratio(cost, optimal_cost):
    if cost is None or optimal_cost is None or math.isinf(cost) or math.isinf(optimal_cost):
        return None
    return cost / optimal_cost


def relative_cost_gap(cost, optimal_cost):
    ratio = cost_ratio(cost, optimal_cost)
    return None if ratio is None else (ratio - 1) * 100


def route_hops(path):
    return None if path is None else len(path) - 1


def adaptation_entry(history, optimal_cost, threshold=1.05):
    if optimal_cost is None or math.isinf(optimal_cost):
        return None
    for entry in history:
        if entry["best_cost"] is not None and entry["best_cost"] <= threshold * optimal_cost:
            return entry
    return None


def adaptation_iteration(history, optimal_cost, threshold=1.05):
    entry = adaptation_entry(history, optimal_cost, threshold)
    return None if entry is None else entry["iteration"] + 1


def stable_entry(history):
    """Iteracja, w której najlepsza trasa zmieniła się ostatni raz (None, jeśli trasy nie ma)."""
    stable, path = None, None
    for entry in history:
        if entry["best_path"] != path:
            stable, path = entry, entry["best_path"]
    return stable


def time_metrics(result, optimal_cost=None, setup_ms=0.0):
    """Czasy jednego wyniku w ms, liczone od startu. None = zdarzenie nie nastąpiło (np. brak trasy).

    - time_ms: do ustabilizowania trasy, czyli do końca iteracji, po której już się nie zmieniła;
      nie obejmuje reszty budżetu, w której ACO niczego już nie poprawiło
    - stable_iteration: numer tej iteracji (od 1), czyli w której iteracji ACO znalazło końcową trasę
    - max_iterations: ile iteracji ACO wykonało łącznie (budżet)
    - first_route_time_ms: do pierwszej działającej trasy
    - adaptation_time_ms: do pierwszej trasy najwyżej 5% droższej od optimum
    - total_time_ms: cały budżet iteracji

    Dijkstra nie ma iteracji i zwraca od razu optimum, więc wszystkie jej czasy są równe.
    setup_ms to dodatkowy czas przygotowania przed startem (np. utworzenie nowego obiektu ACO).
    """
    total = result.time + setup_ms
    if result.history is None:
        time_ms = total if result.path is not None else None
        return {"time_ms": time_ms, "stable_iteration": None, "max_iterations": None,
                "first_route_time_ms": time_ms, "adaptation_time_ms": time_ms, "total_time_ms": total}

    stable = stable_entry(result.history)
    first = next((entry for entry in result.history if entry["best_path"] is not None), None)
    adapted = adaptation_entry(result.history, optimal_cost)

    def at(entry):
        return None if entry is None else entry["time_ms"] + setup_ms

    return {"time_ms": at(stable), "stable_iteration": None if stable is None else stable["iteration"] + 1,
            "max_iterations": len(result.history), "first_route_time_ms": at(first),
            "adaptation_time_ms": at(adapted), "total_time_ms": total}
