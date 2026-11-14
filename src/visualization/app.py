"""Okno pygame: Dijkstra (lewo) i ACO (prawo) na tym samym scenariuszu, pod spodem zbieżność i tabela."""
import math

import pygame

from src.metrics import cost_ratio, route_hops

WIDTH, HEIGHT = 1280, 820
MARGIN = 24
TOP = 20
PANEL_HEIGHT = 500
BOTTOM_TOP = TOP + PANEL_HEIGHT + MARGIN
BOTTOM_HEIGHT = HEIGHT - BOTTOM_TOP - 48
FAILURE_HOLD_S = 1.0

BG = (250, 250, 249)
BORDER = (228, 228, 231)
TEXT = (39, 39, 42)
MUTED = (113, 113, 122)
EDGE = (212, 212, 216)
NODE = (82, 82, 91)
ROUTE = (37, 99, 235)
OLD_ROUTE = (191, 219, 254)
FAIL = (220, 38, 38)
PHEROMONE = (217, 119, 6)


class Fonts:
    def __init__(self):
        family = "helveticaneue,helvetica,arial"
        self.title = pygame.font.SysFont(family, 17, bold=True)
        self.text = pygame.font.SysFont(family, 15)
        self.small = pygame.font.SysFont(family, 13)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def text(surface, font, value, pos, color=TEXT, anchor="topleft"):
    image = font.render(value, True, color)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


def dashed_line(surface, color, start, end, dash=6, gap=4):
    (x1, y1), (x2, y2) = start, end
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0:
        return
    dx, dy = (x2 - x1) / length, (y2 - y1) / length
    pos = 0.0
    while pos < length:
        stop = min(pos + dash, length)
        pygame.draw.line(surface, color, (x1 + dx * pos, y1 + dy * pos), (x1 + dx * stop, y1 + dy * stop))
        pos = stop + gap


def project(graph, rect, padding=24):
    """lon/lat -> piksele w rect, z zachowaniem proporcji (rzut równoodległościowy)."""
    lats = [graph.nodes[n]["lat"] for n in graph]
    lons = [graph.nodes[n]["lon"] for n in graph]
    scale_x = math.cos(math.radians(sum(lats) / len(lats)))
    xs = {n: graph.nodes[n]["lon"] * scale_x for n in graph}
    ys = {n: graph.nodes[n]["lat"] for n in graph}
    span_x = max(max(xs.values()) - min(xs.values()), 1e-9)
    span_y = max(max(ys.values()) - min(ys.values()), 1e-9)
    inner = rect.inflate(-2 * padding, -2 * padding)
    scale = min(inner.width / span_x, inner.height / span_y)
    offset_x = inner.centerx - (min(xs.values()) + span_x / 2) * scale
    offset_y = inner.centery + (min(ys.values()) + span_y / 2) * scale
    return {n: (offset_x + xs[n] * scale, offset_y - ys[n] * scale) for n in graph}


def path_edges(path):
    return [] if path is None else list(zip(path, path[1:]))


class Renderer:
    def __init__(self, sim, topology):
        self.sim = sim
        self.topology = topology
        self.fonts = Fonts()
        panel_width = (WIDTH - 3 * MARGIN) // 2
        self.left = pygame.Rect(MARGIN, TOP, panel_width, PANEL_HEIGHT)
        self.right = pygame.Rect(2 * MARGIN + panel_width, TOP, panel_width, PANEL_HEIGHT)
        self.chart = pygame.Rect(MARGIN, BOTTOM_TOP, panel_width, BOTTOM_HEIGHT)
        self.table = pygame.Rect(2 * MARGIN + panel_width, BOTTOM_TOP, panel_width, BOTTOM_HEIGHT)
        graph_area = pygame.Rect(0, 0, panel_width, PANEL_HEIGHT - 40)
        local = project(sim.graph, graph_area)
        self.pos_left = {n: (x + self.left.x, y + self.left.y + 40) for n, (x, y) in local.items()}
        self.pos_right = {n: (x + self.right.x, y + self.right.y + 40) for n, (x, y) in local.items()}

    # --- graf -----------------------------------------------------------------------------------

    def draw_base(self, surface, pos):
        for u, v in self.sim.graph.edges():
            pygame.draw.aaline(surface, EDGE, pos[u], pos[v])

    def draw_route(self, surface, pos, path, color, width=3):
        for u, v in path_edges(path):
            pygame.draw.line(surface, color, pos[u], pos[v], width)

    def draw_failure(self, surface, pos):
        sim = self.sim
        if sim.failure_kind == "edge":
            u, v = sim.failed_element
            pygame.draw.line(surface, FAIL, pos[u], pos[v], 3)
            center = ((pos[u][0] + pos[v][0]) / 2, (pos[u][1] + pos[v][1]) / 2)
        else:
            center = pos[sim.failed_element]
            pygame.draw.circle(surface, FAIL, center, 9, 2)
        x, y = center
        pygame.draw.line(surface, FAIL, (x - 5, y - 5), (x + 5, y + 5), 3)
        pygame.draw.line(surface, FAIL, (x - 5, y + 5), (x + 5, y - 5), 3)

    def draw_nodes(self, surface, pos):
        sim = self.sim
        for n in sim.graph:
            if n not in (sim.source, sim.target):
                pygame.draw.aacircle(surface, NODE, pos[n], 3)
        for n in (sim.source, sim.target):
            x, y = pos[n]
            pygame.draw.aacircle(surface, TEXT, (x, y), 6)
            label = sim.graph.nodes[n].get("label") or n
            text(surface, self.fonts.small, label, (x + 9, y - 8), TEXT)

    def draw_panel_frame(self, surface, rect, title, subtitle):
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        title_rect = text(surface, self.fonts.title, title, (rect.x + 14, rect.y + 12))
        text(surface, self.fonts.text, subtitle, (title_rect.right + 12, rect.y + 13), MUTED)

    def draw_dijkstra(self, surface, failed):
        sim, pos = self.sim, self.pos_left
        self.draw_base(surface, pos)
        if failed:
            self.draw_route(surface, pos, sim.dijkstra_before.path, OLD_ROUTE)
            self.draw_route(surface, pos, sim.dijkstra_after.path, ROUTE)
            self.draw_failure(surface, pos)
            subtitle = "po awarii" if sim.dijkstra_after.path else "po awarii: brak trasy"
        else:
            self.draw_route(surface, pos, sim.dijkstra_before.path, ROUTE)
            subtitle = "przed awarią"
        self.draw_nodes(surface, pos)
        self.draw_panel_frame(surface, self.left, "Dijkstra", subtitle)

    def draw_aco(self, surface, frame):
        sim, pos = self.sim, self.pos_right
        self.draw_base(surface, pos)
        top = max(frame.pheromones.values(), default=0) or 1
        for edge, tau in sorted(frame.pheromones.items(), key=lambda item: item[1]):
            u, v = tuple(edge)
            t = tau / top
            pygame.draw.line(surface, lerp(EDGE, PHEROMONE, t), pos[u], pos[v], 1 + round(5 * t))
        self.draw_route(surface, pos, frame.best_path, ROUTE)
        if frame.phase == "after":
            self.draw_failure(surface, pos)
        self.draw_nodes(surface, pos)
        total = sim.num_iterations if frame.phase == "before" else sim.reroute_iterations
        phase = "przed awarią" if frame.phase == "before" else "po awarii"
        self.draw_panel_frame(surface, self.right, "ACO", f"{phase}, iteracja {frame.iteration}/{total}")
        text(surface, self.fonts.small, "grubość łącza = feromon",
             (self.right.right - 14, self.right.y + 15), MUTED, anchor="topright")

    # --- wykres zbieżności ----------------------------------------------------------------------

    def draw_chart(self, surface, index):
        sim, rect = self.sim, self.chart
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        text(surface, self.fonts.title, "Najlepszy koszt trasy [ms]", (rect.x + 14, rect.y + 12))

        plot = pygame.Rect(rect.x + 60, rect.y + 44, rect.width - 80, rect.height - 76)
        n_total = len(sim.frames)
        costs = [f.best_cost for f in sim.frames if f.best_cost is not None]
        for result in (sim.dijkstra_before, sim.dijkstra_after):
            if result is not None and result.path is not None:
                costs.append(result.cost)
        low, high = min(costs) * 0.95, max(costs) * 1.05

        def to_xy(iteration, cost):
            x = plot.x + (iteration / n_total) * plot.width
            y = plot.bottom - (cost - low) / (high - low) * plot.height
            return x, y

        for k in range(4):
            cost = low + (high - low) * k / 3
            _, y = to_xy(0, cost)
            pygame.draw.line(surface, BORDER, (plot.x, y), (plot.right, y))
            text(surface, self.fonts.small, f"{cost:.1f}", (plot.x - 8, y), MUTED, anchor="midright")
        pygame.draw.line(surface, MUTED, plot.bottomleft, plot.bottomright)
        for iteration in sorted({0, sim.num_iterations, n_total}):
            x, _ = to_xy(iteration, low)
            text(surface, self.fonts.small, str(iteration), (x, plot.bottom + 4), MUTED, anchor="midtop")

        dashed_line(surface, MUTED, to_xy(0, sim.dijkstra_before.cost),
                    to_xy(sim.num_iterations, sim.dijkstra_before.cost))
        failed = sim.frames[index].phase == "after"
        if failed:
            x, _ = to_xy(sim.num_iterations, low)
            pygame.draw.line(surface, FAIL, (x, plot.y), (x, plot.bottom))
            if sim.dijkstra_after.path is not None:
                dashed_line(surface, MUTED, to_xy(sim.num_iterations, sim.dijkstra_after.cost),
                            to_xy(n_total, sim.dijkstra_after.cost))

        for phase in ("before", "after"):
            points = [to_xy(i + 1, f.best_cost) for i, f in enumerate(sim.frames[:index + 1])
                      if f.phase == phase and f.best_cost is not None]
            if len(points) > 1:
                pygame.draw.lines(surface, PHEROMONE, False, points, 2)

        legend_y = rect.y + 15
        x = rect.right - 14
        legend = text(surface, self.fonts.small, "Dijkstra (optimum)", (x, legend_y), MUTED, anchor="topright")
        dashed_line(surface, MUTED, (legend.x - 26, legend.centery), (legend.x - 6, legend.centery))
        legend = text(surface, self.fonts.small, "ACO", (legend.x - 40, legend_y), MUTED, anchor="topright")
        pygame.draw.line(surface, PHEROMONE, (legend.x - 26, legend.centery), (legend.x - 6, legend.centery), 2)

    # --- tabela ---------------------------------------------------------------------------------

    def table_rows(self, index):
        sim = self.sim
        frame = sim.frames[index]
        before = frame if frame.phase == "before" else sim.frames_before()[-1]
        rows = [
            ("Dijkstra, przed", sim.dijkstra_before.path, sim.dijkstra_before.cost,
             sim.dijkstra_before.cost, sim.dijkstra_before.time),
            ("ACO, przed", before.best_path, before.best_cost, sim.dijkstra_before.cost, before.time_ms),
        ]
        if frame.phase == "after":
            optimal = sim.dijkstra_after.cost if sim.dijkstra_after.path is not None else None
            rows += [
                ("Dijkstra, po awarii", sim.dijkstra_after.path, optimal, optimal, sim.dijkstra_after.time),
                ("ACO, po awarii", frame.best_path, frame.best_cost, optimal, frame.time_ms),
            ]
        else:
            rows += [("Dijkstra, po awarii", None, None, None, None), ("ACO, po awarii", None, None, None, None)]
        return rows

    def draw_table(self, surface, index):
        rect = self.table
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        text(surface, self.fonts.title, "Statystyki", (rect.x + 14, rect.y + 12))

        columns = [("", 14, "topleft"), ("koszt [ms]", 250, "topright"), ("koszt / opt.", 360, "topright"),
                   ("skoki", 440, "topright"), ("czas [ms]", rect.width - 14, "topright")]
        y = rect.y + 46
        for name, x, anchor in columns:
            text(surface, self.fonts.small, name, (rect.x + x, y), MUTED, anchor=anchor)
        y += 22
        pygame.draw.line(surface, BORDER, (rect.x + 14, y - 4), (rect.right - 14, y - 4))

        for name, path, cost, optimal, time_ms in self.table_rows(index):
            if time_ms is None:
                values = ["–"] * 4
            else:
                ratio = cost_ratio(cost, optimal)
                values = ["brak" if cost is None else f"{cost:.2f}",
                          "–" if ratio is None else f"{ratio:.3f}",
                          "–" if path is None else str(route_hops(path)),
                          f"{time_ms:.3f}" if name.startswith("Dijkstra") else f"{time_ms:.1f}"]
            text(surface, self.fonts.text, name, (rect.x + 14, y))
            for value, (_, x, anchor) in zip(values, columns[1:]):
                text(surface, self.fonts.text, value, (rect.x + x, y), anchor=anchor)
            y += 24

        note = self.note(index)
        if note:
            text(surface, self.fonts.small, note, (rect.x + 14, rect.bottom - 26), MUTED)

    def note(self, index):
        sim = self.sim
        if sim.failed_element is None:
            return "Na trasie Dijkstry nie ma elementu do uszkodzenia, scenariusz bez awarii."
        frame = sim.frames[index]
        if frame.phase != "after":
            return ""
        if sim.dijkstra_after.path is None:
            return "Awaria odcięła cel od źródła, żaden algorytm nie ma trasy."
        if frame.route_survived:
            return "Trasa ACO sprzed awarii przetrwała i jest tańsza od wyniku po awarii."
        iteration = sim.adaptation_iteration()
        if iteration is not None and frame.iteration >= iteration:
            return f"ACO w granicach 5% od optimum po {iteration}. iteracji po awarii."
        return ""

    # --- całość ---------------------------------------------------------------------------------

    def draw(self, surface, index, paused):
        sim = self.sim
        frame = sim.frames[index]
        surface.fill(BG)
        self.draw_dijkstra(surface, frame.phase == "after")
        self.draw_aco(surface, frame)
        self.draw_chart(surface, index)
        self.draw_table(surface, index)

        source = sim.graph.nodes[sim.source].get("label") or sim.source
        target = sim.graph.nodes[sim.target].get("label") or sim.target
        if sim.failed_element is None:
            failure = "brak"
        elif sim.failure_kind == "edge":
            failure = "łącze {}–{}".format(*sim.failed_element)
        else:
            failure = f"węzeł {sim.failed_element}"
        info = f"{self.topology}   z {source} ({sim.source}) do {target} ({sim.target})   awaria: {failure}"
        text(surface, self.fonts.small, info, (MARGIN, HEIGHT - 30), MUTED)
        controls = ("PAUZA   " if paused else "") + "spacja: pauza   strzałki: krok   R: od nowa   Esc: wyjście"
        text(surface, self.fonts.small, controls, (WIDTH - MARGIN, HEIGHT - 30), MUTED, anchor="topright")


def run(sim, topology, speed=10.0):
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(f"Dijkstra vs ACO: {topology}")
    renderer = Renderer(sim, topology)
    clock = pygame.time.Clock()
    last = len(sim.frames) - 1
    index, paused, elapsed = 0, False, 0.0

    running = True
    while running:
        dt = clock.tick(60) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_r:
                    index, paused, elapsed = 0, False, 0.0
                elif event.key == pygame.K_RIGHT:
                    index, paused = min(index + 1, last), True
                elif event.key == pygame.K_LEFT:
                    index, paused = max(index - 1, 0), True

        if not paused and index < last:
            elapsed += dt
            duration = 1 / speed
            if sim.frames[index].phase == "before" and sim.frames[index + 1].phase == "after":
                duration += FAILURE_HOLD_S
            if elapsed >= duration:
                index, elapsed = index + 1, 0.0

        renderer.draw(screen, index, paused)
        pygame.display.flip()

    pygame.quit()
