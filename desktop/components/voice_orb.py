"""
desktop/components/voice_orb.py
Futuristic animated Voice Orb widget inspired by the user's Command Center design:
- Center dark navy circle with glowing cyan microphone icon
- Radial neural particle/web burst (magenta -> cyan)
- Flowing horizontal soundwave ribbons radiating left and right
- Smooth QTimer-driven animation reacting to idle/listening/speaking/processing/standby states
"""

import math
from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtCore import Qt, QTimer, Signal, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QRadialGradient,
    QLinearGradient, QPainterPath, QCursor
)


class VoiceOrbWidget(QWidget):
    """Interactive animated centerpiece orb for voice commands."""

    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "idle"  # idle | listening | speaking | processing | standby | error
        self._phase = 0.0
        self._pulse = 0.0
        self._hovered = False

        self.setMinimumSize(380, 260)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip("Click to toggle Voice Listening (or stop speech)")

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 FPS, lightweight for Core i3

    def set_state(self, state: str) -> None:
        self._state = (state or "idle").lower()
        self.update()

    def get_state(self) -> str:
        return self._state

    def _tick(self) -> None:
        speed = {
            "idle": 0.04,
            "standby": 0.025,
            "listening": 0.11,
            "speaking": 0.16,
            "processing": 0.14,
            "error": 0.03,
        }.get(self._state, 0.04)
        self._phase = (self._phase + speed) % (math.tau * 100)
        self._pulse = 0.5 + 0.5 * math.sin(self._phase * 1.4)
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        h = self.height()
        cx = w / 2.0
        cy = h / 2.0
        base_r = min(w, h) * 0.22
        if base_r < 38:
            base_r = 38

        # Amplitude multiplier by state
        amp = {
            "idle": 0.35,
            "standby": 0.18,
            "listening": 0.95,
            "speaking": 1.25,
            "processing": 0.65,
            "error": 0.25,
        }.get(self._state, 0.35)

        cyan = QColor(0, 212, 255)
        magenta = QColor(200, 85, 255)
        blue = QColor(0, 110, 255)
        if self._state == "error":
            cyan = QColor(255, 71, 87)
        elif self._state == "standby":
            cyan = QColor(110, 145, 210)

        # ── 1. Outer Ambient Glow ────────────────────────────────────
        glow = QRadialGradient(cx, cy, base_r * 2.5)
        glow_c1 = QColor(cyan.red(), cyan.green(), cyan.blue(), int(45 + 30 * self._pulse))
        glow_c2 = QColor(magenta.red(), magenta.green(), magenta.blue(), 22)
        glow.setColorAt(0.0, glow_c1)
        glow.setColorAt(0.45, glow_c2)
        glow.setColorAt(1.0, QColor(10, 14, 26, 0))
        painter.setBrush(QBrush(glow))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(cx, cy), base_r * 2.5, base_r * 2.5)

        # ── 2. Horizontal Flowing Wave Ribbons (Left & Right) ──────────
        num_ribbons = 7
        for r_idx in range(num_ribbons):
            t = r_idx / max(1, num_ribbons - 1)
            wave_path = QPainterPath()
            steps = 64
            freq = 2.6 + t * 1.4
            ribbon_amp = (10 + 18 * amp) * (0.45 + 0.65 * math.sin(t * math.pi))
            phase_shift = self._phase * (1.2 + t * 0.45) + r_idx * 0.55

            for i in range(steps + 1):
                u = i / steps
                x = u * w
                # Taper amplitude near center and outer edges smoothly
                dist_from_center = abs(x - cx) / max(1.0, cx)
                envelope = math.sin(dist_from_center * math.pi) * (0.35 + 0.65 * dist_from_center)
                y = cy + math.sin(u * math.tau * freq + phase_shift) * ribbon_amp * envelope
                if i == 0:
                    wave_path.moveTo(x, y)
                else:
                    wave_path.lineTo(x, y)

            grad = QLinearGradient(0, cy, w, cy)
            alpha = int(45 + 75 * (1.0 - abs(t - 0.5) * 1.4))
            grad.setColorAt(0.0, QColor(cyan.red(), cyan.green(), cyan.blue(), 10))
            grad.setColorAt(0.32, QColor(magenta.red(), magenta.green(), magenta.blue(), alpha))
            grad.setColorAt(0.50, QColor(255, 255, 255, min(200, alpha + 30)))
            grad.setColorAt(0.68, QColor(cyan.red(), cyan.green(), cyan.blue(), alpha))
            grad.setColorAt(1.0, QColor(blue.red(), blue.green(), blue.blue(), 10))

            painter.setPen(QPen(QBrush(grad), 1.3))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(wave_path)

        # ── 3. Radial Neural Particle Burst (Image 3 style) ──────────
        num_rays = 44
        outer_max = base_r * (1.68 + 0.22 * amp * self._pulse)
        inner_start = base_r * 1.03
        for i in range(num_rays):
            angle = (i / num_rays) * math.tau + self._phase * 0.12
            mod = 0.65 + 0.35 * math.sin(i * 3.1 + self._phase * 1.8)
            r_end = inner_start + (outer_max - inner_start) * mod

            x1 = cx + math.cos(angle) * inner_start
            y1 = cy + math.sin(angle) * inner_start
            x2 = cx + math.cos(angle) * r_end
            y2 = cy + math.sin(angle) * r_end

            # Blend magenta on left half -> cyan on right half
            blend = 0.5 + 0.5 * math.cos(angle)
            col = QColor(
                int(magenta.red() * (1 - blend) + cyan.red() * blend),
                int(magenta.green() * (1 - blend) + cyan.green() * blend),
                int(magenta.blue() * (1 - blend) + cyan.blue() * blend),
                int(110 + 90 * mod),
            )
            painter.setPen(QPen(col, 1.1))
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))

            # Glowing particle node at ray tip
            painter.setBrush(QBrush(col))
            painter.setPen(Qt.NoPen)
            dot_r = 1.6 if i % 2 == 0 else 2.2
            painter.drawEllipse(QPointF(x2, y2), dot_r, dot_r)

        # ── 4. Processing / Listening Orbital Arc ────────────────────
        if self._state in ("listening", "speaking", "processing"):
            arc_r = base_r * 1.15
            arc_rect = QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)
            arc_pen = QPen(cyan, 2.5, Qt.SolidLine, Qt.RoundCap)
            painter.setPen(arc_pen)
            painter.setBrush(Qt.NoBrush)
            start_deg = int((self._phase * 90) % 360)
            painter.drawArc(arc_rect, start_deg * 16, 110 * 16)
            painter.setPen(QPen(magenta, 2.0, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(arc_rect, (start_deg + 180) * 16, 85 * 16)

        # ── 5. Center Dark Navy Circle ───────────────────────────────
        core_r = base_r * (1.03 if self._hovered else 1.0)
        core_grad = QRadialGradient(cx, cy - core_r * 0.2, core_r * 1.1)
        core_grad.setColorAt(0.0, QColor(20, 32, 62))
        core_grad.setColorAt(1.0, QColor(10, 16, 34))

        rim_color = QColor(0, 235, 255, 230 if self._hovered else 190)
        if self._state == "error":
            rim_color = QColor(255, 71, 87, 220)
        elif self._state == "standby":
            rim_color = QColor(120, 150, 210, 160)

        painter.setBrush(QBrush(core_grad))
        painter.setPen(QPen(rim_color, 2.2))
        painter.drawEllipse(QPointF(cx, cy), core_r, core_r)

        # ── 6. Center Glowing Microphone Icon ────────────────────────
        mic_color = QColor(0, 225, 255) if self._state != "error" else QColor(255, 90, 105)
        if self._state == "standby":
            mic_color = QColor(135, 165, 220)

        mic_w = core_r * 0.30
        mic_h = core_r * 0.50
        mic_rect = QRectF(cx - mic_w / 2, cy - mic_h * 0.65, mic_w, mic_h)

        painter.setBrush(QBrush(mic_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(mic_rect, mic_w / 2, mic_w / 2)

        # U-shaped cradle around mic
        cradle_r = mic_w * 0.88
        cradle_rect = QRectF(
            cx - cradle_r,
            mic_rect.center().y() - cradle_r * 0.65,
            cradle_r * 2,
            cradle_r * 2,
        )
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(mic_color, max(2.0, core_r * 0.055), Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(cradle_rect, 180 * 16, 180 * 16)

        # Stand stem + base
        stem_top = cradle_rect.bottom()
        stem_bot = stem_top + core_r * 0.18
        painter.drawLine(QPointF(cx, stem_top), QPointF(cx, stem_bot))
        base_half = mic_w * 0.72
        painter.drawLine(QPointF(cx - base_half, stem_bot), QPointF(cx + base_half, stem_bot))
