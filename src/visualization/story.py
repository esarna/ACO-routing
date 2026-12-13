"""Narracja demonstracji i nazwy elementów. Nie zależy od pygame."""
from src.visualization.frames import route_survives

WITHIN = 1.05


def name(graph, node):
    label = graph.nodes[node].get("label")
    return f"{label}" if label else f"węzeł {node}"


def element_text(sim, phase):
    element = phase.new_failure
    if sim.failure_kind == "node":
        return f"węzeł {name(sim.graph, element)}"
    return f"łącze {name(sim.graph, element[0])} – {name(sim.graph, element[1])}"


def gap(cost, optimum):
    return 100 * (cost / optimum - 1)


def gap_text(cost, optimum):
    value = gap(cost, optimum)
    return "równa optimum" if value < 1e-6 else f"+{value:.1f}% od optimum"


def phase_title(sim, k):
    if k == 0:
        return "Przed awarią"
    phase = sim.phases[k]
    return f"Awaria {k}: {element_text(sim, phase)}" if sim.n_failures > 1 else f"Awaria: {element_text(sim, phase)}"


def phase_result(sim, k):
    """Krótki wynik zakończonej fazy (do listy faz)."""
    phase = sim.phases[k]
    final = phase.final
    if final.best_cost is None:
        return "ACO bez trasy"
    return gap_text(final.best_cost, phase.optimum.cost)


def short_result(sim, k):
    """Wynik fazy w kilku znakach (lista faz w panelu)."""
    phase = sim.phases[k]
    if phase.final.best_cost is None:
        return "brak trasy"
    value = gap(phase.final.best_cost, phase.optimum.cost)
    return "= optimum" if value < 1e-6 else f"+{value:.1f}%"


def narrate(sim, tick):
    """(tytuł, opis) dla bieżącej klatki."""
    phase_index, iteration = sim.ticks[tick]
    phase = sim.phases[phase_index]
    frame = phase.frames[iteration]
    last_phase = phase_index == len(sim.phases) - 1
    ants = phase.ants

    if phase_index == 0 and iteration == 0:
        return ("Start: kolonia zaczyna od równego feromonu",
                f"Mrówki idą ze źródła S do celu T i wybierają łącza losowo: chętniej te z większym feromonem "
                f"i mniejszym opóźnieniem. W każdej iteracji wychodzi {ants} mrówek, budżet to {phase.iterations} "
                f"iteracji. Dijkstra (niebieska linia) wyznacza optimum do porównania.")

    if iteration == 0:
        previous = sim.phases[phase_index - 1].final.best_path
        survived = route_survives(previous, phase.graph)
        route = ("Dotychczasowa trasa ACO nadal działa, ale kolonia i tak szuka od nowa przez cały budżet."
                 if survived else "Awaria przerwała dotychczasową trasę ACO.")
        memory = ("Wariant warm: feromon na uszkodzonym elemencie znika, na pozostałych łączach zostaje."
                  if sim.variant == "warm" else
                  "Wariant cold: kolonia zaczyna od feromonu początkowego, bez pamięci poprzednich faz.")
        return (phase_title(sim, phase_index),
                f"{route} {memory} Dijkstra liczy nowe optimum: {phase.optimum.cost:.2f} ms.")

    stage = "Eksploracja" if phase_index == 0 else "Adaptacja po awarii"
    reached = frame.reached
    if iteration == phase.iterations:
        if frame.best_cost is None:
            result = "ACO nie znalazło trasy w budżecie (liczone jako porażka)."
        else:
            g = gap(frame.best_cost, phase.optimum.cost)
            within = "mieści się" if frame.best_cost <= WITHIN * phase.optimum.cost else "nie mieści się"
            result = (f"Najlepsza trasa ACO: {frame.best_cost:.2f} ms, optimum Dijkstry: {phase.optimum.cost:.2f} ms "
                      f"({gap_text(frame.best_cost, phase.optimum.cost)}; {within} w progu 5%). "
                      f"Znaleziona w iteracji {frame.best_iteration} z {phase.iterations}.")
            if g < 1e-6:
                result += " ACO doszło do optimum."
        title = "Koniec przebiegu: porównanie z Dijkstrą" if last_phase else f"{stage}: koniec budżetu"
        return title, result

    walk = f"{reached} z {len(frame.walks)} mrówek doszło do celu."
    if frame.improved:
        change = (f"Nowa najlepsza trasa: {frame.best_cost:.2f} ms "
                  f"({gap_text(frame.best_cost, phase.optimum.cost)}).")
    elif frame.best_cost is None:
        change = "Kolonia nie ma jeszcze żadnej trasy do celu."
    else:
        change = f"Najlepsza trasa bez zmian (z iteracji {frame.best_iteration})."
    return (f"{stage} · iteracja {iteration} z {phase.iterations}",
            f"{walk} Feromon paruje o {100 * sim.config['rho']:.0f}% na iterację, a mrówki, które doszły, "
            f"odkładają go na swojej trasie (więcej na krótszej). {change}")
