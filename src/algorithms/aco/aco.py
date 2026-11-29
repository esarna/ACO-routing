import time
import random
import networkx as nx

from src.structures_and_data.result import RouteResult

class AntColonyRouteFinder:
    def __init__(self, graph: nx.Graph, alpha: float = 1.0, beta: float = 2.0, rho: float = 0.1, q: float = 100.0,
                 seed: int | None = None):
        """
        - alpha: waga feromonu
        - beta: waga heurystyki
        - rho: współczynnik parowania feromonu (0 < rho < 1)
        - q: stała ilości pozostawianego feromonu
        - seed: ziarno własnego generatora losowego (ten sam seed -> ten sam wynik)
        """
        #można ewentualnie dodać mechanizm dynamicznego parowania feremonów w zależności od obciążenia łącza
        self.graph = graph
        self.alpha = alpha
        self.beta = beta
        self.rho = rho
        self.q = q
        self.rng = random.Random(seed)

        self.pheromones = {}
        self._initialize_pheromones()

    def _initialize_pheromones(self):
        self.pheromones.clear()
        num_edges = max(len(self.graph.edges()), 1)
        for u, v in self.graph.edges():
            weight = self.graph[u][v].get('weight', 1.0)
            initial_tau = 1.0 / (weight * num_edges)
            self.pheromones[(u, v)] = initial_tau
            self.pheromones[(v, u)] = initial_tau

    def _get_pheromone(self, u, v) -> float:
        if (u, v) in self.pheromones:
            return self.pheromones[(u, v)]
        elif (v, u) in self.pheromones:
            return self.pheromones[(v, u)]
        return 1.0

    def _set_pheromone(self, u, v, val):
        self.pheromones[(u, v)] = val
        self.pheromones[(v, u)] = val

    def find_route(self, start, target, num_ants: int = 20, num_iterations: int = 50) -> RouteResult:
        start_time = time.perf_counter()
        
        best_path = None
        best_cost = float('inf')
        history = []

        for iteration in range(num_iterations):
            all_paths = []
            
            for _ in range(num_ants):
                path = self._construct_ant_path(start, target)
                if path and path[-1] == target:
                    cost = self._calculate_path_cost(path)
                    all_paths.append((path, cost))
                    if cost < best_cost:
                        best_cost = cost
                        best_path = path

            for edge in self.pheromones:
                self.pheromones[edge] *= (1.0 - self.rho)

            for path, cost in all_paths:
                if cost > 0:
                    deposit = self.q / cost
                    for i in range(len(path) - 1):
                        u, v = path[i], path[i+1]
                        current_tau = self._get_pheromone(u, v)
                        self._set_pheromone(u, v, current_tau + deposit)

            history.append({
                'iteration': iteration,
                'best_cost': best_cost if best_cost != float('inf') else None,
                'best_path': best_path,
                'time_ms': (time.perf_counter() - start_time) * 1000  # od startu do końca tej iteracji
            })

        execution_time = (time.perf_counter() - start_time) * 1000  # ms, jak w dijkstra()
        final_cost = best_cost if best_cost != float('inf') else float('inf')
        
        result = RouteResult(path=best_path, cost=final_cost, time=execution_time, history=history)
        return result

    def _construct_ant_path(self, start, target) -> list | None:
        current = start
        path = [current]
        visited = {current}
        max_steps = len(self.graph) * 2
        
        for _ in range(max_steps):
            if current == target:
                break
            
            neighbors = list(self.graph.neighbors(current))
            unvisited_neighbors = [n for n in neighbors if n not in visited]
            
            if not unvisited_neighbors:
                break
                
            probabilities = []
            total = 0.0
            
            for n in unvisited_neighbors:
                weight = self.graph[current][n].get('weight', 1.0)
                tau = self._get_pheromone(current, n)
                eta = 1.0 / max(weight, 1e-5)

                prob = (tau ** self.alpha) * (eta ** self.beta)
                probabilities.append((n, prob))
                total += prob
                
            if total == 0.0 or not probabilities:
                next_node = self.rng.choice(unvisited_neighbors)
            else:
                r = self.rng.uniform(0, total)
                upto = 0.0
                next_node = unvisited_neighbors[-1]
                for n, prob in probabilities:
                    upto += prob
                    if upto >= r:
                        next_node = n
                        break
                        
            path.append(next_node)
            visited.add(next_node)
            current = next_node
            
        return path if path and path[-1] == target else None

    def _calculate_path_cost(self, path) -> float:
        cost = 0.0
        for i in range(len(path) - 1):
            u, v = path[i], path[i+1]
            cost += self.graph[u][v].get('weight', 1.0)
        return cost

    def reroute(self, new_graph: nx.Graph, start, target, num_ants: int = 10, num_iterations: int = 10) -> RouteResult:
        """
        rerouting - aktualizuje sieć po przykładowo awarii
        i pozwala mrówkom szybko przystosować się do nowych warunków z zachowaniem dotychczasowej pamięci, czyli feromonów.
        """
        setup_start = time.perf_counter()
        self.graph = new_graph

        for u, v in list(self.pheromones):
            if not self.graph.has_edge(u, v):
                del self.pheromones[(u, v)]

        current_edges = set(self.graph.edges())
        for u, v in current_edges:
            if (u, v) not in self.pheromones and (v, u) not in self.pheromones:
                weight = self.graph[u][v].get('weight', 1.0)
                self._set_pheromone(u, v, 1.0 / (weight * max(len(current_edges), 1)))

        # usuwanie feromonów z uszkodzonych łączy to też część reakcji na awarię, więc wlicza się do czasu
        setup_ms = (time.perf_counter() - setup_start) * 1000
        result = self.find_route(start, target, num_ants=num_ants, num_iterations=num_iterations)
        result.time += setup_ms
        for entry in result.history:
            entry['time_ms'] += setup_ms
        return result
