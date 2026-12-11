"""Thicket's Qt style: Fusion, with checkboxes drawn in the theme's colours.

Fusion draws a checkbox's edge as a shade of the window colour. On the dark theme
that edge all but vanishes (1.05:1 against the page; the guideline for controls asks
for 3:1), and on the light one it's faint (1.7:1). The stylesheet can't help here as
it did for radio buttons: it can't draw a tick without picture files. So the box is
drawn here, like a radio button: the theme's grey edge, and the accent with a tick
when ticked.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleOption, QWidget

from wildlife.ui.theme.tokens import LIGHT, Tokens

BOX = 16  # px: the box, edge included


class ThicketStyle(QProxyStyle):
    """ThemeManager keeps `tokens` up to date when the theme changes."""

    def __init__(self) -> None:
        super().__init__("Fusion")
        self.tokens: Tokens = LIGHT

    def pixelMetric(self, metric, option=None, widget=None) -> int:
        if metric in (
            QStyle.PixelMetric.PM_IndicatorWidth,
            QStyle.PixelMetric.PM_IndicatorHeight,
        ):
            return BOX
        return super().pixelMetric(metric, option, widget)

    def drawPrimitive(
        self,
        element: QStyle.PrimitiveElement,
        option: QStyleOption,
        painter: QPainter,
        widget: QWidget | None = None,
    ) -> None:
        if element == QStyle.PrimitiveElement.PE_IndicatorCheckBox:
            draw_checkbox(painter, option, self.tokens)
        else:
            super().drawPrimitive(element, option, painter, widget)


def draw_checkbox(painter: QPainter, option: QStyleOption, t: Tokens) -> None:
    state = option.state
    enabled = bool(state & QStyle.StateFlag.State_Enabled)
    ticked = bool(state & QStyle.StateFlag.State_On)
    partly = bool(state & QStyle.StateFlag.State_NoChange)  # some of a group ticked
    hover = enabled and bool(state & QStyle.StateFlag.State_MouseOver)
    side = min(option.rect.width(), option.rect.height(), BOX)
    box = QRectF(0, 0, side, side)
    box.moveCenter(QRectF(option.rect).center())
    if not enabled:
        edge, fill, mark = t.border_strong, t.surface_2, t.text_3
    elif ticked or partly:
        edge = fill = t.accent_hover if hover else t.accent
        mark = t.accent_fg
    else:
        edge, fill, mark = (t.accent if hover else t.text_3), t.surface, t.accent_fg

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(edge), 1))
    painter.setBrush(QColor(fill))
    painter.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), 3, 3)
    if ticked or partly:
        pen = QPen(QColor(mark), side / 8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        u, x, y = side / 16, box.left(), box.top()
        path = QPainterPath()
        if ticked:
            path.moveTo(QPointF(x + 4 * u, y + 8.5 * u))
            path.lineTo(QPointF(x + 7 * u, y + 11.5 * u))
            path.lineTo(QPointF(x + 12 * u, y + 5 * u))
        else:
            path.moveTo(QPointF(x + 4.5 * u, y + 8 * u))
            path.lineTo(QPointF(x + 11.5 * u, y + 8 * u))
        painter.drawPath(path)
    painter.restore()
