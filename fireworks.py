"""Render the twelve-second ASCII fireworks film, or preview it in Pygame."""

from bisect import bisect_right
from dataclasses import dataclass
import math
from pathlib import Path
import random

from render_runtime import (
    DURATION, FPS, HEIGHT, PANEL_TOP, TAU, WIDTH, color_source,
    font, label, pygame, run_cli,
)

WATERLINE = 955
GLYPHS = "*+.:"
FOCAL, CAMERA_Y = 580, 633
PITCH_SIN, PITCH_COS = math.sin(0.32), math.cos(0.32)


def gold_sphere(rng, count):
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        azimuth = i * math.pi * (3 - math.sqrt(5))
        radius = math.sqrt(1 - z * z)
        speed = rng.uniform(285, 374)
        if i % 5 == 0:
            speed *= rng.uniform(0.38, 0.75)
        vx = math.cos(azimuth) * radius * speed
        vy = math.sin(azimuth) * radius * speed
        yield vx, vy


def silver_fan(rng, count):
    for i in range(count):
        spoke = i % 9
        spread = (spoke - 4) * 0.235
        angle = spread + rng.gauss(0, 0.033)
        speed = rng.uniform(175, 515)
        vx = math.sin(angle) * speed
        vy = -math.cos(angle) * speed
        yield vx, vy


def motion(vx, vy, age, life):
    travel = -math.expm1(-0.38 * age) / 0.38
    x = vx * travel
    y = vy * travel + 0.5 * 111 * age**2
    fade = max(0, 1 - age / life) ** 1.36
    return x, y, fade


def world_slope(y):
    ray = (CAMERA_Y - y) / FOCAL
    height = ray * PITCH_COS - PITCH_SIN
    depth = PITCH_COS + ray * PITCH_SIN
    return height / depth


def mirror_point(x, y, water_slope):
    height = world_slope(y)
    mirror = 2 * water_slope - height
    direct_z = PITCH_COS - height * PITCH_SIN
    mirror_z = PITCH_COS - mirror * PITCH_SIN
    mirror_y = PITCH_SIN + mirror * PITCH_COS
    sx = WIDTH / 2 + (x - WIDTH / 2) * direct_z / mirror_z
    sy = CAMERA_Y - FOCAL * mirror_y / mirror_z
    return sx, sy


@dataclass(frozen=True)
class Cue:
    start: float
    launch: float
    origin: tuple
    base: int
    water_y: float
    water_slope: float
    palette: tuple
    seed: int
    count: int
    pattern: object
    scale: float = 1.0

    @property
    def accent(self):
        return self.palette[1]


GOLD = ((255, 133, 42), (255, 196, 91), (255, 239, 174))
SILVER = ((76, 152, 255), (153, 211, 255), (226, 246, 255))
ROSE = ((244, 72, 128), (255, 123, 177), (255, 199, 212))
VIOLET = ((157, 97, 255), (198, 146, 255), (232, 199, 255))
MINT = ((56, 212, 184), (116, 241, 211), (204, 255, 232))


def shot(start, x, y, palette, seed, pattern, scale, rise=0.66):
    start = round(start * FPS) / FPS
    count = round((490 if pattern is silver_fan else 440) * scale)
    water_y = (939 if pattern is silver_fan else 910) + seed % 13
    return Cue(start, start - rise, (x, y), x, water_y, world_slope(water_y),
               palette, seed, count, pattern, scale)


def finale():
    return (
        shot(8.43, 539, 436, GOLD, 53, gold_sphere, 1.40),
        shot(8.67, 246, 598, ROSE, 73, gold_sphere, 0.54),
        shot(8.67, 837, 565, MINT, 91, gold_sphere, 0.48),
        shot(9.00, 303, 823, SILVER, 17, silver_fan, 0.45),
        shot(9.00, 785, 836, VIOLET, 24, silver_fan, 0.49),
        shot(9.38, 282, 319, VIOLET, 34, gold_sphere, 0.45),
        shot(9.43, 826, 347, ROSE, 52, gold_sphere, 0.45),
        shot(9.67, 557, 814, GOLD, 38, silver_fan, 0.54),
    )


def opening():
    return (
        shot(1.73, 528, 418, GOLD, 309, gold_sphere, 1.35,
             rise=1.10),
        shot(2.30, 257, 519, GOLD, 426, gold_sphere, 0.49),
        shot(2.43, 818, 491, GOLD, 522, gold_sphere, 0.53),
        shot(2.90, 332, 699, ROSE, 927, gold_sphere, 0.43),
        shot(3.04, 795, 667, MINT, 883, gold_sphere, 0.47),
    )


def fan_show():
    return (
        shot(4.97, 550, 800, SILVER, 834, silver_fan, 1.35),
        shot(5.20, 294, 846, MINT, 877, silver_fan, 0.54),
        shot(5.27, 792, 818, VIOLET, 581, silver_fan, 0.56),
        shot(5.58, 235, 418, SILVER, 722, gold_sphere, 0.45),
        shot(5.70, 875, 458, ROSE, 113, gold_sphere, 0.40),
        shot(6.23, 714, 274, VIOLET, 901, gold_sphere, 0.44),
    )


SHOTS = opening() + fan_show() + finale()

PANELS = (
    ("Gold sphere", GOLD[1], (gold_sphere, motion, opening)),
    ("Silver-blue fan", SILVER[1], (silver_fan, motion, fan_show)),
    ("Finale", ROSE[1], (finale, world_slope, mirror_point)),
)
PANEL_SWITCHES = (SHOTS[5].start, SHOTS[11].start)
FIREWORKS_BGM = Path(__file__).with_name("soundtrack.m4a")
FIREWORKS_BGM_CREDIT = (
    "Origami by Scott Buckley, CC BY 4.0. scottbuckley.com.au/library/origami/"
)


@dataclass(frozen=True)
class Spark:
    vx: float
    vy: float
    life: float
    delay: float
    color: tuple
    glyph: str
    phase: float


def spark_field(cue):
    rng = random.Random(cue.seed)
    lifetime = (2.65, 3.75) if cue.scale > 1 else (2.05, 3.25)
    return [
        Spark(vx * cue.scale, vy * cue.scale, rng.uniform(*lifetime),
              rng.uniform(0, 0.11),
              rng.choice(cue.palette), rng.choice("**++....::"),
              rng.random() * TAU)
        for vx, vy in cue.pattern(rng, cue.count)
    ]


def backdrop():
    """Build the entire landscape by stamping the four ASCII glyphs."""
    image = pygame.Surface((WIDTH, PANEL_TOP))
    image.fill((5, 9, 18))
    rng = random.Random(261)
    face = font(16, monospace=True)
    stamps = {}

    def stamp(x, y, glyph, color):
        key = glyph, color
        if key not in stamps:
            stamps[key] = face.render(glyph, True, color)
        image.blit(stamps[key], (x, y))

    for y in range(15, WATERLINE, 13):
        for x in range(4, WIDTH, 12):
            horizon = (y / WATERLINE) ** 3
            if rng.random() < 0.06 + 0.30 * horizon:
                shade = rng.randrange(3)
                stamp(x, y, ".", (17 + shade * 5, 25 + shade * 7, 42 + shade * 9))

    for _ in range(130):
        x, y = rng.randrange(12, WIDTH - 12), rng.randrange(18, 876)
        glyph = rng.choice(".....::+*")
        color = rng.choice(((27, 37, 56), (39, 53, 75), (58, 73, 98)))
        stamp(x, y, glyph, color)

    for x in range(2, WIDTH, 9):
        shore = abs(x - WIDTH / 2) / (WIDTH / 2)
        ridge = round(WATERLINE - 12 - 103 * shore**1.65
                      + math.sin(x * 0.019) * 13 * shore)
        stamp(x, ridge, "+" if rng.random() < 0.14 else ":", (38, 52, 72))
        for y in range(ridge + 9, WATERLINE - 6, 10):
            if rng.random() < 0.82:
                glyph = rng.choice("...::+")
                color = rng.choice(((15, 22, 35), (20, 29, 44), (28, 38, 54)))
                stamp(x, y, glyph, color)

    for y in range(WATERLINE - 1, PANEL_TOP - 8, 9):
        depth = (y - WATERLINE) / (PANEL_TOP - WATERLINE)
        for x in range(1, WIDTH, 9):
            ripple = math.sin(x * 0.061 + y * 0.37) + 0.7 * math.sin(y * 0.51 - x * 0.023)
            if rng.random() < 0.54 + 0.23 * ripple:
                level = max(0, min(4, round(1.6 + ripple + rng.random() - depth)))
                color = (8 + 2 * level, 14 + 3 * level, 23 + 4 * level)
                glyph = rng.choice("...::+") if level > 2 else "."
                stamp(x + rng.randrange(-3, 4), y, glyph, color)

    bank = world_slope(WATERLINE - 4)
    for left in range(23, WIDTH - 32, 35):
        district = abs(math.sin(left * 0.011))
        floors = round(rng.uniform(3, 9) + 6 * district)
        for column in range(rng.choice((2, 3))):
            x = left + column * 9
            for floor in range(floors):
                y = WATERLINE - 15 - floor * 9
                lit = rng.random() < 0.18
                color = rng.choice(((90, 117, 147), (156, 130, 78), (85, 133, 147))) if lit else (22, 32, 49)
                stamp(x, y, rng.choice(":+") if lit else ".", color)
                if lit and rng.random() < 0.75:
                    rx, ry = mirror_point(x, y, bank)
                    stamp(rx + rng.randrange(-4, 5), ry, ".",
                          tuple(channel // 3 for channel in color))

    for x in range(20, WIDTH - 18, 13):
        if rng.random() < 0.25:
            continue
        color = rng.choice(((104, 80, 50), (112, 106, 79), (59, 91, 110)))
        stamp(x, WATERLINE - 16, "+" if rng.random() < 0.20 else ":", color)
        rx, ry = mirror_point(x, WATERLINE - 16, bank)
        stamp(rx, ry, ".", tuple(channel // 3 for channel in color))
    return image


class GlyphFilm:
    title = "After the Spark"
    palette = ()
    source_file = "FIREWORKS.PY"
    panel_count = 3

    def __init__(self):
        self.frame = pygame.Surface((WIDTH, HEIGHT), depth=24)
        self.effects = pygame.Surface((WIDTH, PANEL_TOP), depth=24)
        self.supply_glyphs()
        self.small = font(18, monospace=True)
        self.code = font(24, monospace=True)

    def supply_glyphs(self):
        self.glyphs = {}
        for size in (13, 21, 29, 41):
            face = font(size, monospace=True)
            for color in self.palette:
                for glyph in GLYPHS:
                    for strength in range(1, 17):
                        ink = tuple(round(channel * strength / 16) for channel in color)
                        self.glyphs[size, color, glyph, strength] = face.render(
                            glyph, True, ink, (0, 0, 0))

    def glyph(self, x, y, glyph, size, color, light):
        strength = min(16, round(light * 16))
        if strength <= 0:
            return
        stamp = self.glyphs[size, color, glyph, strength]
        self.effects.blit(stamp, (round(x - stamp.get_width() / 2),
                                  round(y - stamp.get_height() / 2)),
                          special_flags=pygame.BLEND_RGB_ADD)

    def make_panel(self, title, accent, functions, index):
        panel = pygame.Surface((WIDTH, HEIGHT - PANEL_TOP))
        panel.fill((11, 17, 27))
        muted = (112, 137, 159)
        pygame.draw.line(panel, (46, 63, 82), (0, 0), (WIDTH, 0), 2)
        pygame.draw.line(panel, accent, (62, 0), (224, 0), 3)
        label(panel, self.small, self.source_file, 62, 29, (200, 215, 231))
        label(panel, self.small, title.upper(), 1018, 29, accent, right=True)
        pygame.draw.line(panel, (36, 51, 68), (62, 72), (1018, 72))

        rows = []
        for function in functions:
            if rows:
                rows.append((None, None))
            rows.extend(color_source(self.code, function, accent))
        step = 30
        strip = pygame.Surface((948, len(rows) * step))
        strip.fill((11, 17, 27))
        pygame.draw.line(strip, (37, 49, 65), (57, 0), (57, strip.get_height()))
        for row, (number, bitmap) in enumerate(rows):
            if number is not None:
                y = row * step
                label(strip, self.small, f"{number:03}", 14, y + 4, muted)
                strip.blit(bitmap, (72, y))
        pygame.draw.line(panel, (36, 51, 68), (62, 581), (1018, 581))
        label(panel, self.small, f"{index + 1:02} / {self.panel_count:02}", 62, 605, accent)
        label(panel, self.small, "1080 × 1920  /  30 FPS", 1018, 605, muted, right=True)
        return panel, strip, len(rows), step

    def finish(self, code_panel, accent, phase):
        panel, strip, lines, step = code_panel
        self.frame.blit(self.effects, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.frame.blit(panel, (0, PANEL_TOP))
        top, bottom = PANEL_TOP + 87, PANEL_TOP + 566
        height = bottom - top
        excess = max(0, strip.get_height() - height)
        offset = round(excess * phase)
        self.frame.blit(strip, (62, top), (0, offset, strip.get_width(), height))
        row = min(lines - 1, int(phase * lines))
        y = top + row * step - offset
        highlight = pygame.Rect(62, y, strip.get_width(), step)
        highlight = highlight.clip(pygame.Rect(62, top, strip.get_width(), height))
        background = tuple(channel // 9 for channel in accent)
        self.frame.fill(background, highlight, special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.rect(self.frame, accent, (62, highlight.y, 3, highlight.height))
        return self.frame


class Film(GlyphFilm):
    palette = {color for cue in SHOTS for color in cue.palette}

    def __init__(self):
        super().__init__()
        self.landscape = backdrop()
        self.sparks = [spark_field(cue) for cue in SHOTS]
        self.panels = [self.make_panel(*panel, index) for index, panel in enumerate(PANELS)]

    def reflected_glyph(self, x, y, cue, t, glyph, color, light):
        sx, sy = mirror_point(x, y, cue.water_slope)
        if not WATERLINE + 9 < sy < PANEL_TOP - 7:
            return
        depth = (sy - WATERLINE) / (PANEL_TOP - WATERLINE)
        ripple = math.sin(sy * 0.17 + sx * 0.012 - 4.8 * t)
        cross = math.sin(sy * 0.36 - sx * 0.016 + 3.2 * t)
        sx += (3 + depth * 11) * (ripple + 0.30 * cross)
        sy += (1.0 + 1.9 * depth) * cross
        sheen = 0.47 + 0.53 * (0.5 + 0.5 * ripple) ** 1.7
        self.glyph(sx, sy, glyph, 21, color, light * (0.55 - 0.15 * depth) * sheen)

    def launch(self, cue, t):
        span = cue.start - cue.launch
        fraction = (t - cue.launch) / span
        for s in range(15, -1, -1):
            trail = fraction - s * 0.037
            if trail < 0:
                continue
            x = cue.base + (cue.origin[0] - cue.base) * trail
            y = cue.water_y + (cue.origin[1] - cue.water_y) * (1 - (1 - trail) ** 1.35)
            x += math.sin(s * 1.87) * s * 0.39
            self.glyph(x, y, "*" if s == 0 else ".",
                       29 if s == 0 else 21, cue.accent, (1 - s / 16) ** 1.8)
            self.reflected_glyph(x, y, cue, t, ".", cue.accent, (1 - s / 16) ** 2)

    def burst(self, cue, sparks, t):
        elapsed = t - cue.start
        cx, cy = cue.origin
        hero = cue.scale > 1
        if elapsed < 0.22:
            power = (1 - elapsed / 0.22) ** 2
            for index in range(18):
                angle = index * TAU / 18
                radius = 7 + elapsed * 235
                x = cx + radius * math.cos(angle)
                y = cy + radius * math.sin(angle)
                self.glyph(x, y, "+" if index % 3 == 0 else ".", 29, cue.palette[2], power)
                self.reflected_glyph(x, y, cue, t, ":", cue.palette[2], power * 0.66)
            self.glyph(cx, cy, "*", 41 if hero else 29, cue.palette[2], power)

        for index, spark in enumerate(sparks):
            age = elapsed - spark.delay
            if not 0 <= age < spark.life:
                continue
            dx, dy, fade = motion(spark.vx, spark.vy, age, spark.life)
            x, y = cx + dx, cy + dy
            if not 14 < y < WATERLINE - 6:
                continue
            twinkle = 0.68 + 0.32 * math.sin(age * 19 + spark.phase) ** 2
            light = fade * twinkle * (1.06 if spark.glyph in ".:" else 1.46)
            if hero:
                light = light**0.85 * 1.24
            size = 41 if hero and index % 11 == 0 else 29 if index % 4 == 0 else 21
            self.glyph(x, y, spark.glyph, size, spark.color, light)
            if hero and index % 13 == 0:
                self.glyph(x, y, "+", 29, cue.palette[2], light * 0.36)
            self.reflected_glyph(x, y, cue, t, ":" if index % 5 == 0 else ".", spark.color, light)
            if hero or index % 4 < 2:
                for step in range(1, 5 if hero else 4):
                    lead = age - step * 0.078
                    if lead < 0:
                        break
                    tx, ty, _ = motion(spark.vx, spark.vy, lead, spark.life)
                    tail_y = cy + ty
                    if 14 < tail_y < WATERLINE - 6:
                        amount = light * (0.70 - step * 0.14)
                        tail_glyph = ":" if hero and index % 7 == 0 else "."
                        self.glyph(cx + tx, tail_y, tail_glyph, 21, spark.color, amount)
                        if index % 4 == 0:
                            self.reflected_glyph(cx + tx, tail_y, cue, t, ".", spark.color, amount)

    def render(self, frame_number):
        t = frame_number / FPS
        active = bisect_right(PANEL_SWITCHES, t)
        self.frame.blit(self.landscape, (0, 0))
        self.effects.fill((0, 0, 0))
        for current, sparks in zip(SHOTS, self.sparks):
            if current.launch <= t < current.start:
                self.launch(current, t)
            elif current.start <= t < current.start + 3.86:
                self.burst(current, sparks, t)
        start = (0, *PANEL_SWITCHES)[active]
        stop = (*PANEL_SWITCHES, DURATION)[active]
        return self.finish(self.panels[active], PANELS[active][1],
                           (t - start) / (stop - start))


if __name__ == "__main__":
    run_cli(Film, "after-the-spark.mp4", FIREWORKS_BGM, FIREWORKS_BGM_CREDIT)
