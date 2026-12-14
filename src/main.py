"""Mosaic Piano — a fullscreen generative piano made of tiny tiles.

Left or right click any tile to play a note.  Neighbouring tiles are spaced
around a pentatonic lattice, so small clusters always form consonant chords.
"""
from __future__ import annotations

import ctypes
import json
import math
import os
import random
import sys
import time
import traceback
from dataclasses import dataclass
from pathlib import Path

import pygame

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except Exception:  # pragma: no cover - only used if packaging is incomplete
    arabic_reshaper = None
    get_display = None


APP_NAME = "Mosaic Piano"
APP_ID = "MosaicPiano.1.0"
NOTE_COUNT = 25
DEGREE_MOD = 25

# A restful, dark mosaic.  Pitch class -> colour.
PITCH_COLORS = [
    (78, 220, 203),   # C — sea glass
    (108, 159, 255),  # D — periwinkle
    (182, 139, 255),  # E — amethyst
    (255, 132, 181),  # G — rose
    (255, 199, 112),  # A — amber
]
PITCH_CLASS_INDEX = {0: 0, 2: 1, 4: 2, 7: 3, 9: 4}
PITCH_CLASSES = (0, 2, 4, 7, 9)

IVORY = (244, 239, 228)
WARM_WHITE = (255, 250, 239)
GOLD = (229, 194, 122)
MUTED = (151, 157, 168)
DIM_TEXT = (111, 119, 132)
DARK = (5, 7, 11)
GROUT = (6, 8, 12)
PANEL = (10, 14, 21)
PANEL_EDGE = (39, 48, 62)

NOTES = []
for _octave in range(2, 7):
    for _pc in PITCH_CLASSES:
        NOTES.append({
            "pc": _pc,
            "octave": _octave,
            "midi": 12 * (_octave + 1) + _pc,
            "color_index": PITCH_CLASS_INDEX[_pc],
        })
assert len(NOTES) == NOTE_COUNT

# Diatonic notes missing from the pentatonic grid, pre-rendered from the
# neighbouring Salamander samples with a one-semitone shift.
EXTRA_NOTES = {
    65: ("f4.wav", "F4"),
    66: ("fsharp4.wav", "F#4"),
    68: ("gsharp4.wav", "G#4"),
    71: ("b4.wav", "B4"),
    75: ("dsharp5.wav", "D#5"),
    77: ("f5.wav", "F5"),
}

# Ten mainstream songs, 21 notes each (three phrases).  Letter-note
# transcriptions were taken from NoobNotes and La Touche Musicale, then
# transposed into the playable range.  Only short identifying excerpts are
# used, with no lyrics.
SONGS = [
    {
        "name": "Ed Sheeran — Shape of You",
        # Chorus, transposed down four semitones from C# minor.
        "steps": [
            (60,), (62,), (64,), (62,), (60,), (60,), (62,), (62,),
            (60,), (60,), (62,), (64,), (62,), (60,), (60,), (62,), (57,),
            (57,), (60,), (62,), (64,),
        ],
    },
    {
        "name": "Bob Marley — One Love",
        # "One love, one heart, let's get together..." transposed up two.
        "steps": [
            (76,), (76,), (74,), (74,), (76,), (77,),
            (77,), (76,), (74,), (72,), (74,), (72,),
            (76,), (74,), (72,),
            (76,), (79,), (79,), (76,), (79,), (81,),
        ],
    },
    {
        "name": "Dr. Dre — Still D.R.E.",
        # The right-hand piano motif, played one octave up.
        "steps": [
            (72,), (74,), (69,), (72,), (74,), (69,), (74,), (71,), (74,),
            (69,), (71,), (74,), (67,), (74,), (72,), (74,), (69,), (72,),
            (74,), (69,), (74,),
        ],
    },
    {
        "name": "The Weeknd — Blinding Lights",
        # Opening synth hook, transposed up two semitones.
        "steps": [
            (67,), (67,), (65,), (67,), (69,), (74,), (65,), (67,),
            (67,), (65,), (67,), (69,), (74,), (65,), (72,), (69,),
            (72,), (69,), (67,), (65,), (67,),
        ],
    },
    {
        "name": "Michael Jackson — Billie Jean",
        # Verse melody, transposed from F# minor to A minor.
        "steps": [
            (64,), (64,), (64,), (62,), (60,), (62,), (60,), (64,),
            (62,), (60,), (62,), (60,), (64,),
            (64,), (64,), (64,), (62,), (60,), (62,), (60,), (64,),
        ],
    },
    {
        "name": "a-ha — Take On Me",
        # Chorus, transposed down a major sixth.
        "steps": [
            (67,), (69,), (67,), (60,), (67,), (69,),
            (67,), (69,), (67,), (64,), (71,), (72,),
            (74,), (76,), (74,), (72,), (79,),
            (67,), (69,), (67,), (60,),
        ],
    },
    {
        "name": "Survivor — Eye of the Tiger",
        # Chorus, transposed up four semitones.
        "steps": [
            (69,), (71,), (72,), (72,), (72,), (72,), (71,),
            (69,), (67,), (67,), (69,), (71,), (69,),
            (69,), (71,), (72,), (72,), (72,), (72,), (71,), (69,),
        ],
    },
    {
        "name": "Toto — Africa",
        # "I bless the rains down in Africa", transposed up three.
        "steps": [
            (72,), (72,), (72,), (81,), (81,), (79,), (79,), (77,), (76,), (74,),
            (72,), (72,), (72,), (81,), (81,), (79,), (79,), (77,), (76,), (74,),
            (72,),
        ],
    },
    {
        "name": "Rick Astley — Never Gonna Give You Up",
        # Chorus, transposed down three semitones.
        "steps": [
            (65,), (67,), (69,), (67,), (74,), (74,), (72,),
            (65,), (67,), (69,), (67,), (72,), (72,), (69,), (69,), (67,),
            (65,), (67,), (69,), (67,), (74,),
        ],
    },
    {
        "name": "Nirvana — Smells Like Teen Spirit",
        # "With the lights out..." chorus, transposed up two.
        "steps": [
            (79,), (77,), (77,), (76,), (81,), (81,), (81,), (79,),
            (72,), (72,), (72,), (71,), (69,), (69,), (69,), (67,),
            (79,), (77,), (77,), (76,), (81,),
        ],
    },
]
SONG_PAUSE_SECONDS = 2.0
assert len(SONGS) == 10
assert all(len(song["steps"]) == 21 for song in SONGS)


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def mix(a, b, t: float):
    t = clamp(t, 0.0, 1.0)
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


def hash01(x: int, y: int) -> float:
    n = math.sin(x * 12.9898 + y * 78.233 + 0.371) * 43758.5453
    return n - math.floor(n)


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def set_app_user_model_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def find_font(*filenames: str) -> str | None:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    for filename in filenames:
        path = windir / "Fonts" / filename
        if path.exists():
            return str(path)
    for family in ("segoeui", "tahoma", "arial"):
        path = pygame.font.match_font(family)
        if path:
            return path
    return None


@dataclass
class Hit:
    cx: int
    cy: int
    degree: int
    started: float
    base_color: tuple[int, int, int]
    velocity: float


class MosaicPiano:
    def __init__(
        self,
        *,
        fullscreen: bool = True,
        size: tuple[int, int] | None = None,
        windowed_size: tuple[int, int] = (1280, 800),
        enable_audio: bool = True,
    ):
        enable_dpi_awareness()
        set_app_user_model_id()

        pygame.display.init()
        pygame.font.init()

        self.audio_ok = False
        self.muted = False
        self.channels: list[pygame.mixer.Channel] = []
        self.channel_stamp: list[float] = []
        self.channel_cursor = 0
        self.sounds: list[pygame.mixer.Sound] = []
        self.midi_sounds: dict[int, pygame.mixer.Sound] = {}

        if enable_audio:
            try:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
                pygame.mixer.set_num_channels(96)
                self.audio_ok = True
            except pygame.error as exc:
                print(f"Audio unavailable: {exc}", file=sys.stderr)

        self.fullscreen = bool(fullscreen)
        self.windowed_size = windowed_size
        self._requested_size = size
        self.desktop_w, self.desktop_h = pygame.display.get_desktop_sizes()[0]
        self._create_window()
        pygame.display.set_caption(APP_NAME)
        pygame.mouse.set_visible(False)

        icon_path = resource_root() / "assets" / "icon.png"
        if icon_path.exists():
            try:
                pygame.display.set_icon(pygame.image.load(str(icon_path)))
            except pygame.error:
                pass

        self.rng = random.Random(0xC0FFEE)
        self.song_mode = True
        self.song_index = self.rng.randrange(len(SONGS))
        self.song_step = 0
        self.last_song_click: float | None = None
        self.font_path_regular = find_font("segoeui.ttf", "tahoma.ttf", "arial.ttf")
        self.font_path_semibold = find_font("seguisb.ttf", "segoeui.ttf", "tahoma.ttf")
        self.font_path_bold = find_font("segoeuib.ttf", "segoeui.ttf", "tahoma.ttf")

        self.hits: list[Hit] = []
        self.recent_triggers: list[float] = []
        self.last_mouse_cell: tuple[int, int] | None = None
        self.last_drag_note = 0.0
        self.drag_active = False
        self.drag_origin = (0, 0)
        self.drag_pointer = (0, 0)
        self.drag_scale: list[int] = []
        self.drag_start = 0
        self.drag_index = 0
        self.drag_target = 0
        self.drag_anchor_root = 60
        self.help_visible = False
        self.help_opened_at = 0.0
        self.debug_hover_cell: tuple[int, int] | None = None
        self.intro_start = time.perf_counter()
        self.intro_fade_at = self.intro_start + 6.2
        self.intro_fade_duration = 1.0
        self.intro_done = False
        self.running = True

        self._load_sounds()
        self._build_scene()

    # ------------------------------------------------------------------ window
    def _create_window(self) -> None:
        if self._requested_size is not None:
            width, height = self._requested_size
            self.window_w, self.window_h = width, height
            self.screen = pygame.display.set_mode((width, height))
            self.fullscreen = False
            return

        if self.fullscreen:
            width, height = self.desktop_w, self.desktop_h
            self.screen = pygame.display.set_mode((width, height), pygame.FULLSCREEN)
            self.window_w, self.window_h = self.screen.get_size()
        else:
            width, height = self.windowed_size
            width = min(width, max(900, self.desktop_w - 120))
            height = min(height, max(620, self.desktop_h - 160))
            self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
            self.window_w, self.window_h = self.screen.get_size()

    def _toggle_fullscreen(self) -> None:
        if self._requested_size is not None:
            return
        if self.fullscreen:
            self.fullscreen = False
            width = min(1280, max(900, self.desktop_w - 160))
            height = min(800, max(620, self.desktop_h - 200))
            self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        else:
            self.fullscreen = True
            self.screen = pygame.display.set_mode((self.desktop_w, self.desktop_h), pygame.FULLSCREEN)
        self.window_w, self.window_h = self.screen.get_size()
        pygame.event.clear()
        pygame.mouse.set_visible(False)
        self.hits.clear()
        self._build_scene()

    def _on_resize(self, width: int, height: int) -> None:
        if self._requested_size is not None or self.fullscreen:
            return
        width = max(760, width)
        height = max(520, height)
        if (width, height) == (self.window_w, self.window_h):
            return
        self.window_w, self.window_h = width, height
        self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        self.hits.clear()
        self._build_scene()

    # ------------------------------------------------------------------- audio
    def _load_sounds(self) -> None:
        if not self.audio_ok:
            return
        notes_dir = resource_root() / "assets" / "notes"
        try:
            for degree in range(NOTE_COUNT):
                path = notes_dir / f"note_{degree:02d}.wav"
                sound = pygame.mixer.Sound(str(path))
                sound.set_volume(1.0)
                self.sounds.append(sound)
        except (pygame.error, FileNotFoundError) as exc:
            print(f"Could not load piano samples: {exc}", file=sys.stderr)
            self.sounds.clear()
            self.audio_ok = False
            return

        self.midi_sounds = {
            NOTES[degree]["midi"]: sound
            for degree, sound in enumerate(self.sounds)
        }
        extras_dir = resource_root() / "assets" / "extras"
        for midi, (filename, _name) in EXTRA_NOTES.items():
            try:
                self.midi_sounds[midi] = pygame.mixer.Sound(str(extras_dir / filename))
            except (pygame.error, FileNotFoundError) as exc:
                print(f"Could not load extra note {filename}: {exc}", file=sys.stderr)

        self.channels = [pygame.mixer.Channel(i) for i in range(pygame.mixer.get_num_channels())]
        self.channel_stamp = [0.0] * len(self.channels)

    def _choose_channel(self, now: float) -> pygame.mixer.Channel:
        count = len(self.channels)
        for step in range(count):
            index = (self.channel_cursor + step) % count
            channel = self.channels[index]
            if not channel.get_busy():
                self.channel_cursor = (index + 1) % count
                self.channel_stamp[index] = now
                return channel

        index = min(range(count), key=lambda i: self.channel_stamp[i])
        channel = self.channels[index]
        channel.stop()
        self.channel_stamp[index] = now
        self.channel_cursor = (index + 1) % count
        return channel

    def _play_note(self, degree: int, cx: int, velocity: float, now: float) -> None:
        self._play_midis((NOTES[degree]["midi"],), cx, velocity, now)

    def _play_midis(
        self, midis: tuple[int, ...], cx: int, velocity: float, now: float
    ) -> None:
        if not self.audio_ok or self.muted or not self.midi_sounds:
            return
        sounds = [self.midi_sounds[midi] for midi in midis if midi in self.midi_sounds]
        if not sounds:
            return

        self.recent_triggers = [t for t in self.recent_triggers if now - t < 0.30]
        density = len(self.recent_triggers)
        duck = 1.0 / math.sqrt(1.0 + 0.60 * max(0, density - 2))
        self.recent_triggers.append(now)

        midi = max(midis)
        # A gentle lift for the upper register; the recorded piano is naturally
        # quieter up there.  Never enough to close the gap completely.
        register_db = clamp((midi - 60) * 0.075, -1.0, 4.0)
        register_gain = 10.0 ** (register_db / 20.0)

        pan = ((cx + 0.5) / max(1, self.cols) * 2.0 - 1.0) * 0.72
        pan = clamp(pan + self.rng.uniform(-0.035, 0.035), -0.85, 0.85)
        chord_gain = 1.0 / math.sqrt(len(sounds))
        volume = clamp(0.40 * duck * register_gain * velocity * chord_gain, 0.035, 0.62)
        left = clamp(volume * (1.0 - pan), 0.0, 0.85)
        right = clamp(volume * (1.0 + pan), 0.0, 0.85)

        for sound in sounds:
            channel = self._choose_channel(now)
            channel.play(sound)
            channel.set_volume(left, right)

    def _degree_for_midi(self, midi: int) -> int:
        return min(range(NOTE_COUNT), key=lambda d: abs(NOTES[d]["midi"] - midi))

    def _next_song(self) -> None:
        choices = [i for i in range(len(SONGS)) if i != self.song_index]
        self.song_index = self.rng.choice(choices)
        self.song_step = 0
        self.last_song_click = None

    def _update_song_switch(self, now: float) -> None:
        if not self.song_mode or self.last_song_click is None:
            return
        if now - self.last_song_click >= SONG_PAUSE_SECONDS:
            self._next_song()

    # ------------------------------------------------------------------- scene
    def _font(self, size: float, weight: str = "regular") -> pygame.font.Font:
        height = max(10, int(round(size)))
        path = {
            "regular": self.font_path_regular,
            "semibold": self.font_path_semibold,
            "bold": self.font_path_bold,
        }.get(weight, self.font_path_regular)
        return pygame.font.Font(path, height) if path else pygame.font.Font(None, height)

    def _ar(self, text: str) -> str:
        if arabic_reshaper is not None and get_display is not None:
            try:
                return get_display(arabic_reshaper.reshape(text))
            except Exception:
                return text
        return text

    def _build_scene(self) -> None:
        self.w, self.h = self.screen.get_size()
        self.scale = clamp(self.h / 1440.0, 0.52, 2.2)
        # A square grid that fills the whole screen: 9 rows, with the number of
        # columns following the display aspect ratio (16 columns on 16:9).
        self.rows = 9
        self.cols = max(8, int(round(self.w / self.h * self.rows)))
        self.stride = max(8, min(self.w // self.cols, self.h // self.rows))
        gap = max(2, int(round(self.stride * 0.055)))
        self.tile = max(6, self.stride - gap)
        self.offset_x = (self.w - self.cols * self.stride) // 2
        self.offset_y = (self.h - self.rows * self.stride) // 2

        self.fonts = {
            "eyebrow": self._font(15 * self.scale, "semibold"),
            "title": self._font(106 * self.scale, "semibold"),
            "subtitle": self._font(27 * self.scale),
            "hint": self._font(24 * self.scale, "semibold"),
            "small": self._font(18 * self.scale),
            "tiny": self._font(15.5 * self.scale),
            "help_title": self._font(45 * self.scale, "semibold"),
            "help_body": self._font(22 * self.scale),
            "help_small": self._font(16 * self.scale),
            "help_credit": self._font(13 * self.scale),
            "pill": self._font(15 * self.scale, "semibold"),
        }

        self.lit_colors = []
        for note in NOTES:
            base = PITCH_COLORS[note["color_index"]]
            octave_lift = (note["octave"] - 2) / 4.0
            self.lit_colors.append(mix(base, (255, 252, 244), 0.06 + 0.12 * octave_lift))

        self._build_background()
        self._build_glows()
        self._build_intro()
        self._build_help()
        self._build_mute_pill()
        self.dim_surface = pygame.Surface((self.w, self.h))
        self.dim_surface.fill((2, 3, 6))

        self.panel_rect = pygame.Rect(0, 0, 0, 0)
        if self.help_surface is not None:
            self.panel_rect = self.help_surface.get_rect(center=(self.w // 2, self.h // 2))

        # Any cached hover cell is invalid after regeneration.
        self.last_mouse_cell = None
        self._end_drag()

    # --------------------------------------------------------------- background
    def _tile_color(self, cx: int, cy: int, degree: int | None = None) -> tuple[int, int, int]:
        if degree is None:
            degree = (2 * cx + 3 * cy) % DEGREE_MOD
        note = NOTES[degree]
        hue = PITCH_COLORS[note["color_index"]]
        value = 0.310 + (note["octave"] - 2) * 0.021
        value += 0.035 * math.sin(cx * 0.075 + cy * 0.037)
        value += 0.017 * math.sin(cx * 0.021 - cy * 0.083)
        value += (hash01(cx, cy) - 0.5) * 0.018
        color = mix((7, 9, 13), hue, clamp(value, 0.10, 0.51))
        shade = (cy / max(1, self.rows - 1)) ** 1.15
        return mix(color, (3, 4, 6), 0.34 * shade)

    def _build_background(self) -> None:
        bg = pygame.Surface((self.w, self.h))
        bg.fill(DARK)
        tile = self.tile
        stride = self.stride
        ox, oy = self.offset_x, self.offset_y
        cols, rows = self.cols, self.rows

        for cy in range(rows):
            py = oy + cy * stride
            for cx in range(cols):
                degree = (2 * cx + 3 * cy) % DEGREE_MOD
                color = self._tile_color(cx, cy, degree)
                pygame.draw.rect(bg, color, (ox + cx * stride, py, tile, tile))

        # A soft, irregular overhead sheen gives the flat grid some depth.
        sw, sh = 200, 120
        sheen = pygame.Surface((sw, sh))
        sheen.fill((0, 0, 0))
        for y in range(sh):
            ny = y / (sh - 1)
            for x in range(sw):
                nx = x / (sw - 1)
                glow = math.exp(-(((nx - 0.30) / 0.48) ** 2 + ((ny - 0.16) / 0.58) ** 2) * 2.2)
                value = int(16 * glow)
                sheen.set_at((x, y), (value, value, value))
        bg.blit(pygame.transform.smoothscale(sheen, (self.w, self.h)), (0, 0),
                special_flags=pygame.BLEND_RGB_ADD)

        # Soft vignette.
        vw, vh = 192, 108
        vignette = pygame.Surface((vw, vh), pygame.SRCALPHA)
        for y in range(vh):
            ny = (y / (vh - 1) - 0.5) * 2.0
            for x in range(vw):
                nx = (x / (vw - 1) - 0.5) * 2.0
                d = min(1.0, math.hypot(nx, ny) / 1.20)
                vignette.set_at((x, y), (0, 0, 0, int((d ** 2.4) * 128)))
        bg.blit(pygame.transform.smoothscale(vignette, (self.w, self.h)), (0, 0))

        self.bg = bg

    # -------------------------------------------------------------------- glows
    def _build_glows(self) -> None:
        alpha_steps = 16
        size_steps = 6
        self.glow_alpha_steps = alpha_steps
        base = pygame.Surface((160, 160))
        glows: dict[int, list[list[pygame.Surface]]] = {}

        for color_index, color in enumerate(PITCH_COLORS):
            base.fill((0, 0, 0))
            center = 80
            for radius in range(center, 0, -1):
                t = 1.0 - radius / center
                intensity = 0.70 * max(0.0, t ** 0.92)
                rgb = (
                    int(color[0] * intensity),
                    int(color[1] * intensity),
                    int(color[2] * intensity),
                )
                pygame.draw.circle(base, rgb, (center, center), radius)

            variants: list[list[pygame.Surface]] = []
            for size_index in range(size_steps):
                diameter = max(48, int(round(self.tile * (2.0 + size_index * 0.75))))
                scaled = pygame.transform.smoothscale(base, (diameter, diameter))
                levels: list[pygame.Surface] = []
                for alpha_index in range(alpha_steps):
                    strength = (alpha_index + 1) / alpha_steps
                    level = scaled.copy()
                    level.fill(
                        (int(255 * strength), int(255 * strength), int(255 * strength)),
                        special_flags=pygame.BLEND_RGB_MULT,
                    )
                    levels.append(level)
                variants.append(levels)
            glows[color_index] = variants

        self.glows = glows

    # --------------------------------------------------------------------- intro
    def _build_intro(self) -> None:
        s = self.scale
        width = min(int(self.w * 0.90), int(1360 * s))
        content = pygame.Surface((width, int(560 * s)), pygame.SRCALPHA)
        content.fill((0, 0, 0, 0))
        cx = width // 2
        y = 0

        eyebrow = self.fonts["eyebrow"].render("M O S A I C   P I A N O", True, GOLD)
        content.blit(eyebrow, (cx - eyebrow.get_width() // 2, y))
        y += eyebrow.get_height() + int(6 * s)

        title_text = self._ar("موزاييك")
        title_shadow = self.fonts["title"].render(title_text, True, (3, 5, 8))
        title = self.fonts["title"].render(title_text, True, IVORY)
        title_x = cx - title.get_width() // 2
        content.blit(title_shadow, (title_x, y + int(3 * s)))
        content.blit(title, (title_x, y))
        y += title.get_height() + int(4 * s)

        # Thin ornamental divider.
        line_gap = int(15 * s)
        line_w = int(105 * s)
        line_y = y + int(8 * s)
        pygame.draw.line(content, (229, 194, 122, 65),
                         (cx - line_gap - line_w, line_y), (cx - line_gap, line_y))
        pygame.draw.line(content, (229, 194, 122, 65),
                         (cx + line_gap, line_y), (cx + line_gap + line_w, line_y))
        diamond = int(3 * s)
        pygame.draw.polygon(content, (229, 194, 122, 105), [
            (cx, line_y - diamond), (cx + diamond, line_y),
            (cx, line_y + diamond), (cx - diamond, line_y),
        ])
        y = line_y + int(15 * s)

        subtitle = self.fonts["subtitle"].render(self._ar("بيانو حيّ يملأ الشاشة"), True, (176, 181, 190))
        content.blit(subtitle, (cx - subtitle.get_width() // 2, y))
        y += subtitle.get_height() + int(36 * s)

        # Main invitation in a quiet outlined pill.
        hint = self.fonts["hint"].render(self._ar("انقر أي مربّع — أي زر بالفأرة"), True, WARM_WHITE)
        pill_w = hint.get_width() + int(66 * s)
        pill_h = hint.get_height() + int(24 * s)
        pill = pygame.Rect(cx - pill_w // 2, y, pill_w, pill_h)
        pygame.draw.rect(content, (9, 13, 20, 155), pill, border_radius=int(12 * s))
        pygame.draw.rect(content, (229, 194, 122, 55), pill, 1, border_radius=int(12 * s))
        content.blit(hint, (pill.centerx - hint.get_width() // 2,
                            pill.centery - hint.get_height() // 2))
        y = pill.bottom + int(18 * s)

        hint2 = self.fonts["small"].render(
            self._ar("عشر أغنيات معروفة — توقّف ثانيتين لأغنية أخرى"),
            True, (205, 194, 169)
        )
        content.blit(hint2, (cx - hint2.get_width() // 2, y))
        y += hint2.get_height() + int(44 * s)

        controls_text = self._ar("F11 نافذة / ملء الشاشة    ·    ALT+F4 خروج")
        controls = self.fonts["tiny"].render(controls_text, True, (151, 157, 167))
        content.blit(controls, (cx - controls.get_width() // 2, y))
        y += controls.get_height() + int(10 * s)

        self.intro_surface = content.subsurface((0, 0, width, min(content.get_height(), y))).copy()
        self.intro_pos = (self.w // 2 - width // 2,
                          int(self.h * 0.465) - self.intro_surface.get_height() // 2)

    # ---------------------------------------------------------------------- help
    def _blit_centered(self, surface: pygame.Surface, text: str, font: pygame.font.Font,
                       color, y: int, width: int) -> int:
        rendered = font.render(text, True, color)
        surface.blit(rendered, (width // 2 - rendered.get_width() // 2, y))
        return rendered.get_height()

    def _build_help(self) -> None:
        s = self.scale
        width = min(int(self.w * 0.82), int(830 * s))
        pad = int(43 * s)
        scratch = pygame.Surface((width, int(900 * s)), pygame.SRCALPHA)
        scratch.fill((0, 0, 0, 0))
        y = pad

        title = self.fonts["help_title"].render(self._ar("كيف تصنع موسيقاك؟"), True, IVORY)
        scratch.blit(title, (width // 2 - title.get_width() // 2, y))
        y += title.get_height() + int(6 * s)

        sub = self.fonts["help_small"].render(
            self._ar("لا ترتيب ولا تسلسل — فقط أنت والمربّعات"), True, MUTED
        )
        scratch.blit(sub, (width // 2 - sub.get_width() // 2, y))
        y += sub.get_height() + int(27 * s)

        bullets = [
            "كل نقرة تعزف الحرف التالي من أغنية معروفة",
            "اسحب بعد النقرة لتعزف آرپيجيو متناغمًا معها",
            "توقّف ثانيتين ثم انقر لتبدأ أغنية أخرى",
            "اضغط S للعودة إلى وضع الموزاييك الحر",
        ]
        bullet_colors = [PITCH_COLORS[0], PITCH_COLORS[1], PITCH_COLORS[2], PITCH_COLORS[4]]
        text_font = self.fonts["help_body"]
        for i, line in enumerate(bullets):
            rendered = text_font.render(self._ar(line), True, (222, 219, 210))
            row_h = rendered.get_height()
            marker = int(7 * s)
            dot_x = width - pad - marker
            dot_y = y + row_h // 2 - marker // 2
            pygame.draw.rect(scratch, bullet_colors[i], (dot_x, dot_y, marker, marker),
                             border_radius=1)
            text_x = dot_x - int(18 * s) - rendered.get_width()
            scratch.blit(rendered, (text_x, y))
            y += row_h + int(17 * s)

        y += int(7 * s)
        pygame.draw.line(scratch, (39, 48, 62), (pad, y), (width - pad, y), 1)
        y += int(20 * s)

        controls = self._ar("M كتم   ·   F11 نافذة / ملء الشاشة   ·   ALT+F4 خروج")
        ctrl = self.fonts["help_small"].render(controls, True, (188, 190, 195))
        scratch.blit(ctrl, (width // 2 - ctrl.get_width() // 2, y))
        y += ctrl.get_height() + int(13 * s)

        credit = self.fonts["help_credit"].render(
            "Piano: Salamander Grand Piano — Alexander Holm · CC BY 3.0 · adapted",
            True, (112, 121, 136)
        )
        scratch.blit(credit, (width // 2 - credit.get_width() // 2, y))
        y += credit.get_height() + int(17 * s)

        close = self.fonts["help_small"].render(
            self._ar("انقر في أي مكان للعودة إلى العزف"), True, GOLD
        )
        scratch.blit(close, (width // 2 - close.get_width() // 2, y))
        y += close.get_height() + pad

        used_height = min(scratch.get_height(), int(y))
        panel = pygame.Surface((width, used_height), pygame.SRCALPHA)
        body = pygame.Rect(0, 0, width, used_height)
        pygame.draw.rect(panel, (9, 13, 20, 247), body, border_radius=int(18 * s))
        pygame.draw.rect(panel, (49, 59, 75, 255), body, 1, border_radius=int(18 * s))

        # Gold accent at the top edge.
        accent = pygame.Rect(width // 2 - int(57 * s), 0, int(114 * s), max(2, int(2 * s)))
        pygame.draw.rect(panel, (229, 194, 122, 185), accent, border_radius=2)
        panel.blit(scratch, (0, 0))

        self.help_surface = panel
        self.help_pos = (self.w // 2 - width // 2, self.h // 2 - used_height // 2)

    def _build_mute_pill(self) -> None:
        s = self.scale
        label = self.fonts["pill"].render(self._ar("صامت · M"), True, GOLD)
        w = label.get_width() + int(28 * s)
        h = label.get_height() + int(14 * s)
        pill = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(pill, (10, 14, 21, 225), (0, 0, w, h), border_radius=h // 2)
        pygame.draw.rect(pill, (75, 66, 47, 200), (0, 0, w, h), 1, border_radius=h // 2)
        pill.blit(label, ((w - label.get_width()) // 2, (h - label.get_height()) // 2))
        self.mute_pill = pill
        self.mute_pos = (self.w - w - int(22 * s), int(20 * s))

    # ----------------------------------------------------------------- controls
    def _dismiss_intro(self, fast: bool = True) -> None:
        now = time.perf_counter()
        if fast:
            self.intro_fade_at = min(self.intro_fade_at, now + 0.05)
            self.intro_fade_duration = 0.45
        else:
            self.intro_fade_at = min(self.intro_fade_at, now)

    def _intro_alpha(self, now: float) -> float:
        remaining = self.intro_fade_at + self.intro_fade_duration - now
        if remaining <= 0:
            self.intro_done = True
            return 0.0
        if now <= self.intro_fade_at:
            return 1.0
        return clamp(remaining / self.intro_fade_duration, 0.0, 1.0)

    def _cell_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        mx, my = pos
        cx = (mx - self.offset_x) // self.stride
        cy = (my - self.offset_y) // self.stride
        if 0 <= cx < self.cols and 0 <= cy < self.rows:
            return int(cx), int(cy)
        return None

    def trigger(
        self,
        cx: int,
        cy: int,
        velocity: float,
        now: float | None = None,
        midis: tuple[int, ...] | None = None,
    ) -> tuple[int, ...] | None:
        if now is None:
            now = time.perf_counter()
        if not (0 <= cx < self.cols and 0 <= cy < self.rows):
            return None
        if midis is None:
            degree = (2 * cx + 3 * cy) % DEGREE_MOD
            midis = (NOTES[degree]["midi"],)
        else:
            degree = self._degree_for_midi(max(midis))
        px = self.offset_x + cx * self.stride + self.tile // 2
        py = self.offset_y + cy * self.stride + self.tile // 2
        try:
            base_color = tuple(self.bg.get_at((px, py))[:3])
        except Exception:
            base_color = self._tile_color(cx, cy, degree)
        self.hits.append(Hit(cx, cy, degree, now, base_color, velocity))
        if len(self.hits) > 500:
            del self.hits[: len(self.hits) - 500]
        self._play_midis(midis, cx, velocity, now)
        return midis

    def trigger_song(
        self, cx: int, cy: int, velocity: float, now: float
    ) -> tuple[int, ...] | None:
        if not self.song_mode:
            return self.trigger(cx, cy, velocity, now)
        song = SONGS[self.song_index]
        steps = song["steps"]
        midis = steps[self.song_step % len(steps)]
        self.song_step = (self.song_step + 1) % len(steps)
        self.last_song_click = now
        self.trigger(cx, cy, velocity, now, midis=midis)
        return midis

    # ---------------------------------------------------------- harmonic drag
    def _begin_drag(
        self, pos: tuple[int, int], midis: tuple[int, ...], now: float
    ) -> None:
        """Anchor a glissando to the note that was just struck.

        Every dragged note is picked from the set of pitches that is consonant
        with the anchor, so the fast run never clashes with the first note.
        """
        root = min(midis)
        intervals = {(midi - root) % 12 for midi in midis}
        if len(midis) >= 3 and 3 in intervals and 4 not in intervals:
            safe = {0, 2, 3, 5, 7, 9, 10}       # minor-flavoured
        else:
            safe = {0, 2, 4, 5, 7, 9, 10}       # major-flavoured
        available = sorted(self.midi_sounds) or [root]
        tones = [midi for midi in available if (midi - root) % 12 in safe]
        if not tones:
            tones = available
        start = min(range(len(tones)), key=lambda i: abs(tones[i] - root))

        self.drag_active = True
        self.drag_origin = pos
        self.drag_pointer = pos
        self.drag_anchor_root = root
        self.drag_scale = tones
        self.drag_start = start
        self.drag_index = 0
        self.drag_target = 0
        self.drag_last_note = now
        self.last_song_click = now

    def _end_drag(self) -> None:
        self.drag_active = False
        self.drag_target = 0
        self.drag_index = 0

    def _drag_midi(self, index: int) -> int:
        count = len(self.drag_scale)
        if count == 0:
            return self.drag_anchor_root
        span = count - 1
        if span <= 0:
            return self.drag_scale[0]
        position = (self.drag_start + index) % (2 * span)
        if position > span:
            position = 2 * span - position
        return self.drag_scale[position]

    def _update_drag(self, now: float) -> None:
        if not self.drag_active or self.drag_index == self.drag_target:
            return
        if now - self.drag_last_note < 0.020:
            return

        lag = self.drag_target - self.drag_index
        steps = 1 if abs(lag) < 6 else 2
        direction = 1 if lag > 0 else -1
        origin_x, origin_y = self.drag_origin
        pointer_x, pointer_y = self.drag_pointer
        target = self.drag_target

        for _ in range(steps):
            if self.drag_index == target:
                break
            self.drag_index += direction
            fraction = self.drag_index / target if target else 1.0
            x = origin_x + (pointer_x - origin_x) * fraction
            y = origin_y + (pointer_y - origin_y) * fraction
            cell = self._cell_at((int(x), int(y)))
            if cell is None:
                cell = self.last_mouse_cell or self._cell_at(self.drag_origin)
            if cell is None:
                break
            self.trigger(
                cell[0], cell[1], self.rng.uniform(0.66, 0.82), now,
                midis=(self._drag_midi(self.drag_index),),
            )
            if self.song_mode:
                self.last_song_click = now
        self.drag_last_note = now

    def _handle_mouse_down(self, event: pygame.event.Event, now: float) -> None:
        if self.help_visible:
            self.help_visible = False
            return
        if not self.intro_done:
            self._dismiss_intro(fast=True)
        cell = self._cell_at(event.pos)
        self.last_mouse_cell = cell
        if cell is not None:
            midis = self.trigger_song(*cell, self.rng.uniform(0.88, 1.0), now)
            if midis:
                self._begin_drag(event.pos, midis, now)

    def _handle_mouse_motion(self, pos: tuple[int, int], pressed: bool, now: float) -> None:
        if self.help_visible or not pressed:
            self._end_drag()
            self.last_mouse_cell = None
            return
        self.last_mouse_cell = self._cell_at(pos)
        if not self.drag_active:
            return
        self.drag_pointer = pos
        px_per_note = max(16.0, self.stride * 0.20)
        units = (self.drag_origin[0] - pos[0]) / px_per_note
        self.drag_target = int(units)

    # ----------------------------------------------------------------- drawing
    def _draw_hits(self, now: float) -> None:
        alive: list[Hit] = []
        for hit in self.hits:
            age = now - hit.started
            if age < 4.35:
                alive.append(hit)
        self.hits = alive

        # Soft bloom first, crisp lit tiles above it.
        for hit in self.hits:
            age = now - hit.started
            if age > 1.55:
                continue
            p = clamp(age / 1.40, 0.0, 1.0)
            note = NOTES[hit.degree]
            strength = (0.76 + note["octave"] * 0.035) * hit.velocity
            fade = (1.0 - p) ** 0.85
            alpha_index = int(round(fade * (self.glow_alpha_steps - 1) * strength))
            alpha_index = max(0, min(self.glow_alpha_steps - 1, alpha_index))
            if fade <= 0.02:
                continue
            size_index = min(5, int(p * 6))
            glow = self.glows[note["color_index"]][size_index][alpha_index]
            gx = self.offset_x + hit.cx * self.stride + self.tile // 2 - glow.get_width() // 2
            gy = self.offset_y + hit.cy * self.stride + self.tile // 2 - glow.get_height() // 2
            self.screen.blit(glow, (gx, gy), special_flags=pygame.BLEND_RGB_ADD)

        # Each struck tile keeps a slowly cooling ember, roughly for the
        # lifetime of the piano note, building a visual score as you play.
        for hit in self.hits:
            age = now - hit.started
            p = clamp(age / 4.10, 0.0, 1.0)
            lit = self.lit_colors[hit.degree]
            if age < 0.09:
                lit = mix(lit, (255, 255, 255), 0.55 * (1.0 - age / 0.09))
            color = mix(lit, hit.base_color, p ** 0.82)
            x = self.offset_x + hit.cx * self.stride
            y = self.offset_y + hit.cy * self.stride
            pygame.draw.rect(self.screen, color, (x, y, self.tile, self.tile))
            if age < 0.075:
                pygame.draw.rect(self.screen, (255, 253, 247),
                                 (x, y, self.tile, self.tile), 1)

        # A thin square ripple travels out from every strike.  It is drawn
        # without per-pixel alpha, so it fades by blending back into the grout.
        thickness = max(1, int(round(self.scale)))
        for hit in self.hits:
            age = now - hit.started
            if age > 0.90:
                continue
            p = clamp(age / 0.90, 0.0, 1.0)
            grow = 1.1 + 3.6 * (p ** 0.72)
            side = max(self.tile + 2, int(round(self.stride * grow)))
            cx = self.offset_x + hit.cx * self.stride + self.tile // 2
            cy = self.offset_y + hit.cy * self.stride + self.tile // 2
            fade = (1.0 - p) ** 1.55
            ring_color = mix((9, 13, 18), self.lit_colors[hit.degree], 0.68 * fade)
            pygame.draw.rect(
                self.screen,
                ring_color,
                (cx - side // 2, cy - side // 2, side, side),
                thickness,
            )

    def _draw_hover(self) -> None:
        if self.help_visible:
            return
        cell = self.debug_hover_cell or self._cell_at(pygame.mouse.get_pos())
        if cell is None:
            return
        cx, cy = cell
        degree = (2 * cx + 3 * cy) % DEGREE_MOD
        tx = self.offset_x + cx * self.stride
        ty = self.offset_y + cy * self.stride
        base = self._tile_color(cx, cy, degree)
        highlight = mix(base, self.lit_colors[degree], 0.24)
        pygame.draw.rect(self.screen, highlight, (tx, ty, self.tile, self.tile))
        x = tx - 1
        y = ty - 1
        size = self.tile + 2
        pygame.draw.rect(self.screen, (243, 240, 231), (x, y, size, size), 1)
        pygame.draw.rect(self.screen, (66, 70, 78),
                         (x - 1, y - 1, size + 2, size + 2), 1)

    def _draw_cursor(self) -> None:
        if not self.help_visible:
            return
        mx, my = pygame.mouse.get_pos()
        radius = max(3, int(round(5 * self.scale)))
        pygame.draw.circle(self.screen, (245, 241, 231), (mx, my), radius, 1)
        pygame.draw.circle(self.screen, (245, 241, 231), (mx, my), 1)

    def _draw_intro(self, now: float) -> None:
        if self.intro_done:
            return
        alpha = self._intro_alpha(now)
        if alpha <= 0.0:
            return
        self.dim_surface.set_alpha(int(112 * alpha))
        self.screen.blit(self.dim_surface, (0, 0))
        self.intro_surface.set_alpha(int(255 * alpha))
        self.screen.blit(self.intro_surface, self.intro_pos)

    def _draw_help(self, now: float) -> None:
        if not self.help_visible:
            return
        elapsed = now - self.help_opened_at
        alpha = clamp(elapsed / 0.13, 0.0, 1.0)
        self.dim_surface.set_alpha(int(168 * alpha))
        self.screen.blit(self.dim_surface, (0, 0))
        self.help_surface.set_alpha(int(255 * alpha))
        self.screen.blit(self.help_surface, self.help_pos)

    def _draw_chrome(self, now: float) -> None:
        if self.muted:
            self.screen.blit(self.mute_pill, self.mute_pos)

    def draw(self, now: float | None = None) -> None:
        if now is None:
            now = time.perf_counter()
        self.screen.blit(self.bg, (0, 0))
        self._draw_hits(now)
        self._draw_hover()
        self._draw_intro(now)
        self._draw_chrome(now)
        self._draw_help(now)
        self._draw_cursor()

    # -------------------------------------------------------------------- loop
    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            now = time.perf_counter()
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        # Escape may dismiss the help card, but it never quits.
                        # The game closes only with Alt+F4 (or the system close
                        # request when running in a window).
                        if self.help_visible:
                            self.help_visible = False
                    elif event.key in (pygame.K_h, pygame.K_F1):
                        if self.help_visible:
                            self.help_visible = False
                        else:
                            self.help_visible = True
                            self.help_opened_at = now
                            self._dismiss_intro(fast=True)
                            self._end_drag()
                    elif event.key == pygame.K_m:
                        self.muted = not self.muted
                    elif event.key == pygame.K_s:
                        self.song_mode = not self.song_mode
                        self.song_step = 0
                        self.last_song_click = None
                        self._end_drag()
                    elif event.key == pygame.K_F11:
                        self._toggle_fullscreen()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                    if event.button == 3:
                        # Right click plays exactly like left click.
                        pass
                    self._handle_mouse_down(event, now)
                elif event.type == pygame.MOUSEBUTTONUP and event.button in (1, 3):
                    self._end_drag()
                    self.last_mouse_cell = None
                elif event.type == pygame.MOUSEMOTION:
                    pressed = bool(event.buttons[0] or event.buttons[2])
                    self._handle_mouse_motion(event.pos, pressed, now)
                elif event.type == pygame.VIDEORESIZE:
                    self._on_resize(event.w, event.h)

            if not self.running:
                break

            self._update_drag(now)
            self._update_song_switch(now)

            # While a button is held, catch motion even if the pointer leaves
            # and re-enters the window.
            if not self.help_visible:
                pressed = pygame.mouse.get_pressed(3)
                if pressed[0] or pressed[2]:
                    self._handle_mouse_motion(pygame.mouse.get_pos(), True, now)
                else:
                    self._end_drag()
                    self.last_mouse_cell = None

            self.draw(now)
            pygame.display.flip()
            clock.tick(60)

        pygame.mouse.set_visible(True)
        pygame.quit()

    # --------------------------------------------------------------- dev tools
    def debug_screenshot(self, out_dir: str | Path) -> None:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        now = time.perf_counter()

        # Opening frame.
        self.intro_start = now - 1.0
        self.intro_fade_at = now + 100.0
        self.draw(now)
        pygame.image.save(self.screen, str(out / "01_intro.png"))

        # Playable frame with a few deliberately placed chord clusters, each
        # caught at a different point in its bloom.
        self.intro_done = True
        self.hits.clear()
        clusters = [
            (self.cols // 5, self.rows // 3, [0.02, 0.10, 0.22, 0.62]),
            (self.cols // 2, self.rows // 2, [0.55, 0.68, 0.82, 1.10]),
            (self.cols * 4 // 5, self.rows * 2 // 3, [0.00, 0.04, 0.08, 0.30]),
        ]
        for base_cx, base_cy, ages in clusters:
            for (dx, dy), age in zip(((0, 0), (1, 0), (0, 1), (1, 1)), ages):
                cx = min(self.cols - 1, base_cx + dx)
                cy = min(self.rows - 1, base_cy + dy)
                self.trigger(cx, cy, 0.92, now - age)
        self.debug_hover_cell = (self.cols // 2 + 4, self.rows // 2 - 2)
        self.draw(now)
        pygame.image.save(self.screen, str(out / "02_play.png"))

        # Help overlay.
        self.debug_hover_cell = None
        self.help_visible = True
        self.help_opened_at = now - 1.0
        self.draw(now)
        pygame.image.save(self.screen, str(out / "03_help.png"))

    def debug_selftest(self, out_path: str | Path) -> bool:
        """Verify packaged assets, Arabic shaping, and the audio pipeline."""
        out = Path(out_path)
        root = resource_root()
        notes_dir = root / "assets" / "notes"
        extras_dir = root / "assets" / "extras"
        missing_song_notes = sorted({
            midi
            for song in SONGS
            for step in song["steps"]
            for midi in step
            if midi not in self.midi_sounds
        })
        shape_sample = self._ar("مساعدة")
        result = {
            "app": APP_NAME,
            "version": "1.0.0",
            "frozen": bool(getattr(sys, "frozen", False)),
            "python": sys.version.split()[0],
            "pygame": pygame.version.ver,
            "sdl": ".".join(str(part) for part in pygame.get_sdl_version()),
            "resource_root": str(root),
            "window": [self.w, self.h],
            "tile_px": [self.tile, self.stride],
            "grid": [self.cols, self.rows],
            "tiles": self.cols * self.rows,
            "icon_exists": (root / "assets" / "icon.png").exists(),
            "notes_json_exists": (notes_dir / "notes.json").exists(),
            "note_files": len(list(notes_dir.glob("note_*.wav"))),
            "extra_files": len(list(extras_dir.glob("*.wav"))),
            "extra_sound_count": sum(
                1 for midi in EXTRA_NOTES if midi in self.midi_sounds
            ),
            "arabic_shaping": shape_sample != "مساعدة",
            "audio_ok": self.audio_ok,
            "sound_count": len(self.sounds),
            "mixer_channels": pygame.mixer.get_num_channels() if self.audio_ok else 0,
            "songs": len(SONGS),
            "song_steps": [len(song["steps"]) for song in SONGS],
            "missing_song_notes": missing_song_notes,
        }

        if self.audio_ok and self.sounds:
            started = time.perf_counter()
            base_cx = self.cols // 2
            base_cy = self.rows // 2
            for index, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
                self.trigger(base_cx + dx, base_cy + dy, 0.9, started + index * 0.005)
            time.sleep(0.25)
            result["busy_channels_after_chord"] = sum(
                1 for channel in self.channels if channel.get_busy()
            )
            result["audio_latency_sec"] = round(time.perf_counter() - started, 3)

        result["ok"] = bool(
            result["icon_exists"]
            and result["notes_json_exists"]
            and result["note_files"] == NOTE_COUNT
            and result["arabic_shaping"]
            and result["audio_ok"]
            and result["sound_count"] == NOTE_COUNT
            and result["tiles"] >= 100
            and result["extra_files"] == len(EXTRA_NOTES)
            and result["extra_sound_count"] == len(EXTRA_NOTES)
            and not result["missing_song_notes"]
        )

        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result["ok"]


def _fatal_message(text: str) -> None:
    try:
        ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, 0x10)
    except Exception:
        print(text, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    screenshot_dir = None
    selftest_path = None
    size = None

    if "--selftest" in argv:
        index = argv.index("--selftest")
        selftest_path = argv[index + 1] if index + 1 < len(argv) else "selftest.json"
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        if "--dummy-audio" in argv:
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        size = (1280, 800)
    elif "--screenshot" in argv:
        index = argv.index("--screenshot")
        screenshot_dir = argv[index + 1] if index + 1 < len(argv) else "screenshots"
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        size = (1920, 1080)
        if "--size" in argv:
            j = argv.index("--size")
            if j + 1 < len(argv):
                try:
                    width, height = argv[j + 1].lower().split("x")
                    size = (int(width), int(height))
                except ValueError:
                    pass

    windowed = "--windowed" in argv

    try:
        game = MosaicPiano(
            fullscreen=not windowed and screenshot_dir is None and selftest_path is None,
            size=size,
            enable_audio=screenshot_dir is None,
        )
    except Exception as exc:
        if selftest_path is not None:
            try:
                out = Path(selftest_path)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps({
                    "ok": False,
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(),
                }, ensure_ascii=False, indent=2), encoding="utf-8")
            except OSError:
                pass
            return 2
        _fatal_message(f"تعذّر تشغيل اللعبة:\n\n{exc}")
        return 1

    if selftest_path is not None:
        ok = game.debug_selftest(selftest_path)
        pygame.quit()
        return 0 if ok else 2

    if screenshot_dir is not None:
        game.debug_screenshot(screenshot_dir)
        pygame.quit()
        return 0

    try:
        game.run()
    except Exception as exc:
        _fatal_message(f"حدث خطأ غير متوقع:\n\n{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
