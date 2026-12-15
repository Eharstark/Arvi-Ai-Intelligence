"""
ARVI — Cinematic Lavender Energy Orb
The orb is the entire interface. Pure PySide6 rendering.
"""

import math
import random
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QRadialGradient, QPen,
    QFont, QPainterPath
)
from PySide6.QtWidgets import QWidget


BG = QColor(5, 3, 12)
LAVENDER = QColor(194, 151, 255)
PALE = QColor(232, 214, 255)
VIOLET = QColor(112, 58, 190)
WHITE = QColor(250, 244, 255)


@dataclass
class OrbParams:
    scale: float
    glow: float
    rotation_speed: float
    contour_amplitude: float
    particle_speed: float
    breathing_amplitude: float
    brightness: float


STATES = {
    "idle": OrbParams(1.0, 0.75, 0.18, 5.0, 0.5, 0.035, 1.0),
    "listening": OrbParams(1.08, 1.0, 0.38, 9.0, 1.1, 0.025, 1.15),
    "thinking": OrbParams(1.03, 0.9, 1.3, 8.0, 1.8, 0.015, 1.08),
    "speaking": OrbParams(1.09, 1.0, 0.65, 11.0, 1.3, 0.05, 1.2),
    "sleeping": OrbParams(0.88, 0.25, 0.04, 2.0, 0.15, 0.012, 0.5),
}


class OrbWidget(QWidget):
    FPS_MS = 16

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMinimumSize(400, 400)

        self._t = 0.0
        self._rotation = 0.0
        self._audio_level = 0.0

        self._current = OrbParams(**STATES["idle"].__dict__)
        self._target = STATES["idle"]
        self._state_name = "idle"

        rng = random.Random(42)
        self._particles = [
            {
                "angle": rng.uniform(0, math.tau),
                "distance": rng.uniform(0.88, 1.65),
                "speed": rng.uniform(0.12, 0.65),
                "size": rng.uniform(0.5, 2.0),
                "phase": rng.uniform(0, math.tau),
            }
            for _ in range(190)
        ]

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(self.FPS_MS)

    def set_state(self, state_name):
        if state_name in STATES:
            self._state_name = state_name
            self._target = STATES[state_name]

    def set_audio_level(self, level):
        self._audio_level = max(0.0, min(1.0, float(level)))

    def _tick(self):
        dt = self.FPS_MS / 1000.0
        self._t += dt

        for field in self._current.__dataclass_fields__:
            old = getattr(self._current, field)
            target = getattr(self._target, field)
            setattr(self._current, field, old + (target - old) * 0.055)

        self._rotation += self._current.rotation_speed * dt

        if self._state_name != "speaking":
            self._audio_level *= 0.94

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        unit = min(w, h)

        p.fillRect(self.rect(), BG)

        # Subtle atmospheric background
        bg = QRadialGradient(QPointF(cx, cy), unit * 0.72)
        bg.setColorAt(0, QColor(32, 13, 57, 100))
        bg.setColorAt(0.55, QColor(14, 7, 27, 45))
        bg.setColorAt(1, QColor(5, 3, 12, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRect(self.rect())

        state = self._current
        breathing = 1 + state.breathing_amplitude * math.sin(self._t * 1.35)
        audio = 1 + self._audio_level * 0.12
        r = unit * 0.285 * state.scale * breathing * audio
        brightness = state.brightness

        self._atmosphere(p, cx, cy, r, state.glow, brightness)
        self._outer_arcs(p, cx, cy, r, brightness)
        self._sphere(p, cx, cy, r)
        self._filaments(p, cx, cy, r, brightness)
        self._particles_draw(p, cx, cy, r, brightness)
        self._surface_light(p, cx, cy, r, brightness)
        self._wordmark(p, cx, cy, r, brightness)

        p.end()

    def _atmosphere(self, p, cx, cy, r, glow, brightness):
        for multiplier, alpha in [
            (2.8, 12), (2.3, 17), (1.9, 23),
            (1.5, 28), (1.2, 25)
        ]:
            radius = r * multiplier
            g = QRadialGradient(QPointF(cx, cy), radius)
            g.setColorAt(0, QColor(137, 76, 225, int(alpha * glow * brightness)))
            g.setColorAt(0.55, QColor(100, 45, 180, int(alpha * 0.35)))
            g.setColorAt(1, QColor(70, 25, 130, 0))
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx, cy), radius, radius)

    def _outer_arcs(self, p, cx, cy, r, brightness):
        for i in range(9):
            phase = self._t * (0.12 + i * 0.025) + i * 1.8
            rx = r * (1.25 + i * 0.075)
            ry = r * (0.66 + i * 0.045)

            path = QPainterPath()
            start = (i * 37 + int(self._t * 4)) % 360
            span = 105 + (i % 3) * 30

            for step in range(65):
                angle = math.radians(start + span * step / 64)
                wobble = 1 + 0.025 * math.sin(angle * 5 + phase)
                x = cx + math.cos(angle + phase * 0.08) * rx * wobble
                y = cy + math.sin(angle + phase * 0.08) * ry * wobble
                if step == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)

            c = QColor(LAVENDER)
            c.setAlpha(int((24 - i * 1.5) * brightness))
            p.setPen(QPen(c, 0.7 + (i % 2) * 0.4))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

    def _sphere(self, p, cx, cy, r):
        g = QRadialGradient(
            QPointF(cx - r * 0.32, cy - r * 0.38), r * 1.5
        )
        g.setColorAt(0, QColor(191, 153, 246))
        g.setColorAt(0.19, QColor(139, 84, 207))
        g.setColorAt(0.48, QColor(77, 35, 135))
        g.setColorAt(0.76, QColor(30, 12, 58))
        g.setColorAt(1, QColor(7, 3, 17))

        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), r, r)

        shade = QRadialGradient(
            QPointF(cx + r * 0.42, cy + r * 0.43), r * 1.12
        )
        shade.setColorAt(0, QColor(5, 2, 14, 0))
        shade.setColorAt(0.7, QColor(5, 2, 14, 45))
        shade.setColorAt(1, QColor(2, 1, 8, 210))
        p.setBrush(shade)
        p.drawEllipse(QPointF(cx, cy), r, r)

    def _filaments(self, p, cx, cy, r, brightness):
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), r * 0.99, r * 0.99)

        p.save()
        p.setClipPath(clip)

        t = self._t
        energy = self._current.contour_amplitude

        # Flowing curved latitude filaments
        for band in range(37):
            latitude = -1.35 + band * 0.075
            ybase = math.sin(latitude) * r * 0.82
            extent = math.cos(latitude) * r

            path = QPainterPath()
            for step in range(101):
                xn = -1 + 2 * step / 100
                envelope = math.sqrt(max(0, 1 - xn * xn))
                x = xn * extent

                wave = (
                    math.sin(xn * 8 + t * 0.7 + band * 1.7)
                    * r * 0.013 * energy / 8
                    + math.sin(xn * 17 - t * 0.4 + band)
                    * r * 0.006
                )
                y = ybase + wave * envelope

                if step == 0:
                    path.moveTo(cx + x, cy + y)
                else:
                    path.lineTo(cx + x, cy + y)

            c = QColor(195, 161, 255)
            c.setAlpha(int((17 + (band % 5) * 5) * brightness))
            p.setPen(QPen(c, 0.55 + (band % 3) * 0.16))
            p.drawPath(path)

        # Curved meridian filaments
        for line in range(39):
            angle = line * math.tau / 39
            path = QPainterPath()

            for step in range(121):
                v = -1 + 2 * step / 120
                depth = math.sqrt(max(0, 1 - v * v))
                drift = (
                    math.sin(v * 8 + t * 0.65 + line) * 0.035
                    + math.sin(v * 15 - t * 0.5 + line * 0.7) * 0.015
                )
                a = angle + drift
                x = math.cos(a) * depth * r
                y = v * r * 0.84

                if step == 0:
                    path.moveTo(cx + x, cy + y)
                else:
                    path.lineTo(cx + x, cy + y)

            c = QColor(190, 148, 255)
            c.setAlpha(int((14 + (line % 4) * 6) * brightness))
            p.setPen(QPen(c, 0.65))
            p.drawPath(path)

        # Fine moving current streaks
        for i in range(75):
            phase = i * 2.399
            x = math.sin(phase) * r * 0.77
            y = math.cos(phase * 1.31) * r * 0.77
            length = r * (0.035 + 0.045 * (0.5 + 0.5 * math.sin(t + phase)))
            drift = math.sin(t * 0.9 + phase) * r * 0.025

            path = QPainterPath()
            path.moveTo(cx + x, cy + y)
            path.cubicTo(
                cx + x + length * 0.3, cy + y + drift,
                cx + x + length * 0.7, cy + y - drift,
                cx + x + length, cy + y
            )

            c = QColor(225, 205, 255)
            c.setAlpha(int(48 * brightness))
            p.setPen(QPen(c, 0.8))
            p.drawPath(path)

        p.restore()

    def _particles_draw(self, p, cx, cy, r, brightness):
        for particle in self._particles:
            angle = particle["angle"] + self._t * particle["speed"] * self._current.particle_speed
            distance = particle["distance"] * r
            x = cx + math.cos(angle) * distance
            y = cy + math.sin(angle) * distance * 0.84

            flicker = 0.35 + 0.65 * abs(
                math.sin(self._t * 1.7 + particle["phase"])
            )
            c = QColor(PALE)
            c.setAlpha(int(145 * flicker * brightness))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            size = particle["size"]
            p.drawEllipse(QPointF(x, y), size, size)

    def _surface_light(self, p, cx, cy, r, brightness):
        # Reflected upper-left light
        g = QRadialGradient(
            QPointF(cx - r * 0.34, cy - r * 0.42), r * 0.85
        )
        g.setColorAt(0, QColor(245, 228, 255, 52))
        g.setColorAt(0.38, QColor(205, 166, 255, 22))
        g.setColorAt(1, QColor(170, 120, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Inner luminous core
        core = QRadialGradient(
            QPointF(cx - r * 0.1, cy - r * 0.12), r * 0.55
        )
        core.setColorAt(0, QColor(230, 211, 255, 75))
        core.setColorAt(0.35, QColor(174, 126, 255, 30))
        core.setColorAt(1, QColor(130, 75, 220, 0))
        p.setBrush(core)
        p.drawEllipse(QPointF(cx, cy), r * 0.7, r * 0.7)

    def _wordmark(self, p, cx, cy, r, brightness):
        font = QFont("DejaVu Sans")
        font.setPixelSize(max(20, int(r * 0.19)))
        font.setWeight(QFont.Light)
        font.setLetterSpacing(QFont.AbsoluteSpacing, max(3, r * 0.035))
        p.setFont(font)

        rect = QRectF(cx - r, cy - r * 0.2, r * 2, r * 0.4)

        for width, alpha in ((9, 12), (5, 25), (2, 55)):
            c = QColor(207, 176, 255, int(alpha * brightness))
            p.setPen(QPen(c, width))
            p.drawText(rect, Qt.AlignCenter, "ARVI")

        p.setPen(QColor(250, 244, 255, int(245 * brightness)))
        p.drawText(rect, Qt.AlignCenter, "ARVI")
