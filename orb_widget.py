import math
import random
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QRadialGradient, QLinearGradient,
    QPen, QFont, QPainterPath
)
from PySide6.QtWidgets import QWidget


def color(r, g, b, a=255):
    return QColor(r, g, b, a)


BG = color(5, 3, 13)
VIOLET = color(93, 35, 174)
PURPLE = color(135, 65, 220)
LAVENDER = color(190, 145, 255)
PALE = color(226, 205, 255)
WHITE = color(250, 243, 255)


@dataclass
class OrbState:
    scale: float
    glow: float
    speed: float
    energy: float
    brightness: float


STATES = {
    "idle": OrbState(1.0, 0.75, 0.35, 0.55, 1.0),
    "listening": OrbState(1.07, 1.0, 0.75, 0.9, 1.15),
    "thinking": OrbState(1.02, 0.9, 1.8, 1.0, 1.08),
    "speaking": OrbState(1.08, 1.0, 1.0, 1.0, 1.2),
    "sleeping": OrbState(0.9, 0.3, 0.12, 0.2, 0.55),
}


class OrbWidget(QWidget):
    """Animated, volumetric lavender energy sphere. The entire interface."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMinimumSize(400, 400)

        self.t = 0.0
        self.rotation = 0.0
        self.audio_level = 0.0

        self.current = OrbState(**STATES["idle"].__dict__)
        self.target = STATES["idle"]
        self.state_name = "idle"

        rng = random.Random(42)
        self.particles = [
            (
                rng.uniform(0, math.tau),
                rng.uniform(0.82, 1.48),
                rng.uniform(0.25, 1.0),
                rng.uniform(0.7, 2.2),
                rng.uniform(0, math.tau)
            )
            for _ in range(260)
        ]

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def set_state(self, name):
        if name in STATES:
            self.state_name = name
            self.target = STATES[name]

    def set_audio_level(self, level):
        self.audio_level = max(0.0, min(1.0, float(level)))

    def tick(self):
        dt = 0.016
        self.t += dt

        for field in ("scale", "glow", "speed", "energy", "brightness"):
            old = getattr(self.current, field)
            new = getattr(self.target, field)
            setattr(self.current, field, old + (new - old) * 0.045)

        self.rotation += self.current.speed * dt

        if self.state_name != "speaking":
            self.audio_level *= 0.94

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        unit = min(w, h)

        self.draw_background(p, cx, cy, unit)

        pulse = 1.0 + 0.018 * math.sin(self.t * 1.2)
        pulse += self.audio_level * 0.045

        radius = unit * 0.325 * self.current.scale * pulse
        brightness = self.current.brightness

        self.draw_atmosphere(p, cx, cy, radius, brightness)
        self.draw_outer_energy(p, cx, cy, radius, brightness)
        self.draw_sphere(p, cx, cy, radius, brightness)
        self.draw_surface_filaments(p, cx, cy, radius, brightness)
        self.draw_energy_particles(p, cx, cy, radius, brightness)
        self.draw_highlight(p, cx, cy, radius, brightness)
        self.draw_wordmark(p, cx, cy, radius, brightness)

        p.end()

    def draw_background(self, p, cx, cy, unit):
        p.fillRect(self.rect(), color(2, 1, 8))

        g = QRadialGradient(QPointF(cx, cy), unit * 0.78)
        g.setColorAt(0.0, color(31, 5, 66, 105))
        g.setColorAt(0.38, color(15, 3, 36, 55))
        g.setColorAt(1.0, color(2, 1, 8, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRect(self.rect())

    def draw_atmosphere(self, p, cx, cy, r, brightness):
        intensity = self.current.glow
        layers = ((3.0, 18), (2.55, 25), (2.1, 34), (1.65, 42), (1.28, 30))
        for multiplier, alpha in layers:
            g = QRadialGradient(QPointF(cx, cy), r * multiplier)
            g.setColorAt(0.0, color(150, 55, 255, int(alpha * intensity * brightness)))
            g.setColorAt(0.58, color(112, 25, 230, int(18 * intensity)))
            g.setColorAt(1.0, color(70, 10, 150, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, cy), r * multiplier, r * multiplier)

    def draw_outer_energy(self, p, cx, cy, r, brightness):
        # Intersecting tilted orbital paths, like luminous energy tracks.
        orbit_specs = [
            (1.30, 0.43, -0.12, 0.10),
            (1.48, 0.55,  0.22, 0.07),
            (1.62, 0.34, -0.30, 0.055),
            (1.16, 0.70,  0.36, 0.045),
            (1.72, 0.48, -0.05, 0.035),
            (1.38, 0.82,  0.10, 0.028),
        ]
        for index, (rxm, rym, tilt, opacity) in enumerate(orbit_specs):
            phase = self.t * (0.16 + index * 0.025) + index * 1.4
            path = QPainterPath()
            for step in range(241):
                a = step / 240 * math.tau
                wobble = 1.0 + 0.012 * math.sin(a * 5.0 + phase)
                x0 = math.cos(a + phase * 0.08) * r * rxm * wobble
                y0 = math.sin(a + phase * 0.08) * r * rym * wobble
                x = x0 * math.cos(tilt) - y0 * math.sin(tilt)
                y = x0 * math.sin(tilt) + y0 * math.cos(tilt)
                if step == 0:
                    path.moveTo(cx + x, cy + y)
                else:
                    path.lineTo(cx + x, cy + y)

            c = QColor(190, 105, 255, int(255 * opacity * brightness))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(c, 1.0 + (index % 2) * 0.45))
            p.drawPath(path)

            # A few bright orbital nodes travel along selected paths.
            if index in (0, 1, 3, 4):
                a = phase * 1.7 + index * 0.9
                x0 = math.cos(a) * r * rxm
                y0 = math.sin(a) * r * rym
                x = x0 * math.cos(tilt) - y0 * math.sin(tilt)
                y = x0 * math.sin(tilt) + y0 * math.cos(tilt)
                node = QPointF(cx + x, cy + y)
                glow = QRadialGradient(node, r * 0.075)
                glow.setColorAt(0.0, color(255, 235, 255, 235))
                glow.setColorAt(0.18, color(210, 115, 255, 180))
                glow.setColorAt(1.0, color(150, 55, 255, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(node, r * 0.075, r * 0.075)

    def draw_sphere(self, p, cx, cy, r, brightness):
        # Keep the interior deep and translucent so the luminous wire structure
        # remains the visual focus rather than a solid shaded ball.
        g = QRadialGradient(
            QPointF(cx - r * 0.24, cy - r * 0.30), r * 1.45,
            QPointF(cx - r * 0.24, cy - r * 0.30)
        )
        g.setColorAt(0.0, color(58, 18, 105, 115))
        g.setColorAt(0.42, color(25, 7, 55, 145))
        g.setColorAt(0.78, color(10, 3, 27, 190))
        g.setColorAt(1.0, color(3, 1, 12, 220))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Bright violet rim with a soft secondary halo.
        for width, alpha in ((9.0, 12), (4.0, 28), (1.5, 105)):
            c = QColor(185, 92, 255, int(alpha * brightness))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(c, width))
            p.drawEllipse(QPointF(cx, cy), r * 0.985, r * 0.985)

    def draw_surface_filaments(self, p, cx, cy, r, brightness):
        clip = QPainterPath()
        clip.addEllipse(QPointF(cx, cy), r * 0.99, r * 0.99)
        p.save()
        p.setClipPath(clip)

        energy = self.current.energy
        t = self.t

        # Dense flowing latitude bands, layered into fine luminous threads.
        for band in range(31):
            latitude = -1.34 + band * 0.089
            ybase = math.sin(latitude) * r * 0.82
            extent = math.cos(latitude) * r * 0.995
            for strand in range(4):
                phase = band * 1.47 + strand * 1.61
                path = QPainterPath()
                for step in range(151):
                    xnorm = -1.0 + 2.0 * step / 150
                    x = xnorm * extent
                    envelope = math.sqrt(max(0.0, 1.0 - xnorm * xnorm))
                    wave = (
                        math.sin(xnorm * 7.0 + t * (0.72 + strand * 0.12) + phase)
                        * r * 0.035 * energy
                        + math.sin(xnorm * 16.0 - t * 0.42 + phase)
                        * r * 0.012
                    )
                    y = ybase + wave * envelope
                    if step == 0:
                        path.moveTo(cx + x, cy + y)
                    else:
                        path.lineTo(cx + x, cy + y)

                alpha = int((34 + strand * 18) * brightness)
                c = QColor(174 + strand * 15, 105 + strand * 18, 255, min(220, alpha))
                p.setPen(QPen(c, 0.7 + strand * 0.13))
                p.drawPath(path)

        # Curved meridians wrap the sphere and drift gently over time.
        for line in range(39):
            angle = line * math.tau / 39
            phase = line * 0.83
            path = QPainterPath()
            for step in range(171):
                v = -1.0 + 2.0 * step / 170
                depth = math.sqrt(max(0.0, 1.0 - v * v))
                drift = (
                    math.sin(v * 7.0 + t * 0.72 + phase) * 0.045
                    + math.sin(v * 15.0 - t * 0.38 + phase) * 0.018
                ) * energy
                a = angle + drift
                x = math.cos(a) * depth * r
                y = v * r * 0.84
                if step == 0:
                    path.moveTo(cx + x, cy + y)
                else:
                    path.lineTo(cx + x, cy + y)
            c = QColor(193, 135, 255, int((32 + 13 * (line % 4)) * brightness))
            p.setPen(QPen(c, 0.85))
            p.drawPath(path)

        # Sweeping brighter ribbons add the characteristic flowing wave.
        for ribbon in range(9):
            phase = ribbon * 0.71
            path = QPainterPath()
            for step in range(181):
                u = -1.0 + 2.0 * step / 180
                x = u * r * 0.98
                envelope = math.sqrt(max(0.0, 1.0 - u * u))
                y = (
                    math.sin(u * 3.5 + t * 0.62 + phase) * r * 0.24
                    + math.sin(u * 7.0 - t * 0.34 + phase) * r * 0.055
                ) * envelope
                if step == 0:
                    path.moveTo(cx + x, cy + y)
                else:
                    path.lineTo(cx + x, cy + y)
            c = QColor(222, 170, 255, int((50 + 12 * (ribbon % 3)) * brightness))
            p.setPen(QPen(c, 1.15 + (ribbon % 2) * 0.35))
            p.drawPath(path)

        # Short current streaks sparkle and drift over the surface.
        for i in range(64):
            phase = i * 2.399
            x0 = math.sin(phase) * r * 0.76
            y0 = math.cos(phase * 1.31) * r * 0.76
            length = r * (0.075 + 0.065 * (0.5 + 0.5 * math.sin(t * 0.8 + phase)))
            drift = math.sin(t * 0.9 + phase) * r * 0.035
            path = QPainterPath()
            path.moveTo(cx + x0, cy + y0)
            path.cubicTo(
                cx + x0 + length * 0.3, cy + y0 + drift,
                cx + x0 + length * 0.7, cy + y0 - drift,
                cx + x0 + length, cy + y0
            )
            c = QColor(230, 190, 255, int(105 * brightness))
            p.setPen(QPen(c, 1.1))
            p.drawPath(path)

        p.restore()

    def draw_energy_particles(self, p, cx, cy, r, brightness):
        for angle, distance, speed, size, phase in self.particles:
            a = angle + self.t * speed * self.current.speed
            d = distance * r
            x = cx + math.cos(a) * d
            y = cy + math.sin(a) * d * 0.82
            flicker = 0.38 + 0.62 * abs(math.sin(self.t * 1.8 + phase))
            alpha = int(210 * flicker * brightness)
            c = QColor(225, 190, 255, max(0, min(255, alpha)))
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), size * 1.15, size * 1.15)

            if flicker > 0.88:
                glow = QRadialGradient(QPointF(x, y), size * 5.5)
                glow.setColorAt(0.0, color(220, 155, 255, 115))
                glow.setColorAt(1.0, color(160, 65, 255, 0))
                p.setBrush(glow)
                p.drawEllipse(QPointF(x, y), size * 5.5, size * 5.5)

    def draw_highlight(self, p, cx, cy, r, brightness):
        # Soft lavender illumination across the upper hemisphere.
        g = QRadialGradient(QPointF(cx - r * 0.30, cy - r * 0.40), r * 0.92)
        g.setColorAt(0.0, color(225, 190, 255, 48))
        g.setColorAt(0.34, color(180, 105, 255, 24))
        g.setColorAt(1.0, color(150, 70, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), r, r)

        # Bright points on the rim create a glassy energy-shell impression.
        for index in range(12):
            a = self.t * 0.12 + index * math.tau / 12
            x = cx + math.cos(a) * r * 0.985
            y = cy + math.sin(a) * r * 0.985
            node = QPointF(x, y)
            glow = QRadialGradient(node, r * 0.055)
            glow.setColorAt(0.0, color(255, 240, 255, 190))
            glow.setColorAt(0.25, color(205, 120, 255, 115))
            glow.setColorAt(1.0, color(150, 60, 255, 0))
            p.setBrush(glow)
            p.drawEllipse(node, r * 0.055, r * 0.055)

    def draw_wordmark(self, p, cx, cy, r, brightness):
        font = QFont("DejaVu Sans")
        font.setPixelSize(max(28, int(r * 0.34)))
        font.setWeight(QFont.DemiBold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, max(2, r * 0.018))
        p.setFont(font)
        rect = QRectF(cx - r * 1.08, cy - r * 0.22, r * 2.16, r * 0.44)

        # Multi-pass neon glow, then a crisp pale-lavender face.
        for width, alpha in ((18, 10), (10, 20), (5, 55), (2, 105)):
            c = QColor(196, 115, 255, int(alpha * brightness))
            p.setPen(QPen(c, width))
            p.drawText(rect, Qt.AlignCenter, "ARVI")

        p.setPen(QColor(255, 242, 255, int(255 * brightness)))
        p.drawText(rect, Qt.AlignCenter, "ARVI")

