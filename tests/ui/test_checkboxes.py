"""Checkboxes are drawn in the theme's colours (ui/theme/style.py). Qt's own box all but
vanished on the dark theme (1.1:1 against the page); the guideline for controls asks
for 3:1. A ticked box is filled with the accent, and a turned-off one keeps its tick."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QStyle,
    QStyleOptionButton,
    QWidget,
)

from wildlife.config.settings import Theme
from wildlife.ui.theme.manager import ThemeManager


def luminance(c: QColor) -> float:
    def channel(v: int) -> float:
        s = v / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(c.red()) + 0.7152 * channel(c.green()) + 0.0722 * channel(c.blue())


def contrast(a: QColor, b: QColor) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def drawn(qtbot, page_colour: str, *boxes: QCheckBox):
    """The boxes on a page of that colour: (picture, each box's square in it)."""
    page = QWidget()
    qtbot.addWidget(page)
    page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    page.setStyleSheet(f"background: {page_colour};")
    row = QHBoxLayout(page)
    for box in boxes:
        row.addWidget(box)
    page.show()
    qtbot.waitExposed(page)
    picture = page.grab().toImage()
    squares = []
    for box in boxes:
        option = QStyleOptionButton()
        box.initStyleOption(option)
        square = box.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, option, box)
        squares.append(square.translated(box.pos()))
    return picture, squares


def colour_at(picture, x: float, y: float) -> QColor:
    ratio = picture.devicePixelRatio()
    return picture.pixelColor(int(x * ratio), int(y * ratio))


@pytest.mark.parametrize("theme", [Theme.LIGHT, Theme.DARK])
def test_an_unticked_box_stands_out_and_a_ticked_one_is_filled(qtbot, theme):
    manager = ThemeManager(QApplication.instance(), theme)
    manager.apply()
    t = manager.tokens
    for page_colour in (t.bg, t.surface):
        unticked, ticked, off = QCheckBox("Places"), QCheckBox("Photos"), QCheckBox("Notes")
        ticked.setChecked(True)
        off.setChecked(True)
        off.setEnabled(False)
        picture, (empty, filled, greyed) = drawn(qtbot, page_colour, unticked, ticked, off)
        edge = [
            colour_at(picture, x, y)
            for x in range(empty.left(), empty.right() + 1)
            for y in (empty.top(), empty.top() + 1, empty.bottom() - 1, empty.bottom())
        ]
        best = max(contrast(c, QColor(page_colour)) for c in edge)
        assert best >= 3, f"{theme.name} on {page_colour}: the box's edge is {best:.2f}:1"
        # inside a ticked box, clear of the tick (its lower left): the accent
        assert colour_at(picture, filled.left() + 4, filled.bottom() - 3) == QColor(t.accent)
        # a turned-off box still shows its tick, in grey (some pixel of the tick's colour)
        tick = QColor(t.text_3)
        assert any(
            colour_at(picture, x, y) == tick
            for x in range(greyed.left(), greyed.right())
            for y in range(greyed.top(), greyed.bottom())
        )
