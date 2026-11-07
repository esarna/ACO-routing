# FUNKCJA shortest_path(G, source, target, weight):
#     start ← zmierz czas
#
#     JEŚLI source lub target nie ma w G:
#         ZWRÓĆ brak trasy
#
#     dist ← {source: 0}            # najlepszy znany koszt dotarcia do węzła
#     prev ← {}                     # skąd przyszliśmy do węzła (do odtworzenia trasy)
#     visited ← pusty zbiór         # węzły z ostatecznym kosztem
#     kolejka ← kopiec z (0, source)
#
#     DOPÓKI kolejka niepusta:
#         (d, u) ← zdejmij element o najmniejszym koszcie
#         JEŚLI u w visited: POMIŃ          # stary, nieaktualny wpis w kopcu
#         dodaj u do visited
#         JEŚLI u == target: PRZERWIJ       # koszt do celu jest już ostateczny
#
#         DLA każdego sąsiada v węzła u:
#             JEŚLI v w visited: POMIŃ
#             w ← waga krawędzi (u, v)
#             JEŚLI w < 0: BŁĄD
#             nowy ← d + w
#             JEŚLI nowy < dist[v] (lub v jeszcze nieznany):
#                 dist[v] ← nowy
#                 prev[v] ← u
#                 wrzuć (nowy, v) do kolejki
#
#     JEŚLI target nie w visited:
#         ZWRÓĆ brak trasy (path=None, cost=inf, czas)
#
#     # odtworzenie trasy od końca
#     path ← [target]
#     DOPÓKI ostatni element path ≠ source:
#         dopisz prev[ostatni]
#     odwróć path
#
#     ZWRÓĆ (path, dist[target], czas)
#
#
# FUNKCJA reroute(G, source, target, failed_edges, failed_nodes, weight):
#     G2 ← G bez failed_edges i failed_nodes     # np. nx.restricted_view
#     ZWRÓĆ shortest_path(G2, source, target, weight)

import heapq
import math
import time

import networkx as nx

from src.result import RouteResult


def dijkstra(graph, start, target, weight="weight"):
    t0 = time.perf_counter()

    if start not in graph or target not in graph:
        return RouteResult(None, math.inf, (time.perf_counter() - t0) * 1000)

    dist = {start: 0}
    prev = {}
    visited = set()
    heap = [(0, 0, start)]  # (koszt, licznik, wezel)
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
        return RouteResult(None, math.inf, time_ms)

    # odtworzenie trasy od konca
    path = [target]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()

    return RouteResult(path, dist[target], time_ms)


# FUNKCJA reroute(graph, start, target, failed_edges = (), failed_nodes = (), weight = "weight"):
#
#       # 1. "zasłoń" uszkodzone elementy (oryginalny graf zostaje nietknięty)
#       G2 ← widok grafu graph BEZ węzłów failed_nodes i BEZ krawędzi failed_edges
#            # w Pythonie: nx.restricted_view(graph, failed_nodes, failed_edges)
#            # UWAGA: najpierw węzły, potem krawędzie
#
#       # 2. policz trasę od nowa na tym, co zostało
#       wynik ← dijkstra(G2, start, target, weight)
#
#       ZWRÓĆ wynik


def reroute(graph, start, target, failed_edges = (), failed_nodes = (),  weight="weight"):
    G2 = nx.restricted_view(graph, failed_nodes, failed_edges)
    res = dijkstra(G2, start, target, weight)
    return res
