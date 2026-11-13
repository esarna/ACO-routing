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


def adaptation_iteration(history, optimal_cost, threshold=1.05):
    if optimal_cost is None or math.isinf(optimal_cost):
        return None
    for entry in history:
        if entry["best_cost"] is not None and entry["best_cost"] <= threshold * optimal_cost:
            return entry["iteration"] + 1
    return None
