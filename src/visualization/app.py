"""Okno pygame: Dijkstra (lewo) i ACO (prawo) na tym samym scenariuszu.

Pod panelami: wykres zbieżności ACO, tabela statystyk i pasek odtwarzania.
"""
import math

import pygame

from src.metrics import relative_cost_gap, route_hops

WIDTH, HEIGHT = 1280, 880
MARGIN = 20
PANEL_TOP = 16
PANEL_HEIGHT = 520
HEADER = 60
LEGEND = 56
BOTTOM_TOP = PANEL_TOP + PANEL_HEIGHT + 16
BOTTOM_HEIGHT = 216
CONTROLS_TOP = BOTTOM_TOP + BOTTOM_HEIGHT + 16
CONTROLS_HEIGHT = 40
FOOTER_Y = CONTROLS_TOP + CONTROLS_HEIGHT + 14

SPEEDS = [1, 2, 5, 10, 20, 40]          # kroki na sekundę
DEFAULT_SPEED = 3
FAILURE_HOLD_S = 1.0                     # zatrzymanie na awarii przy odtwarzaniu
HOLD_DELAY_S = 0.35                      # po tym czasie przytrzymana strzałka zaczyna przewijać
HOLD_MAX_RATE = 60                       # maksymalna prędkość przewijania (kroki/s)

BG = (250, 250, 249)
BORDER = (228, 228, 231)
TEXT = (39, 39, 42)
MUTED = (113, 113, 122)
EDGE = (212, 212, 216)
NODE = (82, 82, 91)
UNVISITED = (161, 161, 170)
ROUTE = (37, 99, 235)
OLD_ROUTE = (191, 219, 254)
CHECK = (124, 58, 237)
TREE = (196, 181, 253)
FAIL = (220, 38, 38)
PHEROMONE_LOW = (20, 184, 166)          # turkus: mało feromonu
PHEROMONE_MID = (234, 179, 8)
PHEROMONE_HIGH = (234, 88, 12)           # pomarańczowy: dużo feromonu
ACO_LINE = PHEROMONE_HIGH
NODE_RADIUS = 4
PHEROMONE_WIDTH = 3
WHITE = (255, 255, 255)
BUTTON = (244, 244, 245)
BUTTON_HOVER = (228, 228, 231)

PHASE_NAMES = {"before": "przed awarią", "after": "po awarii"}
FAILURE_SOURCES = {"common": "na obu trasach", "aco": "na trasie ACO", "dijkstra": "na trasie Dijkstry"}


class Fonts:
    def __init__(self):
        family = "helveticaneue,helvetica,arial"
        self.title = pygame.font.SysFont(family, 17, bold=True)
        self.text = pygame.font.SysFont(family, 15)
        self.small = pygame.font.SysFont(family, 13)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def pheromone_color(t):
    """0 = mało (turkus), 1 = dużo (pomarańczowy), po drodze żółty."""
    if t < 0.5:
        return lerp(PHEROMONE_LOW, PHEROMONE_MID, t * 2)
    return lerp(PHEROMONE_MID, PHEROMONE_HIGH, (t - 0.5) * 2)


class PheromoneScale:
    """Jedna liniowa skala kolorów dla całej symulacji, liczona tylko ze śladów mrówek.

    Ślad to feromon na łączu minus to, co zostało po parowaniu z jego wartości startowej. Bez tego przy
    małym Q wartość startowa zasłania to, co zostawiły mrówki. 1 = najsilniejszy ślad w całym przebiegu.

    Ślad widać, gdy ma co najmniej MIN_TRAIL tego, co zostawia jedna mrówka na trasie optymalnej
    (Q / koszt). Próg rośnie razem z Q, więc słabe ślady widać tak samo dla każdego Q. Szare łącze to
    takie, po którym mrówki nie doszły do celu albo ich ślad prawie wyparował.
    """

    MIN_TRAIL = 0.01

    def __init__(self, sim):
        self.initial = sim.frames_before()[0].pheromones
        self.kept = 1 - sim.aco_params["rho"]         # część feromonu, która zostaje po jednej iteracji
        self.iterations_before = sim.num_iterations
        one_ant = sim.aco_params["q"] / max(sim.dijkstra_before.cost, 1e-9)
        self.threshold = self.MIN_TRAIL * one_ant
        self.high = max((tau for frame in sim.frames for tau in self.trails(frame).values()), default=1.0)

    def trails(self, frame):
        """Widoczne ślady mrówek w danej klatce: łącze -> ilość feromonu zostawionego przez mrówki."""
        iterations = frame.iteration + (self.iterations_before if frame.phase == "after" else 0)
        remaining = self.kept ** iterations
        trails = {}
        for edge, tau in frame.pheromones.items():
            trail = tau - self.initial[edge] * remaining
            # druga część warunku odrzuca błędy zaokrągleń, gdy Q jest bliskie zera
            if trail >= self.threshold and trail > 1e-9 * self.initial[edge]:
                trails[edge] = trail
        return trails

    def position(self, trail):
        return min(1.0, trail / self.high)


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


def cross(surface, center, size=5, color=FAIL):
    x, y = center
    pygame.draw.line(surface, color, (x - size, y - size), (x + size, y + size), 3)
    pygame.draw.line(surface, color, (x - size, y + size), (x + size, y - size), 3)


def project(graph, rect, padding=20):
    """lon/lat -> piksele w rect, z zachowaniem proporcji (rzut równoodległościowy)."""
    lats = [graph.nodes[n]["lat"] for n in graph]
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


def steps_word(n):
    if n == 1:
        return "krok"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "kroki"
    return "kroków"


def number(value):
    return f"{value:g}"


# --- odtwarzanie -----------------------------------------------------------------------------------

class Player:
    """Stan odtwarzania: bieżący tick, play/pauza, tempo, przewijanie przytrzymanym klawiszem."""

    def __init__(self, ticks):
        self.ticks = ticks
        self.last = len(ticks) - 1
        self.index = 0
        self.playing = True
        self.speed_index = DEFAULT_SPEED
        self.elapsed = 0.0
        self.hold_direction = 0
        self.hold_time = 0.0
        self.hold_progress = 0.0

    @property
    def speed(self):
        return SPEEDS[self.speed_index]

    def seek(self, index):
        self.index = max(0, min(self.last, index))
        self.elapsed = 0.0

    def toggle(self):
        if not self.playing and self.index == self.last:
            self.seek(0)
        self.playing = not self.playing

    def change_speed(self, delta):
        self.speed_index = max(0, min(len(SPEEDS) - 1, self.speed_index + delta))

    def press_step(self, direction):
        self.playing = False
        self.seek(self.index + direction)
        self.hold_direction, self.hold_time, self.hold_progress = direction, 0.0, 0.0

    def release_step(self):
        self.hold_direction = 0

    def update(self, dt):
        if self.hold_direction:
            self.hold_time += dt
            if self.hold_time > HOLD_DELAY_S:
                rate = min(HOLD_MAX_RATE, 8 + 40 * (self.hold_time - HOLD_DELAY_S))
                self.hold_progress += rate * dt
                while self.hold_progress >= 1:
                    self.hold_progress -= 1
                    self.seek(self.index + self.hold_direction)
            return
        if not self.playing:
            return
        if self.index >= self.last:
            self.playing = False
            return
        self.elapsed += dt
        duration = 1 / self.speed
        if self.ticks[self.index].phase != self.ticks[self.index + 1].phase:
            duration += FAILURE_HOLD_S
        if self.elapsed >= duration:
            self.index += 1
            self.elapsed = 0.0


class ControlBar:
    BUTTONS = ["start", "back", "play", "forward", "end", "slower", "faster"]

    def __init__(self, rect, fonts):
        self.rect = rect
        self.fonts = fonts
        y = rect.y + (rect.height - 30) // 2
        x = rect.x + 10
        self.buttons = {}
        for name in ["start", "back", "play", "forward", "end"]:
            self.buttons[name] = pygame.Rect(x, y, 34, 30)
            x += 38
        x += 18
        self.buttons["slower"] = pygame.Rect(x, y, 30, 30)
        self.speed_label = pygame.Rect(x + 34, y, 96, 30)
        self.buttons["faster"] = pygame.Rect(x + 134, y, 30, 30)
        slider_left = x + 134 + 30 + 24
        self.step_label_x = rect.right - 12
        self.slider = pygame.Rect(slider_left, rect.centery - 10, rect.right - 140 - slider_left, 20)

    def hit(self, pos):
        for name, rect in self.buttons.items():
            if rect.collidepoint(pos):
                return name
        if self.slider.inflate(0, 12).collidepoint(pos):
            return "slider"
        return None

    def slider_index(self, x, n_ticks):
        t = (x - self.slider.x) / max(self.slider.width, 1)
        return round(max(0.0, min(1.0, t)) * (n_ticks - 1))

    def slider_x(self, index, n_ticks):
        return self.slider.x + self.slider.width * index / max(n_ticks - 1, 1)

    def draw_icon(self, surface, name, rect, playing):
        cx, cy = rect.center
        if name == "play" and playing:
            pygame.draw.rect(surface, TEXT, (cx - 6, cy - 7, 4, 14))
            pygame.draw.rect(surface, TEXT, (cx + 2, cy - 7, 4, 14))
        elif name == "play":
            pygame.draw.polygon(surface, TEXT, [(cx - 5, cy - 7), (cx - 5, cy + 7), (cx + 7, cy)])
        elif name in ("back", "start"):
            pygame.draw.polygon(surface, TEXT, [(cx + 5, cy - 6), (cx + 5, cy + 6), (cx - 4, cy)])
            if name == "start":
                pygame.draw.rect(surface, TEXT, (cx - 7, cy - 6, 3, 12))
        elif name in ("forward", "end"):
            pygame.draw.polygon(surface, TEXT, [(cx - 5, cy - 6), (cx - 5, cy + 6), (cx + 4, cy)])
            if name == "end":
                pygame.draw.rect(surface, TEXT, (cx + 5, cy - 6, 3, 12))
        elif name in ("slower", "faster"):
            pygame.draw.line(surface, TEXT, (cx - 5, cy), (cx + 5, cy), 2)
            if name == "faster":
                pygame.draw.line(surface, TEXT, (cx, cy - 5), (cx, cy + 5), 2)

    def draw(self, surface, player, failure_tick, mouse):
        pygame.draw.rect(surface, BORDER, self.rect, 1, border_radius=6)
        for name, rect in self.buttons.items():
            color = BUTTON_HOVER if rect.collidepoint(mouse) else BUTTON
            pygame.draw.rect(surface, color, rect, border_radius=5)
            self.draw_icon(surface, name, rect, player.playing)
        text(surface, self.fonts.small, f"{player.speed} {steps_word(player.speed)}/s",
             self.speed_label.center, TEXT, anchor="center")

        n_ticks = len(player.ticks)
        track = pygame.Rect(self.slider.x, self.slider.centery - 2, self.slider.width, 4)
        pygame.draw.rect(surface, BORDER, track, border_radius=2)
        done = track.copy()
        done.width = self.slider_x(player.index, n_ticks) - track.x
        pygame.draw.rect(surface, MUTED, done, border_radius=2)
        if failure_tick is not None:
            x = self.slider_x(failure_tick, n_ticks)
            pygame.draw.line(surface, FAIL, (x, self.slider.y), (x, self.slider.bottom), 2)
        knob = (self.slider_x(player.index, n_ticks), self.slider.centery)
        pygame.draw.aacircle(surface, WHITE, knob, 8)
        pygame.draw.aacircle(surface, TEXT, knob, 8, 2)
        text(surface, self.fonts.small, f"krok {player.index + 1} / {n_ticks}",
             (self.step_label_x, self.rect.centery), MUTED, anchor="midright")


# --- rysowanie -------------------------------------------------------------------------------------

class Renderer:
    def __init__(self, sim, topology):
        self.sim = sim
        self.topology = topology
        self.fonts = Fonts()
        panel_width = (WIDTH - 3 * MARGIN) // 2
        self.left = pygame.Rect(MARGIN, PANEL_TOP, panel_width, PANEL_HEIGHT)
        self.right = pygame.Rect(2 * MARGIN + panel_width, PANEL_TOP, panel_width, PANEL_HEIGHT)
        self.chart = pygame.Rect(MARGIN, BOTTOM_TOP, panel_width, BOTTOM_HEIGHT)
        self.table = pygame.Rect(2 * MARGIN + panel_width, BOTTOM_TOP, panel_width, BOTTOM_HEIGHT)
        self.controls = ControlBar(pygame.Rect(MARGIN, CONTROLS_TOP, WIDTH - 2 * MARGIN, CONTROLS_HEIGHT),
                                   self.fonts)
        self.scale = PheromoneScale(sim)
        local = project(sim.graph, pygame.Rect(0, 0, panel_width, PANEL_HEIGHT - HEADER - LEGEND))
        self.pos_left = {n: (x + self.left.x, y + self.left.y + HEADER) for n, (x, y) in local.items()}
        self.pos_right = {n: (x + self.right.x, y + self.right.y + HEADER) for n, (x, y) in local.items()}

    def label(self, node):
        return self.sim.graph.nodes[node].get("label") or node

    # --- elementy wspólne -----------------------------------------------------------------------

    def draw_base(self, surface, pos):
        for u, v in self.sim.graph.edges():
            pygame.draw.aaline(surface, EDGE, pos[u], pos[v])

    def draw_edges(self, surface, pos, edges, color, width):
        for u, v in edges:
            pygame.draw.line(surface, color, pos[u], pos[v], width)

    def draw_failure(self, surface, pos):
        sim = self.sim
        if sim.failure_kind == "edge":
            u, v = sim.failed_element
            pygame.draw.line(surface, FAIL, pos[u], pos[v], 3)
            center = ((pos[u][0] + pos[v][0]) / 2, (pos[u][1] + pos[v][1]) / 2)
        else:
            center = pos[sim.failed_element]
            pygame.draw.aacircle(surface, FAIL, center, 9, 2)
        cross(surface, center)

    def draw_endpoints(self, surface, pos):
        for n in (self.sim.source, self.sim.target):
            x, y = pos[n]
            pygame.draw.aacircle(surface, TEXT, (x, y), 6)
            text(surface, self.fonts.small, self.label(n), (x + 9, y - 8), TEXT)

    def draw_header(self, surface, rect, title, subtitle, detail):
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        title_rect = text(surface, self.fonts.title, title, (rect.x + 14, rect.y + 12))
        text(surface, self.fonts.text, subtitle, (title_rect.right + 12, rect.y + 13), MUTED)
        text(surface, self.fonts.small, detail, (rect.x + 14, rect.y + 37), MUTED)

    def draw_glyph(self, surface, glyph, center):
        kind, *args = glyph
        cx, cy = center
        if kind == "dot":
            pygame.draw.aacircle(surface, args[0], center, args[1])
        elif kind == "ring":
            pygame.draw.aacircle(surface, WHITE, center, NODE_RADIUS)
            pygame.draw.aacircle(surface, CHECK, center, NODE_RADIUS, 2)
        elif kind == "line":
            pygame.draw.line(surface, args[0], (cx - 9, cy), (cx + 9, cy), args[1])
        elif kind == "cross":
            cross(surface, center, size=4)

    def draw_gradient_legend(self, surface, x, y):
        label = text(surface, self.fonts.small, "feromon: mało", (x, y), MUTED)
        bar = pygame.Rect(label.right + 6, y + 5, 48, 6)
        for i in range(bar.width):
            color = pheromone_color(i / (bar.width - 1))
            pygame.draw.line(surface, color, (bar.x + i, bar.y), (bar.x + i, bar.bottom - 1))
        return text(surface, self.fonts.small, "dużo", (bar.right + 6, y), MUTED).right + 16

    def draw_legend(self, surface, rect, rows):
        top = rect.bottom - LEGEND
        pygame.draw.line(surface, BORDER, (rect.x + 14, top), (rect.right - 14, top))
        y = top + 10
        for row in rows:
            x = rect.x + 14
            for glyph, label in row:
                if glyph[0] == "gradient":
                    x = self.draw_gradient_legend(surface, x, y)
                    continue
                self.draw_glyph(surface, glyph, (x + 9, y + 8))
                x = text(surface, self.fonts.small, label, (x + 24, y), MUTED).right + 16
            y += 21

    # --- Dijkstra -------------------------------------------------------------------------------

    def draw_dijkstra(self, surface, tick):
        sim, pos = self.sim, self.pos_left
        trace = sim.trace(tick.phase)
        step = trace.steps[tick.dijkstra_step]
        done = tick.dijkstra_step == len(trace.steps) - 1

        self.draw_base(surface, pos)
        if tick.phase == "after":
            self.draw_edges(surface, pos, path_edges(sim.dijkstra_before.path), OLD_ROUTE, 6)
        self.draw_edges(surface, pos, step.tree, TREE, 3)
        if done:
            self.draw_edges(surface, pos, path_edges(trace.path), ROUTE, 3)
        else:
            self.draw_edges(surface, pos, step.checked, CHECK, 2)
        if tick.phase == "after":
            self.draw_failure(surface, pos)

        for n in sim.graph:
            if n in (sim.source, sim.target):
                continue
            if n == step.current and not done:
                pygame.draw.aacircle(surface, CHECK, pos[n], NODE_RADIUS)
            elif n in step.visited:
                pygame.draw.aacircle(surface, NODE, pos[n], NODE_RADIUS)
            elif n in step.frontier:
                self.draw_glyph(surface, ("ring",), pos[n])
            else:
                pygame.draw.aacircle(surface, UNVISITED, pos[n], NODE_RADIUS)
        self.draw_endpoints(surface, pos)

        n_steps = len(trace.steps) - 1
        subtitle = f"{PHASE_NAMES[tick.phase]}, krok {tick.dijkstra_step}/{n_steps}"
        if step.current is None:
            detail = f"start: w kolejce tylko źródło {self.label(sim.source)} (odległość 0)"
        elif done and trace.path is not None:
            detail = f"cel osiągnięty po {n_steps} {'kroku' if n_steps == 1 else 'krokach'}, koszt {trace.cost:.2f} ms"
        elif done:
            detail = f"cel nieosiągalny, sprawdzono {n_steps} węzłów"
        else:
            detail = (f"z kolejki zdjęty {self.label(step.current)} "
                      f"(odległość {step.distance:.2f} ms), sprawdzone łącza: {len(step.checked)}")
        self.draw_header(surface, self.left, "Dijkstra", subtitle, detail)
        self.draw_legend(surface, self.left, [
            [(("dot", TEXT, 6), "źródło / cel"), (("dot", NODE, NODE_RADIUS), "odwiedzony"),
             (("ring",), "w kolejce"), (("dot", CHECK, NODE_RADIUS), "bieżący"),
             (("dot", UNVISITED, NODE_RADIUS), "nieodwiedzony")],
            [(("line", CHECK, 2), "sprawdzane łącza"), (("line", TREE, 3), "drzewo ścieżek"),
             (("line", ROUTE, 3), "trasa"), (("line", OLD_ROUTE, 6), "trasa sprzed awarii"),
             (("cross",), "awaria")],
        ])

    # --- ACO ------------------------------------------------------------------------------------

    def draw_aco(self, surface, tick):
        sim, pos = self.sim, self.pos_right
        frame = sim.frames[tick.aco_frame]
        self.draw_base(surface, pos)
        if tick.phase == "after":
            self.draw_edges(surface, pos, path_edges(sim.frames_before()[-1].best_path), OLD_ROUTE, 6)
        for edge, trail in sorted(self.scale.trails(frame).items(), key=lambda item: item[1]):
            u, v = tuple(edge)
            pygame.draw.line(surface, pheromone_color(self.scale.position(trail)), pos[u], pos[v], PHEROMONE_WIDTH)
        self.draw_edges(surface, pos, path_edges(frame.best_path), ROUTE, 3)
        if tick.phase == "after":
            self.draw_failure(surface, pos)
        for n in sim.graph:
            if n not in (sim.source, sim.target):
                pygame.draw.aacircle(surface, NODE, pos[n], NODE_RADIUS)
        self.draw_endpoints(surface, pos)

        total = sim.num_iterations if frame.phase == "before" else sim.reroute_iterations
        subtitle = f"{PHASE_NAMES[tick.phase]}, iteracja {frame.iteration}/{total}"
        p = sim.aco_params
        detail = (f"α = {number(p['alpha'])}   β = {number(p['beta'])}   ρ = {number(p['rho'])}   "
                  f"Q = {number(p['q'])}   mrówki × iteracje: {sim.num_ants} × {sim.num_iterations}, "
                  f"po awarii {sim.reroute_ants} × {sim.reroute_iterations} (z feromonami)")
        self.draw_header(surface, self.right, "ACO", subtitle, detail)
        self.draw_legend(surface, self.right, [
            [(("dot", TEXT, 6), "źródło / cel"), (("dot", NODE, NODE_RADIUS), "węzeł"),
             (("gradient",), ""), (("line", EDGE, 2), "brak feromonu")],
            [(("line", ROUTE, 3), "najlepsza dotąd trasa"), (("line", OLD_ROUTE, 6), "trasa sprzed awarii"),
             (("cross",), "awaria")],
        ])

    # --- wykres zbieżności ----------------------------------------------------------------------

    def dijkstra_done(self, tick, phase):
        if phase == "before" and tick.phase == "after":
            return True
        return tick.phase == phase and tick.dijkstra_step == len(self.sim.trace(phase).steps) - 1

    def draw_chart(self, surface, tick):
        sim, rect = self.sim, self.chart
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        text(surface, self.fonts.title, "ACO: najlepszy koszt trasy [ms]", (rect.x + 14, rect.y + 12))

        plot = pygame.Rect(rect.x + 60, rect.y + 46, rect.width - 80, rect.height - 78)
        n_total = sim.num_iterations + (sim.reroute_iterations if sim.dijkstra_after is not None else 0)
        costs = [f.best_cost for f in sim.frames if f.best_cost is not None]
        for trace in (sim.dijkstra_before, sim.dijkstra_after):
            if trace is not None and trace.path is not None:
                costs.append(trace.cost)
        low, high = min(costs) * 0.95, max(costs) * 1.05

        def to_xy(iteration, cost):
            return (plot.x + (iteration / n_total) * plot.width,
                    plot.bottom - (cost - low) / (high - low) * plot.height)

        for k in range(4):
            cost = low + (high - low) * k / 3
            _, y = to_xy(0, cost)
            pygame.draw.line(surface, BORDER, (plot.x, y), (plot.right, y))
            text(surface, self.fonts.small, f"{cost:.1f}", (plot.x - 8, y), MUTED, anchor="midright")
        pygame.draw.line(surface, MUTED, plot.bottomleft, plot.bottomright)
        for iteration in sorted({0, sim.num_iterations, n_total}):
            x, _ = to_xy(iteration, low)
            text(surface, self.fonts.small, str(iteration), (x, plot.bottom + 4), MUTED, anchor="midtop")
        # podpis na środku dłuższej fazy, żeby nie nachodził na liczbę iteracji przed awarią
        longer = (0, sim.num_iterations) if 2 * sim.num_iterations >= n_total else (sim.num_iterations, n_total)
        text(surface, self.fonts.small, "iteracja", (to_xy(sum(longer) / 2, low)[0], plot.bottom + 4), MUTED, anchor="midtop")

        if self.dijkstra_done(tick, "before"):
            dashed_line(surface, CHECK, to_xy(0, sim.dijkstra_before.cost),
                        to_xy(sim.num_iterations, sim.dijkstra_before.cost))
        if tick.phase == "after":
            x, _ = to_xy(sim.num_iterations, low)
            pygame.draw.line(surface, FAIL, (x, plot.y), (x, plot.bottom), 2)
            if self.dijkstra_done(tick, "after") and sim.dijkstra_after.path is not None:
                dashed_line(surface, CHECK, to_xy(sim.num_iterations, sim.dijkstra_after.cost),
                            to_xy(n_total, sim.dijkstra_after.cost))

        for phase in ("before", "after"):
            offset = 0 if phase == "before" else sim.num_iterations
            points = [to_xy(offset + f.iteration, f.best_cost) for f in sim.frames[:tick.aco_frame + 1]
                      if f.phase == phase and f.best_cost is not None]
            if len(points) > 1:
                pygame.draw.lines(surface, ACO_LINE, False, points, 2)
            if points and phase == tick.phase:
                pygame.draw.aacircle(surface, ACO_LINE, points[-1], 4)

        x = rect.right - 14
        legend = text(surface, self.fonts.small, "awaria", (x, rect.y + 15), MUTED, anchor="topright")
        pygame.draw.line(surface, FAIL, (legend.x - 12, legend.y + 1), (legend.x - 12, legend.bottom - 1), 2)
        legend = text(surface, self.fonts.small, "Dijkstra (optimum)", (legend.x - 26, rect.y + 15), MUTED,
                      anchor="topright")
        dashed_line(surface, CHECK, (legend.x - 26, legend.centery), (legend.x - 6, legend.centery))
        legend = text(surface, self.fonts.small, "ACO", (legend.x - 40, rect.y + 15), MUTED, anchor="topright")
        pygame.draw.line(surface, ACO_LINE, (legend.x - 26, legend.centery), (legend.x - 6, legend.centery), 2)

    # --- tabela ---------------------------------------------------------------------------------

    def table_rows(self, tick):
        """(nazwa, wartości) dla Dijkstry i ACO w obu fazach, tak jak widać je w bieżącym ticku."""
        sim = self.sim
        rows = []
        for phase in ("before", "after"):
            name = PHASE_NAMES[phase]
            trace = sim.trace(phase)
            if trace is None or (phase == "after" and tick.phase == "before"):
                rows += [(f"Dijkstra, {name}", None), (f"ACO, {name}", None)]
                continue
            current = phase == tick.phase
            step = tick.dijkstra_step if current else len(trace.steps) - 1
            frame = sim.frames[tick.aco_frame] if current else sim.frames_before()[-1]
            optimal = trace.cost if trace.path is not None else None

            # Dijkstra nie ma wyniku częściowego: koszt, skoki i czas dopiero po dojściu do celu.
            # ACO pokazuje najlepszą dotąd znalezioną trasę i iterację, w której ją znalazło.
            if self.dijkstra_done(tick, phase):
                rows.append((f"Dijkstra, {name}", self.values(trace.path, optimal, None, step,
                                                              None, f"{trace.time:.3f}")))
            else:
                rows.append((f"Dijkstra, {name}", self.values(None, None, None, step, None, None)))
            limit = sim.num_iterations if phase == "before" else sim.reroute_iterations
            rows.append((f"ACO, {name}", self.values(frame.best_path, frame.best_cost, optimal,
                                                     frame.stable_iteration, limit, f"{frame.time_ms:.1f}" if frame.best_path is not None else None)))
        return rows

    @staticmethod
    def values(path, cost, optimal, steps, limit, time_text):
        """Wartości kolumn; brak wyniku = kreska. optimal=None: bez porównania z optimum (Dijkstra)."""
        found = path is not None and cost is not None
        gap = relative_cost_gap(cost, optimal) if found else None
        return [f"{cost:.2f}" if found else "–",
                "–" if gap is None else f"{gap:+.1f}%",
                str(route_hops(path)) if found else "–",
                "–" if steps is None else str(steps),
                "–" if limit is None else str(limit),
                time_text or "–"]

    def draw_table(self, surface, tick):
        rect = self.table
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        text(surface, self.fonts.title, "Statystyki", (rect.x + 14, rect.y + 12))

        columns = [("", 14, "topleft"), ("koszt [ms]", 236, "topright"), ("vs optimum", 322, "topright"),
                   ("skoki", 370, "topright"), ("kroki / it.", 442, "topright"), ("maks. it.", 510, "topright"),
                   ("czas [ms]", rect.width - 14, "topright")]
        y = rect.y + 44
        for name, x, anchor in columns:
            text(surface, self.fonts.small, name, (rect.x + x, y), MUTED, anchor=anchor)
        y += 22
        pygame.draw.line(surface, BORDER, (rect.x + 14, y - 4), (rect.right - 14, y - 4))

        for name, values in self.table_rows(tick):
            text(surface, self.fonts.text, name, (rect.x + 14, y))
            for value, (_, x, anchor) in zip(values or ["–"] * 6, columns[1:]):
                text(surface, self.fonts.text, value, (rect.x + x, y), anchor=anchor)
            y += 24

        # Zdanie pod tabelą (komentarz do bieżącego stanu), na razie wyłączone:
        # note = self.note(tick)
        # if note:
        #     text(surface, self.fonts.small, note, (rect.x + 14, rect.bottom - 26), MUTED)

    def note(self, tick):
        sim = self.sim
        if sim.failed_element is None:
            return "Na trasach nie ma elementu do uszkodzenia, scenariusz bez awarii."
        if tick.phase != "after":
            return "Kroki: Dijkstra = węzły zdjęte z kolejki, ACO = iteracja, w której znaleziono trasę."
        if sim.dijkstra_after.path is None:
            return "Awaria odcięła cel od źródła, żaden algorytm nie ma trasy."
        frame = sim.frames[tick.aco_frame]
        if frame.route_survived:
            return "Trasa ACO sprzed awarii przetrwała i jest tańsza od wyniku po awarii."
        iteration = sim.adaptation_iteration()
        if iteration is not None and frame.iteration >= iteration:
            return f"ACO w granicach 5% od optimum po {iteration}. iteracji po awarii."
        return ""

    # --- całość ---------------------------------------------------------------------------------

    def draw(self, surface, player, mouse=(-1, -1)):
        sim = self.sim
        tick = sim.ticks[player.index]
        surface.fill(BG)
        self.draw_dijkstra(surface, tick)
        self.draw_aco(surface, tick)
        self.draw_chart(surface, tick)
        self.draw_table(surface, tick)
        self.controls.draw(surface, player, sim.failure_tick(), mouse)

        if sim.failed_element is None:
            failure = "brak"
        elif sim.failure_kind == "edge":
            failure = "łącze {}–{}".format(*sim.failed_element)
        else:
            failure = f"węzeł {sim.failed_element}"
        if sim.failed_element is not None:
            failure += f" ({FAILURE_SOURCES[sim.failure_source]})"
        info = (f"{self.topology}   z {self.label(sim.source)} ({sim.source}) do {self.label(sim.target)} "
                f"({sim.target})   awaria: {failure}")
        text(surface, self.fonts.small, info, (MARGIN, FOOTER_Y), MUTED)
        hints = ("spacja: start/pauza   strzałki: krok (przytrzymaj = przewijanie, Shift = 10)   "
                 "+/-: tempo   F: awaria   Home/End   Esc")
        text(surface, self.fonts.small, hints, (WIDTH - MARGIN, FOOTER_Y), MUTED, anchor="topright")


# --- pętla -----------------------------------------------------------------------------------------

def handle_key(player, sim, key, mods):
    if key == pygame.K_SPACE:
        player.toggle()
    elif key in (pygame.K_LEFT, pygame.K_RIGHT):
        direction = -1 if key == pygame.K_LEFT else 1
        if mods & pygame.KMOD_SHIFT:
            player.playing = False
            player.seek(player.index + 10 * direction)
        else:
            player.press_step(direction)
    elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS, pygame.K_UP):
        player.change_speed(1)
    elif key in (pygame.K_MINUS, pygame.K_KP_MINUS, pygame.K_DOWN):
        player.change_speed(-1)
    elif key == pygame.K_HOME:
        player.seek(0)
    elif key == pygame.K_END:
        player.seek(player.last)
    elif key == pygame.K_f and sim.failure_tick() is not None:
        player.playing = False
        player.seek(sim.failure_tick())
    elif key == pygame.K_r:
        player.seek(0)
        player.playing = True


def handle_button(player, name):
    if name == "start":
        player.seek(0)
    elif name == "back":
        player.press_step(-1)
    elif name == "play":
        player.toggle()
    elif name == "forward":
        player.press_step(1)
    elif name == "end":
        player.seek(player.last)
    elif name == "slower":
        player.change_speed(-1)
    elif name == "faster":
        player.change_speed(1)


def run(sim, topology, speed=None):
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(f"Dijkstra vs ACO: {topology}")
    renderer = Renderer(sim, topology)
    controls = renderer.controls
    player = Player(sim.ticks)
    if speed is not None:
        player.speed_index = min(range(len(SPEEDS)), key=lambda i: abs(SPEEDS[i] - speed))
    clock = pygame.time.Clock()
    dragging = False

    running = True
    while running:
        dt = clock.tick(60) / 1000
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
            elif event.type == pygame.KEYDOWN:
                handle_key(player, sim, event.key, event.mod)
            elif event.type == pygame.KEYUP and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                player.release_step()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                target = controls.hit(event.pos)
                if target == "slider":
                    dragging = True
                    player.playing = False
                    player.seek(controls.slider_index(event.pos[0], len(sim.ticks)))
                elif target:
                    handle_button(player, target)
            elif event.type == pygame.MOUSEMOTION and dragging:
                player.seek(controls.slider_index(event.pos[0], len(sim.ticks)))
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging = False
                player.release_step()

        player.update(dt)
        renderer.draw(screen, player, pygame.mouse.get_pos())
        pygame.display.flip()

    pygame.quit()
