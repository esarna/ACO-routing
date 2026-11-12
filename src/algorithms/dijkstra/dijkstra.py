
import heapq
import math
import time

import networkx as nx

from src.structures_and_data.result import RouteResult


def dijkstra(graph, start, target, weight="weight"):

    t0 = time.perf_counter()

    if start not in graph or target not in graph:
        return RouteResult(None, math.inf, (time.perf_counter() - t0) * 1000, history=None)

    dist = {start: 0}
    prev = {}
    visited = set()
    heap = [(0, 0, start)]  # (cost, insertion counter, node)
    counter = 1

    while heap:
        d, _, u = heapq.heappop(heap)
        if u in visited:
            continue
        else:
            visited.add(u)

        if u == target:
            break

        for v, data in graph[u].items():
            if v in visited:
                continue
            w = data.get(weight, 1)
            if w < 0:
                raise ValueError(f"Ujemna waga krawedzi ({u}, {v}): {w}")
            nowy = d + w
            if nowy < dist.get(v, math.inf):
                dist[v] = nowy
                prev[v] = u
                heapq.heappush(heap, (nowy, counter, v))
                counter += 1

    time_ms = (time.perf_counter() - t0) * 1000

    if target not in visited:
        return RouteResult(None, math.inf, time_ms, history=None)

    # reconstruct the path by following predecessors from target to start
    path = [target]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()

    return RouteResult(path, dist[target], time_ms, history=None)


def reroute(graph, start, target, failed_edges = (), failed_nodes = (),  weight="weight"):
    G2 = nx.restricted_view(graph, failed_nodes, failed_edges)
    res = dijkstra(G2, start, target, weight)
    return res
