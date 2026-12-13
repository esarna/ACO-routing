"""Widok porównania: Dijkstra (lewo) i ACO (prawo) obok siebie, pod nimi wykres kosztu i tabela.

Układ i styl z pierwszej wersji wizualizacji. Panel z mrówkami, tabela i dane są te same co w widoku
głównym (app.Renderer). Klawisz P przełącza widoki w trakcie przebiegu.
"""
import pygame

from src.visualization.app import ControlBar, Renderer, cross, dashed, path_edges, text

BG = (250, 250, 249)
BORDER = (228, 228, 231)
TEXT = (39, 39, 42)
MUTED = (113, 113, 122)
NODE = (82, 82, 91)
UNVISITED = (161, 161, 170)
ROUTE = (37, 99, 235)
OLD_ROUTE = (191, 219, 254)
CHECK = (124, 58, 237)
TREE = (196, 181, 253)
FAIL = (220, 38, 38)
ACO_LINE = (234, 88, 12)
WHITE = (255, 255, 255)
BUTTON = (244, 244, 245)


class ComparisonFonts:
    def __init__(self, scale):
        family = "helveticaneue,helvetica,arial"
        size = lambda px: max(12, round(px * scale))  # noqa: E731
        self.title = pygame.font.SysFont(family, size(17), bold=True)
        self.text = pygame.font.SysFont(family, size(15))
        self.small = pygame.font.SysFont(family, size(13))
        self.badge = pygame.font.SysFont(family, size(14), bold=True)


class ComparisonBar(ControlBar):
    """Cienki pasek odtwarzania w ramce. Działa tak samo jak w widoku głównym."""

    def __init__(self, rect, fonts, scale):
        self.rect, self.fonts = rect, fonts
        px = lambda value: round(value * scale)  # noqa: E731
        w, h = px(34), px(30)
        x, y = rect.x + px(10), rect.centery - h // 2
        self.buttons = {}
        for name in ("start", "back", "play", "forward", "end"):
            self.buttons[name] = pygame.Rect(x, y, w, h)
            x += w + px(4)
        x += px(18)
        self.buttons["slower"] = pygame.Rect(x, y, h, h)
        self.speed_label = pygame.Rect(x + h, y, px(80), h)
        self.buttons["faster"] = pygame.Rect(self.speed_label.right, y, h, h)
        left = self.buttons["faster"].right + px(24)
        self.track = pygame.Rect(left, rect.centery - px(2), rect.right - px(130) - left, px(4))

    def draw(self, surface, player, mouse):
        sim = player.sim
        pygame.draw.rect(surface, BORDER, self.rect, 1, border_radius=6)
        for name, rect in self.buttons.items():
            pygame.draw.rect(surface, BORDER if rect.collidepoint(mouse) else BUTTON, rect, border_radius=5)
            self.draw_icon(surface, name, rect, player.playing)
        text(surface, self.fonts.small, f"{player.speed} it./s", self.speed_label.center, TEXT, "center")

        n = len(sim.ticks)
        x, y = self.slider_x(player.index, n), self.track.centery
        pygame.draw.rect(surface, BORDER, self.track, border_radius=2)
        pygame.draw.rect(surface, MUTED, (self.track.x, self.track.y, x - self.track.x, self.track.height),
                         border_radius=2)
        for phase in sim.phases[1:]:
            mark = self.slider_x(sim.phase_start(phase.index), n)
            pygame.draw.line(surface, FAIL, (mark, y - 10), (mark, y + 10), 2)
        pygame.draw.aacircle(surface, WHITE, (x, y), 8)
        pygame.draw.aacircle(surface, TEXT, (x, y), 8, 2)
        text(surface, self.fonts.small, f"klatka {player.index + 1} / {n}", (self.rect.right - 12, self.rect.centery),
             MUTED, "midright")


class ComparisonRenderer(Renderer):
    def __init__(self, sim, size, official=None):
        super().__init__(sim, size, official)
        self.zoom = False                        # na starcie cała sieć, Z przybliża
        s = self.layout.scale
        px = lambda value: round(value * s)  # noqa: E731
        self.fonts = ComparisonFonts(s)
        w, h = size
        margin, gap = px(20), px(14)
        footer = px(28)
        self.header_h, self.legend_h = px(60), px(56)
        bar = pygame.Rect(margin, h - footer - px(40), w - 2 * margin, px(40))
        bottom_h = px(176)
        bottom = bar.y - gap - bottom_h
        panel_w = (w - 3 * margin) // 2
        self.left = pygame.Rect(margin, px(14), panel_w, bottom - gap - px(14))
        self.right = self.left.move(panel_w + margin, 0)
        table_w = px(790)
        self.chart = pygame.Rect(margin, bottom, w - 3 * margin - table_w, bottom_h)
        self.table = pygame.Rect(self.chart.right + margin, bottom, table_w, bottom_h)
        self.footer_y = bar.bottom + footer // 2
        self.controls = ComparisonBar(bar, self.fonts, s)

    def graph_rect(self, panel):
        return pygame.Rect(panel.x + 1, panel.y + self.header_h, panel.width - 2,
                           panel.height - self.header_h - self.legend_h)

    def card(self, surface, rect, title, subtitle="", detail=""):
        s = self.layout.scale
        pygame.draw.rect(surface, BORDER, rect, 1, border_radius=6)
        x = rect.x + round(14 * s)
        r = text(surface, self.fonts.title, title, (x, rect.y + 12 * s), TEXT)
        text(surface, self.fonts.text, subtitle, (r.right + 12 * s, r.centery), MUTED, "midleft")
        text(surface, self.fonts.small, detail, (x, rect.y + 37 * s), MUTED)

    def legend_line(self, surface, panel):
        s = self.layout.scale
        top = panel.bottom - self.legend_h
        pygame.draw.line(surface, BORDER, (panel.x + 14 * s, top), (panel.right - 14 * s, top))
        return panel.x + round(14 * s), top + round(17 * s), round(21 * s)

    # Dijkstra
    def dijkstra_step(self, phase, iteration):
        """Jeden krok na iterację ACO. Gdy kroków jest więcej niż iteracji, są rozłożone na całą fazę."""
        last = len(phase.optimum.steps) - 1
        return min(iteration, last) if last <= phase.iterations else super().dijkstra_step(phase, iteration)

    def ring(self, surface, center, r):
        pygame.draw.aacircle(surface, WHITE, center, r)
        pygame.draw.aacircle(surface, CHECK, center, r, 2)

    def draw_dijkstra(self, surface, rect, tick):
        sim, s = self.sim, self.layout.scale
        phase_index, iteration = sim.ticks[tick]
        phase = sim.phases[phase_index]
        index, last = self.dijkstra_step(phase, iteration), len(phase.optimum.steps) - 1
        step, done = phase.optimum.steps[index], index == last
        area = self.graph_rect(rect)
        pos = self.positions(area)

        def lines(edges, color, width):
            for a, b in edges:
                pygame.draw.line(surface, color, pos[a], pos[b], max(1, round(width * s)))

        surface.set_clip(area)
        self.draw_base(surface, pos, phase)
        if phase_index > 0:
            lines(path_edges(sim.phases[phase_index - 1].optimum.path), OLD_ROUTE, 7)
        lines(step.tree, TREE, 3)
        if done:
            lines(path_edges(phase.optimum.path), ROUTE, 4)
        else:
            lines(step.checked, CHECK, 2)
        r = max(3, round((3 if len(sim.graph) > 60 else 4) * s))
        for n in sim.graph:
            if n in (sim.source, sim.target) or n in phase.failed_nodes:
                continue
            if n == step.current and not done:
                pygame.draw.aacircle(surface, CHECK, pos[n], r + 1)
            elif n in step.visited:
                pygame.draw.aacircle(surface, NODE, pos[n], r)
            elif n in step.frontier:
                self.ring(surface, pos[n], r)
            else:
                pygame.draw.aacircle(surface, UNVISITED, pos[n], r)
        self.draw_failures(surface, pos, phase)
        self.draw_endpoints(surface, pos, area)
        surface.set_clip(None)

        if step.current is None:
            detail = f"start: w kolejce tylko źródło {self.label(sim.source)}"
        elif done:
            detail = f"cel osiągnięty, koszt trasy {phase.optimum.cost:.2f} ms"
        else:
            detail = (f"z kolejki zdjęty {self.label(step.current)} (odległość {step.distance:.2f} ms), "
                      f"sprawdzone łącza: {len(step.checked)}")
        self.card(surface, rect, "Dijkstra", f"{self.phase_name(phase_index).lower()}, krok {index}/{last}", detail)
        self.dijkstra_legend(surface, rect)

    def dijkstra_legend(self, surface, rect):
        s = self.layout.scale
        x0, y, line = self.legend_line(surface, rect)
        rows = [[("node", NODE, "odwiedzony"), ("ring", CHECK, "w kolejce"), ("node", CHECK, "bieżący"),
                 ("node", UNVISITED, "nieodwiedzony")],
                [(2, CHECK, "sprawdzane łącza"), (3, TREE, "drzewo ścieżek"), (4, ROUTE, "trasa")]]
        if len(self.sim.phases) > 1:
            rows[1] += [(7, OLD_ROUTE, "trasa sprzed awarii"), ("cross", FAIL, "awaria")]
        for row in rows:
            x = x0
            for kind, color, label in row:
                center = (x + 9 * s, y)
                if kind == "ring":
                    self.ring(surface, center, round(4 * s))
                elif kind == "cross":
                    cross(surface, center, round(5 * s), width=round(3 * s))
                elif kind == "node":
                    pygame.draw.aacircle(surface, color, center, round(4 * s))
                else:
                    pygame.draw.line(surface, color, (x, y), (x + 18 * s, y), round(kind * s))
                x = text(surface, self.fonts.small, label, (x + 24 * s, y), MUTED, "midleft").right + round(16 * s)
            y += line

    # ACO: rysunek z widoku głównego w ramce porównania
    def draw_aco_card(self, surface, rect, tick, progress):
        sim, s = self.sim, self.layout.scale
        phase_index, iteration = sim.ticks[tick]
        self.draw_aco(surface, self.graph_rect(rect), tick, progress)
        c, b = sim.config, sim.budget
        detail = (f"α = {c['alpha']:g}   β = {c['beta']:g}   ρ = {c['rho']:g}   Q = {c['q']:g}   "
                  f"mrówki × iteracje: {b['ants']} × {b['iterations']}")
        if len(sim.phases) > 1:
            detail += f", po awarii {b['reroute_ants']} × {b['reroute_iterations']} ({sim.variant})"
        self.card(surface, rect, "ACO", f"{self.phase_name(phase_index).lower()}, "
                                        f"iteracja {iteration}/{sim.phases[phase_index].iterations}", detail)
        x, y, line = self.legend_line(surface, rect)
        items = self.legend_items()
        self.legend_row(surface, items[:4], x, y)
        self.legend_row(surface, items[4:], x, y + line)

    # wykres kosztu we wszystkich fazach
    def draw_cost_chart(self, surface, tick):
        sim, rect, s = self.sim, self.chart, self.layout.scale
        small = self.fonts.small
        now, iteration = sim.ticks[tick]
        self.card(surface, rect, "Koszt trasy [ms]")
        plot = pygame.Rect(rect.x + round(56 * s), rect.y + round(46 * s), rect.width - round(76 * s),
                           rect.height - round(74 * s))
        starts = [sum(p.iterations for p in sim.phases[:k]) for k in range(len(sim.phases))]
        total = starts[-1] + sim.phases[-1].iterations
        costs = [p.optimum.cost for p in sim.phases]
        costs += [f.best_cost for p in sim.phases for f in p.frames if f.best_cost is not None]
        low, high = min(costs) * 0.95, max(costs) * 1.05

        def to_xy(x, cost):
            return (plot.x + x / max(total, 1) * plot.width,
                    plot.bottom - (cost - low) / (high - low) * plot.height)

        for k in range(4):
            cost = low + (high - low) * k / 3
            y = to_xy(0, cost)[1]
            pygame.draw.line(surface, BORDER, (plot.x, y), (plot.right, y))
            text(surface, small, f"{cost:.1f}", (plot.x - 8 * s, y), MUTED, "midright")
        pygame.draw.line(surface, MUTED, plot.bottomleft, plot.bottomright)
        for value in [*starts, total]:
            text(surface, small, str(value), (to_xy(value, low)[0], plot.bottom + 4 * s), MUTED, "midtop")
        middle = max(zip(starts, [*starts[1:], total]), key=lambda span: span[1] - span[0])
        text(surface, small, "iteracja", (to_xy(sum(middle) / 2, low)[0], plot.bottom + 4 * s), MUTED, "midtop")

        for k, phase in enumerate(sim.phases[:now + 1]):
            if k > 0:
                x = to_xy(starts[k], low)[0]
                pygame.draw.line(surface, FAIL, (x, plot.y), (x, plot.bottom), 2)
            shown = phase.frames[:iteration + 1] if k == now else phase.frames
            points = []
            for f in shown:
                if f.best_cost is not None:
                    x, y = to_xy(starts[k] + f.iteration, f.best_cost)
                    if points:
                        points.append((x, points[-1][1]))
                    points.append((x, y))
            if len(points) > 1:
                pygame.draw.lines(surface, ACO_LINE, False, points, 2)
            dashed(surface, ROUTE, to_xy(starts[k], phase.optimum.cost),
                   to_xy(starts[k] + phase.iterations, phase.optimum.cost), 2, 6, 5)
            if points and k == now:
                pygame.draw.aacircle(surface, ACO_LINE, points[-1], 4)

        x, y = rect.right - 14 * s, rect.y + 21 * s
        r = text(surface, small, "Dijkstra (optimum)", (x, y), MUTED, "midright")
        dashed(surface, ROUTE, (r.x - 26 * s, y), (r.x - 6 * s, y), 2, 6, 5)
        r = text(surface, small, "ACO", (r.x - 40 * s, y), MUTED, "midright")
        pygame.draw.line(surface, ACO_LINE, (r.x - 26 * s, y), (r.x - 6 * s, y), 2)

    def draw_statistics(self, surface, tick):
        rect, s = self.table, self.layout.scale
        self.card(surface, rect, "Statystyki", self.time_note())
        x0, right, y = rect.x + round(14 * s), rect.right - round(14 * s), rect.y + round(44 * s)
        line = round(24 * s)
        pygame.draw.line(surface, BORDER, (x0, y + line - 5 * s), (right, y + line - 5 * s))
        self.table_body(surface, tick, x0, right, y, line)

    def draw_footer(self, surface):
        sim, x = self.sim, self.left.x
        info = f"{sim.topology}   z {self.label(sim.source)} do {self.label(sim.target)}"
        text(surface, self.fonts.small, info, (x, self.footer_y), TEXT, "midleft")
        hints = "spacja: start/pauza   strzałki: krok i tempo   F: awaria   Z: przybliżenie   P: widok główny   Esc"
        text(surface, self.fonts.small, hints, (self.right.right, self.footer_y), MUTED, "midright")

    def draw(self, surface, player, mouse=(-1, -1)):
        surface.fill(BG)
        tick = player.index
        self.draw_dijkstra(surface, self.left, tick)
        self.draw_aco_card(surface, self.right, tick, player.progress())
        self.draw_cost_chart(surface, tick)
        self.draw_statistics(surface, tick)
        self.controls.draw(surface, player, mouse)
        self.draw_footer(surface)
