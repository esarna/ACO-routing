"""ACO dla wspólnego przydziału tras: mrówka wybiera trasę kandydacką dla każdego przepływu.

Feromon tau[i][p] należy do pary (przepływ, trasa). eta = (c_min / c_p) / u, gdzie u to największe
wykorzystanie łącza na trasie po dodaniu przepływu. Aktualizacja jak w hyper-cube (Blum, Dorigo 2004):
tau <- (1 - rho) * tau + rho * [para należy do najlepszego dotąd przydziału].
"""
import random
import time

from src.multiflow.methods import history_entry
from src.multiflow.model import evaluate


class AssignmentColony:
    def __init__(self, instance, alpha=0.5, beta=0.5, rho=0.1, ants=10, iterations=50, seed=0):
        if instance.disconnected:
            raise ValueError(f"przepływy bez trasy: {instance.disconnected}")
        self.instance = instance
        self.alpha, self.beta, self.rho = alpha, beta, rho
        self.ants, self.iterations = ants, iterations
        self.rng = random.Random(seed)
        self.tau = [[1.0] * len(c) for c in instance.candidates]
        self.short = [[(min(x.cost for x in cands) / c.cost) ** beta for c in cands]
                      for cands in instance.candidates]

    def construct(self):
        inst, rng = self.instance, self.rng
        cap = inst.capacity
        loads = [0] * len(inst.edges)
        order = list(range(len(inst.flows)))
        rng.shuffle(order)
        choice = [None] * len(order)
        for i in order:
            demand = inst.flows[i].demand
            cands, tau, short = inst.candidates[i], self.tau[i], self.short[i]
            weights = []
            for p, cand in enumerate(cands):
                u = max((loads[e] + demand) / cap[e] for e in cand.edges)
                weights.append(tau[p] ** self.alpha * short[p] * (1.0 / u) ** self.beta)
            pick = rng.random() * sum(weights)
            p = len(weights) - 1
            for q, w in enumerate(weights):
                pick -= w
                if pick < 0:
                    p = q
                    break
            choice[i] = p
            for e in cands[p].edges:
                loads[e] += demand
        return evaluate(inst, tuple(choice))

    def update(self, best):
        keep = 1.0 - self.rho
        for i, tau in enumerate(self.tau):
            for p in range(len(tau)):
                tau[p] = keep * tau[p] + (self.rho if best.choice[i] == p else 0.0)

    def run(self):
        t0 = time.perf_counter()
        best, history, built = None, [], 0
        for _ in range(self.iterations):
            for _ in range(self.ants):
                solution = self.construct()
                built += 1
                if best is None or solution.key() < best.key():
                    best = solution
                    history.append(history_entry(built, t0, solution))
            self.update(best)
        return {"solution": best, "history": history, "constructions": built,
                "time_ms": (time.perf_counter() - t0) * 1000}
