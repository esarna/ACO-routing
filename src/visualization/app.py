"""Okno pygame z demonstracją ACO: graf sieci, panel z wynikami i oś czasu faz.

Klawisz D dodaje panel z przebiegiem Dijkstry, P przełącza na widok porównania (comparison.py).
Ścieżki mrówek i feromon pochodzą z frames.Simulation, ruch mrówek między węzłami to tylko interpolacja.
"""
import math

import pygame

from src.visualization.frames import trails
from src.visualization.official import describe
from src.visualization.story import gap, name
from src.visualization.timing import describe_with_times

DEFAULT_SIZE = (1280, 800)
SPEEDS = [1, 2, 4, 8, 15, 30]            # iteracje na sekundę
DEFAULT_SPEED = 2
FAILURE_HOLD_S = 2.5                     # zatrzymanie na momencie awarii
PHASE_END_HOLD_S = 1.0                   # zatrzymanie na końcu fazy
HOLD_DELAY_S = 0.35                      # po tym czasie przytrzymana strzałka zaczyna przewijać
HOLD_MAX_RATE = 60

# kolory (jasny motyw)
PAGE = (238, 238, 235)
SURFACE = (252, 252, 250)
RAISED = (232, 232, 228)
BORDER = (214, 214, 208)
INK = (28, 28, 30)
INK2 = (88, 88, 94)
INK3 = (140, 140, 146)
EDGE = (196, 196, 192)
NODE = (128, 128, 134)
DIJKSTRA = (24, 106, 214)
DIJKSTRA_SOFT = (168, 200, 240)
ACO = (204, 120, 0)
FAIL = (212, 40, 44)
DEMO = (120, 100, 220)
ROUTE = (30, 30, 34)
ANT = (112, 48, 160)
PHEROMONE_LOW = (246, 222, 170)
PHEROMONE_HIGH = (196, 110, 0)
MIN_TRAIL = 0.03                         # ślad słabszy niż 3% maksimum w fazie nie jest rysowany
ZOOM_CONTEXT, ZOOM_MAX = 0.45, 3.0         # przybliżenie: co najmniej 45% sieci w każdym wymiarze, najwyżej 3x
ZOOM_BELOW = 0.2                         # przybliżenie na starcie, gdy obszar tras < 20% obszaru sieci (klawisz Z)

# wymiary w pikselach przy oknie 1280x800, wspólne dla widoku głównego i porównania
NODE_R, NODE_R_LARGE = 4, 3              # promień węzła; mniejszy w sieciach powyżej LARGE_NETWORK węzłów
LARGE_NETWORK = 60
ROUTE_W = 5                              # trasa ACO i Dijkstry
TREE_W = 3                               # drzewo ścieżek Dijkstry
CHECK_W = 2                              # łącza sprawdzane w bieżącym kroku
TRAIL_W_MIN, TRAIL_W_MAX = 2, 14         # ślad feromonu; najsilniejszy wystaje spod trasy ACO po obu stronach
OPTIMUM_OFFSET = 10                      # odsunięcie optimum Dijkstry od łącza, poza najgrubszy ślad


class Fonts:
    def __init__(self, scale):
        family = "segoeui,helveticaneue,helvetica,arial"
        size = lambda px: max(12, round(px * scale))  # noqa: E731
        self.title = pygame.font.SysFont(family, size(23), bold=True)
        self.h2 = pygame.font.SysFont(family, size(19), bold=True)
        self.text = pygame.font.SysFont(family, size(17))
        self.small = pygame.font.SysFont(family, size(16))
        self.big = pygame.font.SysFont(family, size(28), bold=True)
        self.badge = pygame.font.SysFont(family, size(15), bold=True)


def lerp(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def text(surface, font, value, pos, color=INK, anchor="topleft"):
    image = font.render(value, True, color)
    rect = image.get_rect(**{anchor: (round(pos[0]), round(pos[1]))})
    surface.blit(image, rect)
    return rect


def wrap(font, value, width):
    lines, line = [], ""
    for word in value.split():
        candidate = f"{line} {word}".strip()
        if font.size(candidate)[0] <= width or not line:
            line = candidate
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


def dashed(surface, color, start, end, width=2, dash=9, gap_=6):
    (x1, y1), (x2, y2) = start, end
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0:
        return
    dx, dy = (x2 - x1) / length, (y2 - y1) / length
    pos = 0.0
    while pos < length:
        stop = min(pos + dash, length)
        pygame.draw.line(surface, color, (x1 + dx * pos, y1 + dy * pos), (x1 + dx * stop, y1 + dy * stop), width)
        pos = stop + gap_


def offset(a, b, distance):
    (x1, y1), (x2, y2) = a, b
    length = math.hypot(x2 - x1, y2 - y1) or 1
    nx_, ny_ = -(y2 - y1) / length * distance, (x2 - x1) / length * distance
    return (x1 + nx_, y1 + ny_), (x2 + nx_, y2 + ny_)


def thick(surface, color, a, b, width):
    pygame.draw.line(surface, color, a, b, width)
    for p in (a, b):
        pygame.draw.aacircle(surface, color, p, width / 2)


def trail_style(t):
    """Kolor i grubość śladu feromonu dla t = 0..1 (1: najsilniejszy ślad w fazie), na grafie i w legendzie."""
    level = t ** 0.6
    return lerp(PHEROMONE_LOW, PHEROMONE_HIGH, level), TRAIL_W_MIN + (TRAIL_W_MAX - TRAIL_W_MIN) * level


def cross(surface, center, size=8, color=FAIL, width=4):
    x, y = center
    pygame.draw.aacircle(surface, PAGE, center, size + 5)
    pygame.draw.line(surface, color, (x - size, y - size), (x + size, y + size), width)
    pygame.draw.line(surface, color, (x - size, y + size), (x + size, y - size), width)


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


def focus_nodes(sim):
    """Węzły, które mają być widoczne w przybliżeniu: S, T, trasy i awarie z całego przebiegu."""
    nodes = {sim.source, sim.target}
    for phase in sim.phases:
        for frame in (phase.final,):
            nodes.update(frame.best_path or ())
        nodes.update(phase.optimum.path or ())
        nodes.update(n for e in phase.failed_edges for n in e)
        nodes.update(phase.failed_nodes)
    return nodes


def zoom_to(pos, nodes, rect, padding):
    """Ta sama projekcja, powiększona tak, żeby węzły `nodes` wypełniły rect (proporcje zachowane)."""
    xs = [pos[n][0] for n in nodes]
    ys = [pos[n][1] for n in nodes]
    all_x = [x for x, _ in pos.values()]
    all_y = [y for _, y in pos.values()]
    # wycinek co najmniej ZOOM_CONTEXT całej sieci w każdym wymiarze, żeby został kontekst
    span_x = max(max(xs) - min(xs), ZOOM_CONTEXT * (max(all_x) - min(all_x)), 1.0)
    span_y = max(max(ys) - min(ys), ZOOM_CONTEXT * (max(all_y) - min(all_y)), 1.0)
    inner = rect.inflate(-2 * padding, -2 * padding)
    scale = min(inner.width / span_x, inner.height / span_y, ZOOM_MAX)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    return {n: (inner.centerx + (x - cx) * scale, inner.centery + (y - cy) * scale) for n, (x, y) in pos.items()}


def nice_top(value):
    """Górna granica osi: najmniejsza "okrągła" liczba nie mniejsza niż wartość (co najmniej 10%)."""
    value = max(value, 10.0)
    step = 10 ** math.floor(math.log10(value))
    for k in (1, 2, 2.5, 5, 10):
        if k * step >= value - 1e-9:
            return k * step
    return 10 * step


def axis_ticks(top):
    return [top / 2, top]


def path_edges(path):
    return [] if path is None else list(zip(path, path[1:]))


# odtwarzanie
class Player:
    """Bieżąca klatka, play/pauza, tempo, postęp animacji mrówek do następnej klatki."""

    def __init__(self, sim):
        self.sim = sim
        self.last = len(sim.ticks) - 1
        self.index = 0
        self.playing = False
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

    def phase(self):
        return self.sim.ticks[self.index][0]

    def seek_phase(self, phase):
        phase = max(0, min(len(self.sim.phases) - 1, phase))
        self.seek(self.sim.phase_start(phase))

    def next_failure(self):
        """Początek następnej awarii po bieżącej klatce (po ostatniej: pierwsza)."""
        starts = [self.sim.phase_start(k) for k in range(1, len(self.sim.phases))]
        if not starts:
            return
        self.playing = False
        self.seek(next((s for s in starts if s > self.index), starts[0]))

    def hold(self):
        """Ile trwa przejście z bieżącej klatki do następnej i ile z tego to postój."""
        phase, iteration = self.sim.ticks[self.index]
        nxt = self.sim.ticks[min(self.index + 1, self.last)]
        if nxt[0] != phase:
            return PHASE_END_HOLD_S
        if iteration == 0 and phase > 0:
            return FAILURE_HOLD_S
        return 0.0

    def duration(self):
        return 1 / self.speed + self.hold()

    def progress(self):
        """Postęp ruchu mrówek następnej klatki (0..1), None gdy nic się nie rusza."""
        if not self.playing or self.index >= self.last:
            return None
        if self.sim.ticks[self.index + 1][0] != self.sim.ticks[self.index][0]:
            return None
        moving = self.elapsed - self.hold()
        return None if moving < 0 else min(1.0, moving * self.speed)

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
        if self.elapsed >= self.duration():
            self.index += 1
            self.elapsed = 0.0


# układ
class Layout:
    def __init__(self, size):
        w, h = size
        self.size = size
        self.scale = min(w / 1280, h / 800)
        s = self.scale
        m = round(16 * s)
        self.margin = m
        self.header = pygame.Rect(m, m, w - 2 * m, round(40 * s))
        self.controls = pygame.Rect(m, h - m - round(64 * s), w - 2 * m, round(64 * s))
        top = self.header.bottom + round(8 * s)
        rail_w = round(300 * s)
        body_h = self.controls.top - round(10 * s) - top
        self.graph = pygame.Rect(m, top, w - 3 * m - rail_w, body_h)
        self.rail = pygame.Rect(self.graph.right + m, top, rail_w, body_h)


class ControlBar:
    def __init__(self, rect, fonts, scale):
        self.rect, self.fonts = rect, fonts
        b = round(40 * scale)
        y = rect.centery - b // 2
        x = rect.x + round(12 * scale)
        self.buttons = {}
        for name_ in ("start", "back", "play", "forward", "end"):
            self.buttons[name_] = pygame.Rect(x, y, b, b)
            x += b + round(6 * scale)
        x += round(14 * scale)
        self.buttons["slower"] = pygame.Rect(x, y, b, b)
        self.speed_label = pygame.Rect(x + b, y, round(86 * scale), b)
        self.buttons["faster"] = pygame.Rect(self.speed_label.right, y, b, b)
        left = self.buttons["faster"].right + round(28 * scale)
        self.status_w = round(330 * scale)
        self.track = pygame.Rect(left, rect.centery + round(8 * scale), rect.right - left - self.status_w - round(20 * scale),
                                 round(8 * scale))

    def hit(self, pos):
        for name_, rect in self.buttons.items():
            if rect.collidepoint(pos):
                return name_
        if self.track.inflate(0, 36).collidepoint(pos):
            return "slider"
        return None

    def slider_index(self, x, n_ticks):
        t = (x - self.track.x) / max(self.track.width, 1)
        return round(max(0.0, min(1.0, t)) * (n_ticks - 1))

    def slider_x(self, index, n_ticks):
        return self.track.x + self.track.width * index / max(n_ticks - 1, 1)

    def draw_icon(self, surface, name_, rect, playing):
        cx, cy = rect.center
        k = rect.width / 40
        if name_ == "play" and playing:
            pygame.draw.rect(surface, INK, (cx - 7 * k, cy - 8 * k, 5 * k, 16 * k))
            pygame.draw.rect(surface, INK, (cx + 2 * k, cy - 8 * k, 5 * k, 16 * k))
        elif name_ == "play":
            pygame.draw.polygon(surface, INK, [(cx - 6 * k, cy - 9 * k), (cx - 6 * k, cy + 9 * k), (cx + 9 * k, cy)])
        elif name_ in ("back", "start"):
            pygame.draw.polygon(surface, INK, [(cx + 6 * k, cy - 7 * k), (cx + 6 * k, cy + 7 * k), (cx - 5 * k, cy)])
            if name_ == "start":
                pygame.draw.rect(surface, INK, (cx - 9 * k, cy - 7 * k, 3 * k, 14 * k))
        elif name_ in ("forward", "end"):
            pygame.draw.polygon(surface, INK, [(cx - 6 * k, cy - 7 * k), (cx - 6 * k, cy + 7 * k), (cx + 5 * k, cy)])
            if name_ == "end":
                pygame.draw.rect(surface, INK, (cx + 6 * k, cy - 7 * k, 3 * k, 14 * k))
        else:
            pygame.draw.line(surface, INK, (cx - 6 * k, cy), (cx + 6 * k, cy), max(2, round(2 * k)))
            if name_ == "faster":
                pygame.draw.line(surface, INK, (cx, cy - 6 * k), (cx, cy + 6 * k), max(2, round(2 * k)))

    def draw(self, surface, player, mouse):
        sim = player.sim
        pygame.draw.rect(surface, SURFACE, self.rect, border_radius=10)
        for name_, rect in self.buttons.items():
            color = BORDER if rect.collidepoint(mouse) else RAISED
            pygame.draw.rect(surface, color, rect, border_radius=8)
            self.draw_icon(surface, name_, rect, player.playing)
        text(surface, self.fonts.small, f"{player.speed} it./s", self.speed_label.center, INK2, "center")

        n = len(sim.ticks)
        phases = sim.phases
        current = player.phase()
        for phase in phases:
            start = self.slider_x(sim.phase_start(phase.index), n)
            end = self.slider_x(sim.phase_start(phase.index) + len(phase.frames) - 1, n)
            segment = pygame.Rect(start + 2, self.track.y, max(end - start - 4, 2), self.track.height)
            pygame.draw.rect(surface, RAISED if phase.index != current else BORDER, segment, border_radius=4)
            label = "przed awarią" if phase.index == 0 else (
                f"awaria {phase.index}" if sim.n_failures > 1 else "po awarii")
            text(surface, self.fonts.small, label, ((start + end) / 2, self.track.y - 6),
                 INK if phase.index == current else INK3, "midbottom")
            if phase.index > 0:
                pygame.draw.line(surface, FAIL, (start, self.track.y - 4), (start, self.track.bottom + 4), 3)
        x = self.slider_x(player.index, n)
        done = pygame.Rect(self.track.x, self.track.y, max(x - self.track.x, 0), self.track.height)
        pygame.draw.rect(surface, ACO, done, border_radius=4)
        pygame.draw.circle(surface, INK, (x, self.track.centery), self.track.height + 3)
        x, y = self.rect.right - 14, self.rect.centery
        text(surface, self.fonts.small, "Spacja start/pauza · ←/→ krok · ↑/↓ tempo", (x, y - 1), INK3, "bottomright")
        text(surface, self.fonts.small, "F awaria · D Dijkstra · Z zoom · P porównanie", (x, y + 1), INK3, "topright")


# rysowanie
class Renderer:
    # kolory przebiegu Dijkstry; widok porównania ma własne, reszta rysowania jest wspólna
    TREE, CHECK, DIJKSTRA_ROUTE = DIJKSTRA_SOFT, DIJKSTRA, DIJKSTRA
    CURRENT, VISITED, FRONTIER, UNVISITED = INK, DIJKSTRA, (120, 165, 225), (180, 180, 186)

    def __init__(self, sim, size=DEFAULT_SIZE, official=None):
        self.sim = sim
        self.layout = Layout(size)
        self.fonts = Fonts(self.layout.scale)
        self.official = official or describe(sim)
        self.label_font, self.badge_font = self.fonts.text, self.fonts.badge   # napisy na grafie
        self.controls = ControlBar(self.layout.controls, self.fonts, self.layout.scale)
        self._label_sides = {}
        self.split = False
        self.overlay = pygame.Surface(size, pygame.SRCALPHA)
        self._positions = {}
        self.narration_h = round(8 * self.layout.scale)
        self.legend_h = round(40 * self.layout.scale)
        # tabela statystyk pod grafem: nagłówek + jeden wiersz na fazę
        self.table_h = round(14 * self.layout.scale) + (len(sim.phases) + 1) * self.fonts.small.get_linesize()
        rho = sim.config["rho"]
        # skala feromonu: maksimum śladu w danej fazie (porównujemy łącza w obrębie fazy)
        self.trail_high = [max((t for f in p.frames for t in trails(p, f, rho).values()), default=0.0) or 1.0
                           for p in sim.phases]
        self.zoom = False
        area = self.graph_area()
        full = self.positions(area)
        xs = [full[n][0] for n in focus_nodes(sim)]
        ys = [full[n][1] for n in focus_nodes(sim)]
        span = (max(xs) - min(xs)) * (max(ys) - min(ys))
        self.zoom = span < ZOOM_BELOW * area.width * area.height

    # pozycje węzłów: jeden rzut na cały przebieg (stały układ we wszystkich fazach)
    def positions(self, rect):
        key = (tuple(rect), self.zoom)
        if key not in self._positions:
            pos = project(self.sim.graph, rect, round(22 * self.layout.scale))
            if self.zoom:
                pos = zoom_to(pos, focus_nodes(self.sim), rect, round(40 * self.layout.scale))
            self._positions[key] = pos
        return self._positions[key]

    def graph_area(self):
        g = self.layout.graph
        return pygame.Rect(g.x, g.y + self.narration_h, g.width,
                           g.height - self.narration_h - self.legend_h - self.table_h)

    def panels(self):
        area = self.graph_area()
        if not self.split:
            return None, area
        half = area.width // 2
        return pygame.Rect(area.x, area.y, half, area.height), pygame.Rect(area.x + half, area.y, half, area.height)

    def label(self, node):
        return name(self.sim.graph, node)

    # elementy grafu
    def draw_base(self, surface, pos, phase):
        failed = {frozenset(e) for e in phase.failed_edges}
        dead_nodes = set(phase.failed_nodes)
        for u, v in self.sim.graph.edges():
            if frozenset((u, v)) in failed or u in dead_nodes or v in dead_nodes:
                continue
            pygame.draw.aaline(surface, EDGE, pos[u], pos[v])

    def draw_failures(self, surface, pos, phase):
        s = self.layout.scale
        placed = []
        for number, edge in enumerate(phase.failed_edges, start=1):
            a, b = pos[edge[0]], pos[edge[1]]
            dashed(surface, FAIL, a, b, max(1, round(2 * s)), round(6 * s), round(5 * s))
            mid = self.failure_point(a, b, edge)
            cross(surface, mid, round(8 * s))
            if self.sim.n_failures > 1:
                self.failure_badge(surface, mid, number, placed)
        for number, node in enumerate(phase.failed_nodes, start=1):
            pygame.draw.aacircle(surface, FAIL, pos[node], round(13 * s), max(2, round(3 * s)))
            cross(surface, pos[node], round(8 * s))

    def failure_point(self, a, b, edge):
        """Środek łącza, odsunięty od S i T, jeśli łącze do nich dochodzi (żeby krzyżyk nie zasłaniał końców)."""
        t = 0.5
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        clear = 24 * self.layout.scale
        if edge[0] in (self.sim.source, self.sim.target) and length > 2 * clear:
            t = max(t, min(0.8, 1.6 * clear / length))
        if edge[1] in (self.sim.source, self.sim.target) and length > 2 * clear:
            t = min(t, max(0.2, 1 - 1.6 * clear / length))
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t

    def failure_badge(self, surface, mid, number, placed):
        """Numer awarii przy krzyżyku; przesuwany, gdy nachodzi na wcześniejszy numer."""
        s = self.layout.scale
        image = self.badge_font.render(str(number), True, INK)
        rect = image.get_rect().inflate(round(10 * s), round(4 * s))
        for dx, dy in ((14, -26), (14, 10), (-34, -26), (-34, 10), (14, -48), (-34, -48)):
            rect.topleft = (mid[0] + dx * s, mid[1] + dy * s)
            if not any(rect.colliderect(other) for other in placed):
                break
        placed.append(rect)
        pygame.draw.rect(surface, FAIL, rect, border_radius=round(6 * s))
        surface.blit(image, image.get_rect(center=rect.center))

    def draw_pheromone(self, surface, pos, phase, frame):
        s = self.layout.scale
        items = sorted(trails(phase, frame, self.sim.config["rho"]).items(), key=lambda item: item[1])
        high = self.trail_high[phase.index]
        for edge, trail in items:
            t = min(1.0, trail / high)
            if t < MIN_TRAIL:
                continue
            u, v = tuple(edge)
            color, width = trail_style(t)
            thick(surface, color, pos[u], pos[v], max(2, round(width * s)))

    def draw_optimum(self, surface, pos, path):
        s = self.layout.scale
        for a, b in path_edges(path):
            p, q = offset(pos[a], pos[b], OPTIMUM_OFFSET * s)
            dashed(surface, DIJKSTRA, p, q, max(2, round(3 * s)), round(10 * s), round(6 * s))

    def draw_route(self, surface, pos, path, color=ROUTE, width=ROUTE_W, outline=True):
        s = self.layout.scale
        if outline:
            for a, b in path_edges(path):
                thick(surface, PAGE, pos[a], pos[b], round((width + 4) * s))
        for a, b in path_edges(path):
            thick(surface, color, pos[a], pos[b], round(width * s))

    def draw_previous(self, surface, pos, path):
        s = self.layout.scale
        for a, b in path_edges(path):
            dashed(surface, INK2, pos[a], pos[b], max(1, round(2 * s)), round(3 * s), round(5 * s))

    def draw_ants(self, surface, pos, walks, progress):
        """progress None: całe ścieżki tej iteracji (pauza). 0..1: mrówki w drodze (interpolacja ścieżek)."""
        s = self.layout.scale
        self.overlay.fill((0, 0, 0, 0))
        for walk, reached in walks:
            points = [pos[n] for n in walk]
            if len(points) < 2:
                continue
            hops = len(points) - 1
            end = hops if progress is None else progress * hops
            whole = int(end)
            for a, b in zip(points[:whole], points[1:whole + 1]):
                pygame.draw.line(self.overlay, (*ANT, 170 if reached else 90), a, b, max(1, round(2 * s)))
            if progress is not None:
                head = points[min(whole, hops)]
                if whole < hops:
                    frac = end - whole
                    a, b = points[whole], points[whole + 1]
                    head = (a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac)
                    pygame.draw.line(self.overlay, (*ANT, 170), a, head, max(1, round(2 * s)))
                alpha = 255 if reached or whole < hops else 120
                pygame.draw.aacircle(self.overlay, (*PAGE, alpha), head, max(3, round(6 * s)))
                pygame.draw.aacircle(self.overlay, (*ANT, alpha), head, max(2, round(4.5 * s)))
        surface.blit(self.overlay, (0, 0))

    def node_radius(self):
        return max(2, round((NODE_R_LARGE if len(self.sim.graph) > LARGE_NETWORK else NODE_R) * self.layout.scale))

    def draw_node(self, surface, center, color):
        pygame.draw.aacircle(surface, color, center, self.node_radius())

    def draw_frontier_node(self, surface, center):
        self.draw_node(surface, center, self.FRONTIER)

    def inner_nodes(self, phase):
        """Działające węzły poza S i T, które mają własne oznaczenia."""
        return [n for n in self.sim.graph
                if n not in (self.sim.source, self.sim.target) and n not in phase.failed_nodes]

    def endpoint_box(self, pos, rect, node, image):
        """Miejsce etykiety S/T: ta sama strona we wszystkich fazach, z dala od awarii i innych węzłów."""
        key = (node, tuple(rect), self.zoom)
        if key not in self._label_sides:
            s = self.layout.scale
            p = pos[node]
            last = self.sim.phases[-1]
            avoid = [self.failure_point(pos[u], pos[v], (u, v)) for u, v in last.failed_edges
                     if u in pos and v in pos]
            avoid += [pos[n] for n in last.failed_nodes if n in pos]
            others = [q for n, q in pos.items() if n != node and abs(q[0] - p[0]) < 300 and abs(q[1] - p[1]) < 60]
            best = None
            for rank, side in enumerate(("right", "left", "above", "below")):
                box = image.get_rect().inflate(round(12 * s), round(4 * s))
                gap = 18 * s
                if side == "right":
                    box.midleft = (p[0] + gap, p[1])
                elif side == "left":
                    box.midright = (p[0] - gap, p[1])
                elif side == "above":
                    box.midbottom = (p[0], p[1] - gap)
                else:
                    box.midtop = (p[0], p[1] + gap)
                hidden = box.clamp(rect) != box
                area = box.inflate(round(16 * s), round(16 * s))
                score = (10 * sum(area.collidepoint(q) for q in avoid) + sum(box.collidepoint(q) for q in others)
                         + 100 * hidden + rank * 0.1)
                if best is None or score < best[0]:
                    best = (score, side)
            self._label_sides[key] = best[1]
        return self._label_sides[key]

    def draw_endpoints(self, surface, pos, rect):
        s = self.layout.scale
        for node, tag in ((self.sim.source, "S"), (self.sim.target, "T")):
            p = pos[node]
            pygame.draw.aacircle(surface, PAGE, p, round(15 * s))
            pygame.draw.aacircle(surface, INK, p, round(12 * s))
            text(surface, self.badge_font, tag, p, PAGE, "center")
            image = self.label_font.render(self.label(node), True, INK)
            box = image.get_rect().inflate(round(12 * s), round(4 * s))
            side, gap = self.endpoint_box(pos, rect, node, image), 18 * s
            if side == "right":
                box.midleft = (p[0] + gap, p[1])
            elif side == "left":
                box.midright = (p[0] - gap, p[1])
            elif side == "above":
                box.midbottom = (p[0], p[1] - gap)
            else:
                box.midtop = (p[0], p[1] + gap)
            box.clamp_ip(rect)
            pygame.draw.rect(surface, PAGE, box, border_radius=round(6 * s))
            surface.blit(image, image.get_rect(center=box.center))

    # panele grafu
    def draw_aco(self, surface, rect, tick, progress):
        sim = self.sim
        phase_index, iteration = sim.ticks[tick]
        phase = sim.phases[phase_index]
        frame = phase.frames[iteration]
        pos = self.positions(rect)
        surface.set_clip(rect)
        self.draw_base(surface, pos, phase)
        self.draw_pheromone(surface, pos, phase, frame)
        if phase_index > 0:
            self.draw_previous(surface, pos, sim.phases[phase_index - 1].final.best_path)
        self.draw_optimum(surface, pos, phase.optimum.path)
        self.draw_route(surface, pos, frame.best_path, outline=False)     # obwódka zakryłaby feromon
        for n in self.inner_nodes(phase):
            self.draw_node(surface, pos[n], NODE)
        # mrówki na wierzchu, żeby było je widać także na trasie ACO
        if progress is not None:
            self.draw_ants(surface, pos, phase.frames[iteration + 1].walks, progress)
        elif frame.walks:
            self.draw_ants(surface, pos, frame.walks, None)
        self.draw_failures(surface, pos, phase)        # krzyżyki łączy przy S/T są odsunięte od końców
        self.draw_endpoints(surface, pos, rect)
        surface.set_clip(None)
        if self.zoom:
            image = self.fonts.small.render("przybliżenie (Z: cała sieć)", True, INK3)
            box = image.get_rect(topright=(rect.right - 8, rect.y + 4)).inflate(12, 4)
            pygame.draw.rect(surface, SURFACE, box, border_radius=6)
            surface.blit(image, image.get_rect(center=box.center))

    def dijkstra_step(self, phase, iteration):
        """Jeden krok na iterację ACO. Gdy kroków jest więcej niż iteracji, są rozłożone na całą fazę."""
        last = len(phase.optimum.steps) - 1
        return min(iteration, last) if last <= phase.iterations else round(iteration / phase.iterations * last)

    def draw_dijkstra_previous(self, surface, pos, path):
        """Trasa Dijkstry sprzed awarii: tylko w widoku porównania."""

    def draw_dijkstra_graph(self, surface, rect, tick):
        """Sieć z bieżącym krokiem Dijkstry. Zwraca (numer kroku, krok, czy koniec)."""
        sim = self.sim
        phase_index, iteration = sim.ticks[tick]
        phase = sim.phases[phase_index]
        pos = self.positions(rect)
        s = self.layout.scale
        index = self.dijkstra_step(phase, iteration)
        step = phase.optimum.steps[index]
        done = index == len(phase.optimum.steps) - 1
        surface.set_clip(rect)
        self.draw_base(surface, pos, phase)
        if phase_index > 0:
            self.draw_dijkstra_previous(surface, pos, sim.phases[phase_index - 1].optimum.path)
        for a, b in step.tree:
            thick(surface, self.TREE, pos[a], pos[b], max(2, round(TREE_W * s)))
        if done:
            self.draw_route(surface, pos, phase.optimum.path, self.DIJKSTRA_ROUTE)
        else:
            for a, b in step.checked:
                thick(surface, self.CHECK, pos[a], pos[b], max(2, round(CHECK_W * s)))
        for n in self.inner_nodes(phase):
            if n == step.current and not done:
                self.draw_node(surface, pos[n], self.CURRENT)
            elif n in step.visited:
                self.draw_node(surface, pos[n], self.VISITED)
            elif n in step.frontier:
                self.draw_frontier_node(surface, pos[n])
            else:
                self.draw_node(surface, pos[n], self.UNVISITED)
        self.draw_failures(surface, pos, phase)
        self.draw_endpoints(surface, pos, rect)
        surface.set_clip(None)
        return index, step, done

    def draw_dijkstra(self, surface, rect, tick):
        index, step, done = self.draw_dijkstra_graph(surface, rect, tick)
        steps = self.sim.phases[self.sim.ticks[tick][0]].optimum.steps
        caption = (f"Dijkstra: krok {index} z {len(steps) - 1}"
                   + (f" · z kolejki: {self.label(step.current)}" if step.current is not None and not done else "")
                   + (" · optimum wyznaczone" if done else ""))
        text(surface, self.fonts.small, caption, (rect.x + 12, rect.bottom - 6), INK2, "bottomleft")
        pygame.draw.line(surface, BORDER, (rect.right - 1, rect.y + 8), (rect.right - 1, rect.bottom - 8))

    def legend_items(self):
        items = [("ant", "mrówki"), ("ramp", "feromon"), ("route", "trasa ACO"),
                 ("opt", "optimum Dijkstry"), ("prev", "trasa sprzed awarii"), ("fail", "awaria")]
        if self.sim.status == "no_failure":
            items = items[:4]
        return items

    def draw_legend(self, surface):
        g = self.layout.graph
        self.legend_row(surface, self.legend_items(), g.x + round(20 * self.layout.scale),
                        g.bottom - self.table_h - self.legend_h // 2)

    def legend_row(self, surface, items, x, y):
        s = self.layout.scale
        w = round(28 * s)
        for kind, label in items:
            if kind == "ant":
                pygame.draw.line(surface, lerp(ANT, SURFACE, 0.6), (x, y), (x + w - 8, y), max(1, round(2 * s)))
                pygame.draw.aacircle(surface, ANT, (x + w - 6, y), max(2, round(3.5 * s)))
            elif kind == "ramp":
                for i in range(w + 12):
                    color, width = trail_style(i / (w + 11))
                    pygame.draw.line(surface, color, (x + i, y - width * s / 2), (x + i, y + width * s / 2))
                x += 12
            elif kind == "route":
                thick(surface, ROUTE, (x, y), (x + w, y), round(ROUTE_W * s))
            elif kind == "opt":
                dashed(surface, DIJKSTRA, (x, y), (x + w, y), max(2, round(3 * s)), round(8 * s), round(4 * s))
            elif kind == "prev":
                dashed(surface, INK2, (x, y), (x + w, y), max(1, round(2 * s)), round(3 * s), round(4 * s))
            else:
                cross(surface, (x + w / 2, y), round(6 * s))
            r = text(surface, self.fonts.small, label, (x + w + round(8 * s), y), INK2, "midleft")
            x = r.right + round(22 * s)

    # tabela: Dijkstra i ACO w każdej fazie, tak jak widać je w bieżącym miejscu przebiegu
    def table_rows(self, tick):
        sim = self.sim
        now, iteration = sim.ticks[tick]
        rows = []
        for k, phase in enumerate(sim.phases):
            title = self.phase_name(k).lower()
            if k > now:
                rows.append((title, ["–"] * 8))
                continue
            opt = phase.optimum
            frame = phase.frames[iteration] if k == now else phase.final
            finished = k < now or iteration == phase.iterations
            times = self.official.times[k] if self.official.times else None
            ms = lambda v: "–" if v is None else f"{v:.2f}"  # noqa: E731
            found = frame.best_cost is not None
            g = gap(frame.best_cost, opt.cost) if found else None
            rows.append((title, [
                f"{opt.cost:.2f}", str(len(opt.path) - 1), "–" if times is None else f"{times.dijkstra_ms:.3f}",
                f"{frame.best_cost:.2f}" if found else "–",
                "–" if g is None else ("0%" if g < 1e-6 else f"+{g:.1f}%"),
                str(len(frame.best_path) - 1) if found else "–",
                f"{frame.best_iteration if found else '–'} / {phase.iterations}",
                ms(times.stable_ms) if finished and times is not None else "–"]))
        return rows

    def draw_table(self, surface, tick):
        g = self.layout.graph
        s = self.layout.scale
        x0, right = g.x + round(20 * s), g.right - round(20 * s)
        y = g.bottom - self.table_h
        pygame.draw.line(surface, BORDER, (x0, y), (right, y))
        self.table_body(surface, tick, x0, right, y + round(6 * s), self.fonts.small.get_linesize())

    def table_body(self, surface, tick, x0, right, y, line):
        font = self.fonts.small
        # kolumny: (nagłówek, prawa krawędź jako ułamek szerokości, kolor)
        columns = [("Dijkstra: koszt [ms]", 0.28, DIJKSTRA), ("skoki", 0.34, DIJKSTRA), ("czas [ms]", 0.43, DIJKSTRA),
                   ("ACO: koszt [ms]", 0.57, ACO), ("od optimum", 0.69, ACO), ("skoki", 0.75, ACO),
                   ("iteracja", 0.83, ACO), ("czas do trasy [ms]", 1.0, ACO)]
        width = right - x0
        text(surface, font, "faza", (x0, y), INK3)
        for name_, edge, color in columns:
            text(surface, font, name_, (x0 + edge * width, y), INK3, "topright")
        y += line
        for title, values in self.table_rows(tick):
            text(surface, font, title, (x0, y), INK2)
            for value, (_, edge, _) in zip(values, columns):
                text(surface, font, value, (x0 + edge * width, y), INK, "topright")
            y += line

    # kolumna: fazy, wskaźniki, wykres
    def rows(self, surface, x, y, width, items, font=None):
        """Wiersze "etykieta ... wartość" wyrównane do prawej krawędzi kolumny."""
        font = font or self.fonts.small
        for label, value, color in items:
            text(surface, font, label, (x, y), INK2)
            text(surface, font, value, (x + width, y), color, "topright")
            y += font.get_linesize()
        return y

    def section(self, surface, x, y, width, title):
        s = self.layout.scale
        pygame.draw.line(surface, BORDER, (x, y), (x + width, y))
        y += round(8 * s)
        text(surface, self.fonts.badge, title.upper(), (x, y), INK3)
        return y + self.fonts.badge.get_linesize() + round(2 * s)

    def draw_rail(self, surface, tick):
        sim = self.sim
        rail = self.layout.rail
        s = self.layout.scale
        pygame.draw.rect(surface, SURFACE, rail, border_radius=10)
        x, y = rail.x + round(18 * s), rail.y + round(14 * s)
        width = rail.width - round(36 * s)
        phase_index, iteration = sim.ticks[tick]
        phase = sim.phases[phase_index]
        frame = phase.frames[iteration]
        opt = phase.optimum

        text(surface, self.fonts.h2, self.phase_name(phase_index), (x, y))
        y += self.fonts.h2.get_linesize()
        text(surface, self.fonts.text, f"iteracja {iteration} / {phase.iterations}", (x, y), INK2)
        y += self.fonts.text.get_linesize() + round(10 * s)

        y = self.section(surface, x, y, width, "Koszt trasy")
        found = frame.best_cost is not None
        text(surface, self.fonts.big, f"{frame.best_cost:.2f} ms" if found else "–", (x, y), ACO if found else INK3)
        text(surface, self.fonts.small, "ACO", (x + width, y + round(8 * s)), INK2, "topright")
        y += self.fonts.big.get_linesize()
        text(surface, self.fonts.big, f"{opt.cost:.2f} ms", (x, y), DIJKSTRA)
        text(surface, self.fonts.small, "Dijkstra", (x + width, y + round(8 * s)), INK2, "topright")
        y += self.fonts.big.get_linesize() + round(4 * s)
        if found:
            g = gap(frame.best_cost, opt.cost)
            deviation = "0% (optimum)" if g < 1e-6 else f"+{g:.1f}%"
        else:
            deviation = "–" if iteration == 0 else "brak trasy"
        y = self.rows(surface, x, y, width, [("odchylenie ACO", deviation, INK)], self.fonts.text)
        y += round(12 * s)

        chart = pygame.Rect(x, y, width, rail.bottom - y - round(10 * s))
        if chart.height > 80 * s:
            self.draw_chart(surface, chart, phase, iteration)

    def draw_chart(self, surface, rect, phase, iteration):
        """Odchylenie najlepszej trasy od optimum w bieżącej fazie; skala obejmuje wszystkie wartości fazy."""
        s = self.layout.scale
        text(surface, self.fonts.small, "Zbieżność ACO (% od optimum)", rect.topleft, INK2)
        label_h = self.fonts.small.get_linesize()
        plot = pygame.Rect(rect.x + round(40 * s), rect.y + label_h + round(8 * s),
                           rect.width - round(46 * s), rect.height - 2 * label_h - round(12 * s))
        opt = phase.optimum.cost
        gaps = [gap(f.best_cost, opt) for f in phase.frames if f.best_cost is not None]
        top = nice_top(max(gaps, default=0.0))

        def to_y(value):
            return plot.bottom - value / top * plot.height

        def to_x(it):
            return plot.x + it / max(phase.iterations, 1) * plot.width

        for value in axis_ticks(top):
            y = to_y(value)
            pygame.draw.line(surface, RAISED, (plot.x, y), (plot.right, y))
            text(surface, self.fonts.small, f"{value:g}", (plot.x - 6, y), INK3, "midright")
        pygame.draw.line(surface, BORDER, plot.bottomleft, plot.bottomright)
        dashed(surface, DIJKSTRA, (plot.x, to_y(0)), (plot.right, to_y(0)), max(2, round(2 * s)), round(7 * s),
               round(4 * s))
        dashed(surface, INK2, (plot.x, to_y(5)), (plot.right, to_y(5)), 1, round(3 * s), round(4 * s))
        text(surface, self.fonts.small, "5%", (plot.right - 2, to_y(5) - 1), INK2, "bottomright")
        points = []
        for f in phase.frames[1:iteration + 1]:
            if f.best_cost is None:
                continue
            y = to_y(gap(f.best_cost, opt))
            if points:
                points.append((to_x(f.iteration), points[-1][1]))
            points.append((to_x(f.iteration), y))
        if not points and iteration > 0:
            text(surface, self.fonts.small, "ACO bez trasy w tej fazie",
                 (plot.centerx, plot.y + plot.height / 4), INK3, "center")   # z dala od linii 5%
        if len(points) == 1:
            pygame.draw.circle(surface, ACO, points[0], round(3 * s))
        elif points:
            pygame.draw.lines(surface, ACO, False, points, max(2, round(3 * s)))
        cursor = to_x(iteration)
        pygame.draw.line(surface, INK3, (cursor, plot.y), (cursor, plot.bottom))
        text(surface, self.fonts.small, "0", (plot.x, plot.bottom + 2), INK3, "topleft")
        text(surface, self.fonts.small, f"iteracja {phase.iterations}", (plot.right, plot.bottom + 2), INK3,
             "topright")

    def phase_name(self, k):
        if k == 0:
            return "Przed awarią"
        return f"Po awarii {k}" if self.sim.n_failures > 1 else "Po awarii"

    def time_note(self):
        source = self.official.time_source
        # return f"czasy obliczeń: {source}" if source else ""
        return ""

    def draw_header(self, surface):
        h = self.layout.header
        sim = self.sim
        title = f"{sim.topology}: {self.label(sim.source)} → {self.label(sim.target)}"
        text(surface, self.fonts.title, title, (h.x + 4, h.centery), INK, "midleft")
        text(surface, self.fonts.small, self.time_note(), (h.right - 4, h.centery), INK3, "midright")

    def draw(self, surface, player, mouse=(-1, -1)):
        surface.fill(PAGE)
        tick = player.index
        self.draw_header(surface)
        pygame.draw.rect(surface, SURFACE, self.layout.graph, border_radius=10)
        left, right = self.panels()
        if left is not None:
            self.draw_dijkstra(surface, left, tick)
        self.draw_aco(surface, right, tick, player.progress())
        self.draw_legend(surface)
        self.draw_table(surface, tick)
        self.draw_rail(surface, tick)
        self.controls.draw(surface, player, mouse)


# pętla
def handle_key(player, renderer, key, mods):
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
    elif key == pygame.K_PAGEDOWN:
        player.seek_phase(player.phase() + 1)
    elif key == pygame.K_PAGEUP:
        player.seek_phase(player.phase() - (0 if player.sim.ticks[player.index][1] else 1))
    elif key in (pygame.K_0, pygame.K_1, pygame.K_2, pygame.K_3):
        player.seek_phase(key - pygame.K_0)
    elif key == pygame.K_f:
        player.next_failure()
    elif key == pygame.K_d:
        renderer.split = not renderer.split
    elif key == pygame.K_z:
        renderer.zoom = not renderer.zoom
    elif key == pygame.K_r:
        player.seek(0)
        player.playing = True


def handle_button(player, name_):
    if name_ == "start":
        player.seek(0)
    elif name_ == "back":
        player.press_step(-1)
    elif name_ == "play":
        player.toggle()
    elif name_ == "forward":
        player.press_step(1)
    elif name_ == "end":
        player.seek(player.last)
    elif name_ == "slower":
        player.change_speed(-1)
    elif name_ == "faster":
        player.change_speed(1)


def views(sim, size):
    """Widok główny i widok porównania tego samego przebiegu."""
    from src.visualization.comparison import ComparisonRenderer  # tutaj, bo comparison importuje ten moduł

    official = describe_with_times(sim)
    return [Renderer(sim, size, official), ComparisonRenderer(sim, size, official)]


def screenshot(sim, path, phase=0, iteration=None, ants=0.5, size=DEFAULT_SIZE, dijkstra=False,
               comparison=False):
    """Zapisuje jedną klatkę do pliku PNG bez otwierania okna.

    iteration None: koniec fazy. ants: postęp ruchu mrówek następnej iteracji (0..1), None: bez ruchu.
    """
    pygame.init()
    surface = pygame.Surface(size)
    renderer = views(sim, size)[1 if comparison else 0]
    renderer.split = dijkstra
    player = Player(sim)
    phase = min(phase, len(sim.phases) - 1)
    last = sim.phases[phase].iterations
    iteration = last if iteration is None else min(iteration, last)
    player.seek(sim.phase_start(phase) + iteration)
    if ants is not None and iteration < last:
        player.playing = True
        player.elapsed = player.hold() + ants / player.speed
    renderer.draw(surface, player)
    pygame.image.save(surface, str(path))
    pygame.quit()


def run(sim, size=DEFAULT_SIZE, speed=None, play=False, comparison=False):
    pygame.init()
    screen = pygame.display.set_mode(size)
    pygame.display.set_caption(f"ACO: {sim.topology}")
    both = views(sim, size)        # wspólny Player i przybliżenie, więc P zmienia tylko układ
    renderer = both[1 if comparison else 0]
    player = Player(sim)
    player.playing = play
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
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_p:
                other = both[1 - both.index(renderer)]
                other.zoom = renderer.zoom
                renderer = other
                dragging = False
            elif event.type == pygame.KEYDOWN:
                handle_key(player, renderer, event.key, event.mod)
            elif event.type == pygame.KEYUP and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                player.release_step()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                target = renderer.controls.hit(event.pos)
                if target == "slider":
                    dragging = True
                    player.playing = False
                    player.seek(renderer.controls.slider_index(event.pos[0], len(sim.ticks)))
                elif target:
                    handle_button(player, target)
            elif event.type == pygame.MOUSEMOTION and dragging:
                player.seek(renderer.controls.slider_index(event.pos[0], len(sim.ticks)))
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging = False
                player.release_step()

        player.update(dt)
        renderer.draw(screen, player, pygame.mouse.get_pos())
        pygame.display.flip()

    pygame.quit()
