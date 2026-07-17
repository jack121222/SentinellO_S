"""SentinelOS — Boot Splash (showcase edition).

Phases:
  0  BIOS header fades in                    (~0.0 – 1.2 s)
  1  Hardware detect lines stream in         (~1.2 – 3.2 s)
  2  Kernel log typewriter + overlap         (~3.2 – 7.0 s)
  3  Flash → main logo reveal + sparkles     (~7.0 – 9.2 s)
  4  Init progress bars animate              (~9.2 – 11.5 s)
  5  Biometric scan → AUTHENTICATE blink     (~11.5 s +)

Showcase additions over the base version:
  - Character-by-character typewriter for kernel log (overlapping lines)
  - Fake [FAIL] on NET line that auto-recovers to [ OK ]
  - Glowing sparkle particles bursting from logo on reveal
  - Living hex grid with subtle position drift
  - Scanning ring animation before auth prompt
  - Extended timing so professors have time to read and admire

Public API (unchanged):
  clicked   pyqtSignal()   — emitted on click/keypress when ready
  set_status(text)         — show override message during post-splash auth
"""

from __future__ import annotations

import math
import random
from typing import List, Tuple

from PyQt6.QtCore import Qt, QPointF, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

# ── Palette ───────────────────────────────────────────────────────────────────
_BG = QColor(4, 8, 18)
_GREEN = QColor(0, 255, 136)
_GREEN_DIM = QColor(0, 160, 80)
_CYAN = QColor(0, 212, 255)
_WHITE = QColor(220, 235, 255)
_DIM = QColor(60, 80, 100)
_RED_OK = QColor(0, 255, 136)  # normal [ OK ] colour
_RED_FAIL = QColor(255, 50, 50)  # [FAIL] colour
_AMBER = QColor(250, 200, 20)
_PURPLE = QColor(168, 85, 247)

TICK_MS = 16  # ~60 fps

# ── Timing constants (stretched for showcase) ─────────────────────────────────
P0_DURATION = 1200           # BIOS header fade-in
P1_LINE_INTERVAL = 220       # ms between HW lines
P1_EXTRA_PAUSE = 400         # pause after all HW lines shown
P2_STAGGER = 180             # ms between kernel line starts (overlap)
P2_CPS = 200                 # characters per second typewriter speed
P2_EXTRA_PAUSE = 800         # pause after all kernel lines typed
P3_DURATION = 2000           # total flash + logo reveal time
P3_LOGO_FADE_START = 120     # logo starts fading this many ms into phase 3
P3_LOGO_FADE_DURATION = 700  # how long logo takes to reach full alpha
P4_FILL_DURATION = 2000      # progress bar fill time
P4_EXTRA_PAUSE = 400         # pause after progress hits 100%
P5_SCAN_DURATION = 2200      # scanning ring animation before auth prompt
BLINK_PERIOD = 400           # auth prompt blink period (ms)

# ── Boot text content ─────────────────────────────────────────────────────────
_BIOS_HEADER = [
    "SENTINEL  BIOS  v2.1.0   Copyright (C) 2025 Sentinel Systems Ltd.",
    "───────────────────────────────────────────────────────────────────",
]

_HW_LINES: List[Tuple[str, str]] = [
    ("  CPU : Intel Core i9-14900K @ 6.0 GHz — 24C/32T", "[ OK ]"),
    ("  RAM : 65536 MB DDR5-6400 ECC Quad-Channel", "[ OK ]"),
    ("  GPU : NVIDIA RTX 4090  24 GB VRAM", "[ OK ]"),
    ("  NET : Intel 10GbE + Wi-Fi 6E AX211", "[ OK ]"),  # ← this one fails
    ("  SSD : Samsung 990 Pro  2 TB NVMe PCIe 4.0", "[ OK ]"),
    ("  CAM : Sentinel FaceID IR sensor  1080p", "[ OK ]"),
    ("  MIC : Directional array — STT engine armed", "[ OK ]"),
]

_KERNEL_LINES: List[str] = [
    "[  0.000000]  Booting SentinelOS kernel 6.8.0-sentinel",
    "[  0.148312]  ThinkingEngine v3.1 — neural modules loaded",
    "[  0.287455]  Voice synthesis (espeak-ng) online",
    "[  0.421839]  STT engine (SpeechRecognition) ready",
    "[  0.589201]  FaceID recognition module initialised",
    "[  0.712944]  ReconManager — nmap 7.95 scanner armed",
    "[  0.891233]  CommandGuardian — AI terminal guardian active",
    "[  1.023847]  TaskJournal — persistent audit log started",
    "[  1.187634]  NetworkMapper — topology engine online",
    "[  1.345892]  MemoryStore — operator profile loaded",
    "[  1.512740]  AgentCoordinator — SelfCleaner / SelfUpdater started",
    "[  1.789123]  All subsystems nominal.  SentinelOS ready.",
]

# Precompute kernel line lengths for typewriter tracking
_KERN_LENS = [len(l) for l in _KERNEL_LINES]

_PROGRESS_STEPS = [
    (0.12, "Loading AI brain..."),
    (0.28, "Mounting encrypted filesystem..."),
    (0.43, "Arming network scanner..."),
    (0.57, "Initialising voice pipeline..."),
    (0.70, "Warming threat-intel database..."),
    (0.82, "Starting autonomous agents..."),
    (0.93, "Running pre-flight checks..."),
    (1.00, "All systems go."),
]


class OwlSplashScreen(QWidget):
    """Futuristic multi-phase boot splash — showcase edition."""

    clicked = pyqtSignal()

    # ── Init ─────────────────────────────────────────────────────────────────

    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.showFullScreen()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Universal state
        self._t = 0  # ms since start
        self._phase = 0
        self._ready = False
        self._status = ""

        # Phase 0/1: BIOS + HW lines
        self._bios_alpha = 0.0
        self._hw_shown = 0
        self._hw_fail_state = 0   # 0=none, 1=showing FAIL, 2=recovered
        self._hw_fail_timer = 0

        # Phase 2: kernel typewriter — per-line char progress
        self._kern_line_progress = [0] * len(_KERNEL_LINES)

        # Phase 3: logo flash + sparkles
        self._flash_alpha = 0.0
        self._logo_alpha = 0.0
        self._hex_phase = 0.0
        self._sparkles: List[dict] = []

        # Phase 4: progress
        self._prog_val = 0.0
        self._prog_label = ""
        self._prog_step = 0

        # Phase 5: scan ring → auth prompt
        self._phase_5_sub = 0   # 0=scanning ring, 1=auth prompt
        self._scan_angle = 0.0
        self._scan_fade = 0.0
        self._auth_alpha = 0.0
        self._blink = 0.0

        # Glitch
        self._glitch_offset = 0
        self._glitch_ttl = 0

        # Scanline scroll
        self._scan_y = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)

    # ── Tick ─────────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        self._t += TICK_MS
        t = self._t

        # Always-scrolling scanline
        self._scan_y = (self._scan_y + 0.6) % max(self.height(), 1)

        # Random glitch
        if self._glitch_ttl > 0:
            self._glitch_ttl -= 1
            self._glitch_offset = random.randint(-6, 6) if self._glitch_ttl > 0 else 0
        elif random.random() < 0.008:
            self._glitch_ttl = random.randint(2, 6)

        # Always update hex phase (runs in background once started)
        if self._phase >= 3:
            self._hex_phase += 0.06

        # ── Phase 0: BIOS header fade ────────────────────────────────────────
        if self._phase == 0:
            self._bios_alpha = min(1.0, t / P0_DURATION)
            if t >= P0_DURATION:
                self._phase = 1

        # ── Phase 1: HW detect lines ─────────────────────────────────────────
        elif self._phase == 1:
            local = t - P0_DURATION
            target = min(len(_HW_LINES), int(local / P1_LINE_INTERVAL) + 1)
            self._hw_shown = target

            # Trigger fake FAIL on NET line (index 3) when it appears
            if self._hw_shown > 3 and self._hw_fail_state == 0:
                self._hw_fail_state = 1
                self._hw_fail_timer = 90  # ~1.5 s at 60 fps

            if self._hw_fail_timer > 0:
                self._hw_fail_timer -= 1
                if self._hw_fail_timer == 0:
                    self._hw_fail_state = 2  # recovered

            if self._hw_shown >= len(_HW_LINES) and local > len(_HW_LINES) * P1_LINE_INTERVAL + P1_EXTRA_PAUSE:
                self._phase = 2

        # ── Phase 2: Kernel log typewriter ────────────────────────────────────
        elif self._phase == 2:
            p2_start = P0_DURATION + len(_HW_LINES) * P1_LINE_INTERVAL + P1_EXTRA_PAUSE
            local = t - p2_start
            all_done = True
            for i in range(len(_KERNEL_LINES)):
                line_local = local - i * P2_STAGGER
                if line_local <= 0:
                    self._kern_line_progress[i] = 0
                    all_done = False
                else:
                    chars = int(line_local * P2_CPS / 1000.0)
                    if chars >= _KERN_LENS[i]:
                        self._kern_line_progress[i] = _KERN_LENS[i]
                    else:
                        self._kern_line_progress[i] = chars
                        all_done = False

            # Advance once all lines complete + extra pause
            last_line_finish = (len(_KERNEL_LINES) - 1) * P2_STAGGER + max(_KERN_LENS) / P2_CPS * 1000
            if all_done and local > last_line_finish + P2_EXTRA_PAUSE:
                self._phase = 3

        # ── Phase 3: Flash + Logo reveal + sparkles ──────────────────────────
        elif self._phase == 3:
            p2_start = P0_DURATION + len(_HW_LINES) * P1_LINE_INTERVAL + P1_EXTRA_PAUSE
            p2_last_line_finish = (len(_KERNEL_LINES) - 1) * P2_STAGGER + max(_KERN_LENS) / P2_CPS * 1000
            p3_start = p2_start + p2_last_line_finish + P2_EXTRA_PAUSE
            local = t - p3_start

            # Flash (0 → 180ms)
            if local < 180:
                self._flash_alpha = local / 180.0
            else:
                self._flash_alpha = max(0.0, 1.0 - (local - 180) / 300.0)

            # Logo fades in after flash starts
            logo_start = P3_LOGO_FADE_START
            self._logo_alpha = max(0.0, min(1.0, (local - logo_start) / P3_LOGO_FADE_DURATION))

            # Sparkle burst
            if self._logo_alpha > 0.3 and local < P3_DURATION - 200:
                for _ in range(random.randint(0, 2)):
                    self._spawn_sparkle()

            # Update existing sparkles
            self._update_sparkles()

            if local >= P3_DURATION:
                self._phase = 4

        # ── Phase 4: Progress bar ─────────────────────────────────────────────
        elif self._phase == 4:
            p2_start = P0_DURATION + len(_HW_LINES) * P1_LINE_INTERVAL + P1_EXTRA_PAUSE
            p2_last_line_finish = (len(_KERNEL_LINES) - 1) * P2_STAGGER + max(_KERN_LENS) / P2_CPS * 1000
            p4_start = (
                p2_start + p2_last_line_finish + P2_EXTRA_PAUSE + P3_DURATION
            )
            local = t - p4_start

            target_val = min(1.0, local / P4_FILL_DURATION)
            self._prog_val = target_val

            for frac, label in _PROGRESS_STEPS:
                idx = _PROGRESS_STEPS.index((frac, label))
                if self._prog_val >= frac and self._prog_step < idx + 1:
                    self._prog_step = idx + 1
                    self._prog_label = label

            if self._prog_val >= 1.0 and local > P4_FILL_DURATION + P4_EXTRA_PAUSE:
                self._phase = 5
                # Keep sparkles fading in background during phase 4-5
                for s in self._sparkles:
                    s['decay'] *= 2.0  # fade faster

        # ── Phase 5: Scan ring → Auth prompt ──────────────────────────────────
        elif self._phase == 5:
            p2_start = P0_DURATION + len(_HW_LINES) * P1_LINE_INTERVAL + P1_EXTRA_PAUSE
            p2_last_line_finish = (len(_KERNEL_LINES) - 1) * P2_STAGGER + max(_KERN_LENS) / P2_CPS * 1000
            p5_start = (
                p2_start + p2_last_line_finish + P2_EXTRA_PAUSE + P3_DURATION
                + P4_FILL_DURATION + P4_EXTRA_PAUSE
            )
            local = t - p5_start

            if local < P5_SCAN_DURATION:
                # Scanning ring phase
                self._phase_5_sub = 0
                self._scan_fade = min(1.0, local / 600.0)
                self._scan_angle = (local / 600.0) * 2 * math.pi
                self._auth_alpha = 0.0
            else:
                # Auth prompt phase
                self._phase_5_sub = 1
                self._auth_alpha = min(1.0, self._auth_alpha + 0.04)
                self._blink = (self._blink + TICK_MS / BLINK_PERIOD) % (2 * math.pi)

            # Update fading sparkles
            self._update_sparkles()

            if self._phase_5_sub == 1 and not self._ready and self._auth_alpha >= 1.0:
                self._ready = True

        self.update()

    # ── Sparkle helpers ───────────────────────────────────────────────────────

    def _spawn_sparkle(self) -> None:
        cx = self.width() // 2
        cy = self.height() // 2 - 60
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(1.5, 5.0)
        hue = random.choice(['g', 'c', 'p'])
        self._sparkles.append({
            'x': cx + random.uniform(-25, 25),
            'y': cy + random.uniform(-25, 25),
            'vx': math.cos(angle) * speed,
            'vy': math.sin(angle) * speed,
            'life': 1.0,
            'decay': random.uniform(0.008, 0.03),
            'size': random.uniform(1.5, 4.0),
            'hue': hue,
        })

    def _update_sparkles(self) -> None:
        for s in self._sparkles[:]:
            s['x'] += s['vx']
            s['y'] += s['vy']
            s['vy'] += 0.015  # gentle gravity
            s['life'] -= s['decay']
            if s['life'] <= 0:
                self._sparkles.remove(s)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Background
        p.fillRect(0, 0, w, h, _BG)

        # Hex grid (phases 3-5)
        if self._phase >= 3:
            self._draw_hex_grid(p, w, h)

        # Scanline overlay
        self._draw_scanlines(p, w, h)

        # Phase 0/1/2: BIOS + terminal text
        if self._phase <= 2:
            self._draw_terminal(p, w, h)

        # Sparkle particles (phases 3-5)
        if self._phase >= 3 and self._sparkles:
            self._draw_sparkles(p, w, h)

        # Phase 3+: logo
        if self._phase >= 3 and self._logo_alpha > 0:
            self._draw_logo(p, w, h)

        # Phase 3: flash overlay
        if self._phase == 3 and self._flash_alpha > 0:
            p.setOpacity(self._flash_alpha * 0.55)
            p.fillRect(0, 0, w, h, QColor(0, 255, 136))
            p.setOpacity(1.0)

        # Phase 4: progress
        if self._phase >= 4:
            self._draw_progress(p, w, h)

        # Phase 5: auth prompt / scan ring / status override
        if self._phase >= 5 or self._status:
            self._draw_auth_prompt(p, w, h)

        # Corner decorations always visible
        self._draw_corners(p, w, h)

    # ── Draw helpers ──────────────────────────────────────────────────────────

    def _draw_terminal(self, p: QPainter, w: int, h: int) -> None:
        font = QFont("Consolas,Courier New,monospace", 12)
        font.setStyleHint(QFont.StyleHint.Monospace)
        p.setFont(font)

        lh = 20
        margin_x = max(40, w // 8)
        y = 60

        # BIOS header
        if self._bios_alpha > 0:
            p.setOpacity(self._bios_alpha)
            p.setPen(_CYAN)
            for line in _BIOS_HEADER:
                p.drawText(margin_x, y, line)
                y += lh
            y += lh // 2
            p.setOpacity(1.0)

        if self._bios_alpha < 0.5:
            return

        # ── HW detect lines ──────────────────────────────────────────────
        for i, (label, _) in enumerate(_HW_LINES):
            if i >= self._hw_shown:
                break
            is_latest = i == self._hw_shown - 1 and self._phase == 1
            txt = label
            if is_latest and (self._t // 500) % 2 == 0:
                txt += "█"
            p.setPen(_WHITE)
            p.drawText(margin_x, y, txt)

            ok_x = margin_x + 520
            if i == 3:
                # NET line — fake FAIL / RECOVER
                if self._hw_fail_state == 1:
                    p.setPen(_RED_FAIL)
                    p.drawText(ok_x, y, "[FAIL]")
                else:
                    p.setPen(_RED_OK)
                    p.drawText(ok_x, y, "[ OK ]")
                if self._hw_fail_state == 2:
                    # Recovered — flash green briefly
                    flash = int(128 + 127 * math.sin(self._t / 80.0))
                    p.setPen(QColor(0, 255, 136, flash))
                    p.drawText(margin_x + 10, y, "▲ AUTO-RECOVERED")
            else:
                p.setPen(_RED_OK)
                p.drawText(ok_x, y, "[ OK ]")
            y += lh

        if self._hw_shown > 0:
            y += lh // 2

        # ── Kernel log typewriter lines ───────────────────────────────────
        for i, line in enumerate(_KERNEL_LINES):
            chars_shown = self._kern_line_progress[i]
            if chars_shown <= 0:
                break  # lines are in order, no need to check further

            is_typing = chars_shown < _KERN_LENS[i] and self._phase == 2
            display = line[:chars_shown]
            if is_typing and (self._t // 200) % 2 == 0:
                display += "█"

            if line.startswith("["):
                bracket_end = line.find("]") + 1
                p.setPen(_DIM)
                p.drawText(margin_x, y, line[:bracket_end])
                p.setPen(_GREEN)
                rest = display[bracket_end:] if len(display) > bracket_end else ""
                if rest:
                    p.drawText(margin_x + bracket_end * 7, y, rest)
            else:
                p.setPen(_GREEN)
                p.drawText(margin_x, y, display)
            y += lh

    def _draw_hex_grid(self, p: QPainter, w: int, h: int) -> None:
        """Faint animated hexagonal grid with living drift."""
        size = 38
        dx = size * 1.732
        dy = size * 1.5
        alpha_base = int(self._logo_alpha * 40)
        if alpha_base < 2:
            return

        cols = int(w / dx) + 3
        rows = int(h / dy) + 3
        phase = self._hex_phase

        pen = QPen()
        pen.setWidth(1)
        p.setBrush(Qt.BrushStyle.NoBrush)

        for row in range(-1, rows):
            for col in range(-1, cols):
                cx = col * dx + (row % 2) * dx / 2
                cy = row * dy

                # Sub-pixel drift for a living feel
                drift_x = math.sin(phase * 0.05 + row * 0.3 + col * 0.1) * 3
                drift_y = math.cos(phase * 0.04 + col * 0.3 + row * 0.2) * 2

                # Animated wave across grid
                wave = math.sin(phase * 0.8 + col * 0.5 + row * 0.7) * 0.5 + 0.5
                a = int(alpha_base * wave)

                # Subtle colour shift: green → cyan across the grid
                colour_t = math.sin(phase * 0.3 + col * 0.15 + row * 0.2) * 0.5 + 0.5
                r = 0
                g = int(255 * (1 - colour_t * 0.3))
                b = int(136 + colour_t * 119)  # 136 → 255

                pen.setColor(QColor(r, g, b, max(4, a)))
                p.setPen(pen)

                pts = [
                    (
                        cx + drift_x + size * math.cos(math.radians(60 * i - 30)),
                        cy + drift_y + size * math.sin(math.radians(60 * i - 30)),
                    )
                    for i in range(6)
                ]
                poly = QPolygonF([QPointF(x, y) for x, y in pts])
                p.drawPolygon(poly)

    def _draw_sparkles(self, p: QPainter, w: int, h: int) -> None:
        """Glowing particles bursting from logo center."""
        p.setPen(Qt.PenStyle.NoPen)
        color_map = {
            'g': QColor(0, 255, 136),
            'c': QColor(0, 212, 255),
            'p': QColor(168, 85, 247),
        }
        for s in self._sparkles:
            if s['life'] <= 0:
                continue
            color = QColor(color_map[s['hue']])
            alpha = int(s['life'] * 200)
            color.setAlpha(alpha)
            p.setBrush(color)
            r = s['size'] * s['life']
            p.drawEllipse(QPointF(s['x'], s['y']), r, r)

            # Glow halo (larger, more transparent circle)
            color.setAlpha(int(alpha * 0.3))
            p.setBrush(color)
            p.drawEllipse(QPointF(s['x'], s['y']), r * 3, r * 3)

    def _draw_logo(self, p: QPainter, w: int, h: int) -> None:
        cx = w // 2
        cy = h // 2 - 60

        p.setOpacity(self._logo_alpha)

        # Outer glow rings
        glow_r = 160
        for radius, alpha in [(glow_r + 40, 12), (glow_r + 20, 22), (glow_r, 35)]:
            pen = QPen(QColor(0, 255, 136, int(alpha * self._logo_alpha)))
            pen.setWidth(1)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        # "SENTINEL" — large gradient text with glitch
        g = QLinearGradient(cx - 300, 0, cx + 300, 0)
        g.setColorAt(0.0, QColor(0, 212, 255))
        g.setColorAt(0.5, QColor(0, 255, 136))
        g.setColorAt(1.0, QColor(168, 85, 247))

        font_main = QFont("Segoe UI", 64, QFont.Weight.Black)
        p.setFont(font_main)

        if self._glitch_ttl > 0:
            p.setPen(QColor(0, 212, 255, 80))
            p.drawText(
                0 + self._glitch_offset, cy - 55, w, 80,
                Qt.AlignmentFlag.AlignHCenter, "SENTINEL",
            )

        p.setPen(QPen(QBrush(g), 1))
        p.drawText(0, cy - 55, w, 80, Qt.AlignmentFlag.AlignHCenter, "SENTINEL")

        # Subtitle
        p.setPen(QColor(0, 255, 136, int(220 * self._logo_alpha)))
        font_sub = QFont("Segoe UI", 18)
        font_sub.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 12)
        p.setFont(font_sub)
        p.drawText(
            0, cy + 34, w, 30, Qt.AlignmentFlag.AlignHCenter,
            "O P E R A T I N G   S Y S T E M",
        )

        # Tag line
        p.setPen(QColor(100, 140, 180, int(180 * self._logo_alpha)))
        font_tag = QFont("Segoe UI", 11)
        font_tag.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3)
        p.setFont(font_tag)
        p.drawText(
            0, cy + 72, w, 24, Qt.AlignmentFlag.AlignHCenter,
            "AI · NETWORKS · MACHINE LEARNING   —   v2.1.0",
        )

        # Horizontal rule
        pen = QPen(QColor(0, 255, 136, int(60 * self._logo_alpha)))
        pen.setWidth(1)
        p.setPen(pen)
        rule_w = 480
        p.drawLine(cx - rule_w // 2, cy + 100, cx + rule_w // 2, cy + 100)

        p.setOpacity(1.0)

    def _draw_progress(self, p: QPainter, w: int, h: int) -> None:
        cx = w // 2
        bar_y = h // 2 + 110
        bar_w = min(500, w - 120)
        bar_h = 6

        p.setOpacity(self._logo_alpha)

        # Track
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawRoundedRect(cx - bar_w // 2, bar_y, bar_w, bar_h, 3, 3)

        # Fill
        filled = int(bar_w * self._prog_val)
        if filled > 0:
            g = QLinearGradient(cx - bar_w // 2, 0, cx - bar_w // 2 + filled, 0)
            g.setColorAt(0.0, QColor(0, 212, 255))
            g.setColorAt(1.0, QColor(0, 255, 136))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(cx - bar_w // 2, bar_y, filled, bar_h, 3, 3)

            tip_x = cx - bar_w // 2 + filled
            for gw, ga in [(18, 25), (10, 55), (4, 110)]:
                p.setBrush(QColor(0, 255, 136, ga))
                p.drawRoundedRect(tip_x - gw, bar_y - 2, gw, bar_h + 4, 3, 3)

        # Percentage
        p.setPen(QColor(0, 255, 136, 220))
        p.setFont(QFont("Consolas,monospace", 11))
        pct = f"{int(self._prog_val * 100):3d}%"
        p.drawText(cx + bar_w // 2 + 14, bar_y + bar_h, pct)

        # Label
        if self._prog_label:
            p.setPen(QColor(160, 200, 180, 180))
            p.setFont(QFont("Segoe UI", 10))
            p.drawText(
                0, bar_y + 22, w, 20, Qt.AlignmentFlag.AlignHCenter, self._prog_label
            )

        p.setOpacity(1.0)

    def _draw_auth_prompt(self, p: QPainter, w: int, h: int) -> None:
        prompt_y = h // 2 + 160
        cx = w // 2

        if self._status:
            p.setOpacity(1.0)
            p.setPen(_AMBER)
            f = QFont("Segoe UI", 14, QFont.Weight.Bold)
            f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
            p.setFont(f)
            p.drawText(0, prompt_y, w, 28, Qt.AlignmentFlag.AlignHCenter, self._status)
            return

        # ── Scanning ring sub-phase ───────────────────────────────────────
        if self._phase_5_sub == 0:
            alpha = int(self._scan_fade * 220)
            p.setOpacity(self._scan_fade)

            # Orbiting ring around logo area
            ring_cx, ring_cy = cx, h // 2 - 60

            # Main ring
            pen = QPen(QColor(0, 255, 136, alpha))
            pen.setWidth(2)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(ring_cx - 170, ring_cy - 170, 340, 340)

            # Sweeping arc (radar-style)
            angle_deg = math.degrees(self._scan_angle) % 360
            arc_span = 100  # degrees
            start_angle = angle_deg - arc_span / 2
            pen.setWidth(3)
            pen.setColor(QColor(0, 255, 136, alpha))
            p.setPen(pen)
            # Qt drawArc uses 1/16 degree units
            p.drawArc(
                ring_cx - 170, ring_cy - 170, 340, 340,
                int(start_angle * 16), int(arc_span * 16),
            )

            # Glowing dot at leading edge
            lead_rad = math.radians(angle_deg)
            dot_x = ring_cx + 170 * math.cos(lead_rad)
            dot_y = ring_cy + 170 * math.sin(lead_rad)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 255, 136, alpha))
            p.drawEllipse(QPointF(dot_x, dot_y), 4, 4)

            # Status text
            p.setPen(QColor(0, 255, 136, max(60, alpha - 30)))
            p.setFont(QFont("Consolas,monospace", 12))
            scanning_words = ["SCANNING", "ANALYSING", "VERIFYING", "AUTHENTICATING"]
            word_idx = int(self._scan_angle / math.pi) % len(scanning_words)
            dots = "." * (int(self._scan_angle * 3) % 4)
            p.drawText(
                0, prompt_y + 80, w, 24, Qt.AlignmentFlag.AlignHCenter,
                f"{scanning_words[word_idx]} BIOMETRICS{dots}",
            )

            # Small status bar beneath
            bar_w = 160
            bar_h = 3
            bar_y = prompt_y + 110
            fill_frac = min(1.0, (self._scan_angle % (2 * math.pi)) / (2 * math.pi))
            p.setBrush(QColor(255, 255, 255, 20))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(cx - bar_w // 2, bar_y, bar_w, bar_h, 2, 2)
            filled_bar = int(bar_w * fill_frac)
            if filled_bar > 0:
                p.setBrush(QColor(0, 255, 136, 120))
                p.drawRoundedRect(cx - bar_w // 2, bar_y, filled_bar, bar_h, 2, 2)

            p.setOpacity(1.0)
            return

        # ── Auth prompt sub-phase ─────────────────────────────────────────
        pulse = 0.5 + 0.5 * math.sin(self._blink * 2 * math.pi)
        a = int(self._auth_alpha * pulse * 255)

        p.setOpacity(self._auth_alpha)

        p.setPen(QColor(0, 255, 136, max(0, min(255, a))))
        p.setFont(QFont("Consolas,monospace", 13))
        p.drawText(
            0, prompt_y, w, 28, Qt.AlignmentFlag.AlignHCenter,
            "[ PRESS ANY KEY TO AUTHENTICATE ]",
        )

        # Course badges
        badge_y = prompt_y + 38
        p.setFont(QFont("Segoe UI", 9))
        badges = [
            ("  OS COURSE  ", QColor(0, 255, 136, 130)),
            ("  ML COURSE  ", QColor(168, 85, 247, 130)),
            ("  NET COURSE ", QColor(0, 212, 255, 130)),
        ]
        bw = 92
        gap = 10
        total_w = len(badges) * bw + (len(badges) - 1) * gap
        bx = w // 2 - total_w // 2
        for text, color in badges:
            pen = QPen(color)
            pen.setWidth(1)
            p.setPen(pen)
            p.setBrush(QColor(color.red(), color.green(), color.blue(), 22))
            p.drawRoundedRect(bx, badge_y, bw, 20, 4, 4)
            p.drawText(bx, badge_y, bw, 20, Qt.AlignmentFlag.AlignCenter, text)
            bx += bw + gap

        p.setOpacity(1.0)

    def _draw_scanlines(self, p: QPainter, w: int, h: int) -> None:
        """Subtle CRT scanline effect."""
        p.setOpacity(0.04)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0))
        y = 0
        while y < h:
            p.drawRect(0, y, w, 1)
            y += 3
        # Moving bright scan band
        sy = int(self._scan_y) % h
        grad = QLinearGradient(0, sy - 40, 0, sy + 40)
        grad.setColorAt(0.0, QColor(0, 255, 136, 0))
        grad.setColorAt(0.5, QColor(0, 255, 136, 12))
        grad.setColorAt(1.0, QColor(0, 255, 136, 0))
        p.setOpacity(1.0)
        p.setBrush(QBrush(grad))
        p.drawRect(0, sy - 40, w, 80)

    def _draw_corners(self, p: QPainter, w: int, h: int) -> None:
        """Tactical corner brackets."""
        p.setOpacity(0.55)
        col = QColor(0, 255, 136)
        pen = QPen(col)
        pen.setWidth(2)
        p.setPen(pen)
        sz = 22
        for x, y, dx, dy in [
            (8, 8, 1, 1),
            (w - 8, 8, -1, 1),
            (8, h - 8, 1, -1),
            (w - 8, h - 8, -1, -1),
        ]:
            p.drawLine(x, y, x + dx * sz, y)
            p.drawLine(x, y, x, y + dy * sz)
        p.setOpacity(1.0)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_status(self, text: str) -> None:
        """Show a status override (called by main.py during post-splash auth)."""
        self._status = text
        self._ready = True
        self.update()

    def mousePressEvent(self, event) -> None:
        if self._ready:
            self._timer.stop()
            self.clicked.emit()

    def keyPressEvent(self, event) -> None:
        if self._ready:
            self._timer.stop()
            self.clicked.emit()
