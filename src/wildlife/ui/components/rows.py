"""Reusable list rows and stat tiles."""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import date

import shiboken6
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from wildlife.context import AppContext
from wildlife.domain.counting import format_count
from wildlife.domain.dates import fmt_date
from wildlife.domain.models import Photo, Sighting
from wildlife.services.calendar import PastDay
from wildlife.ui.components.common import ElidedLabel
from wildlife.ui.components.visuals import plural, relative_day, rounded, swatch
from wildlife.ui.theme.icons import pixmap
from wildlife.ui.theme.manager import ThemeManager
from wildlife.ui.workers import run_in_background


class StatTile(QFrame):
    """A headline number. `small` type is for dates, which are longer than numbers."""

    def __init__(
        self, label: str, value: str, delta: str = "", good: bool = False, small: bool = False
    ) -> None:
        super().__init__()
        self.setObjectName("Tile")
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 16)
        v.setSpacing(4)
        top = QLabel(label)
        top.setObjectName("TileLabel")
        value_label = QLabel(value)
        value_label.setObjectName("TileValue")
        value_label.setProperty("small", small)
        v.addWidget(top)
        v.addWidget(value_label)
        if delta:
            d = QLabel(delta)
            d.setProperty("role", "deltaUp" if good else "delta")
            d.setWordWrap(True)
            v.addWidget(d)
        v.addStretch(1)


class RowButton(QFrame):
    """A clickable row: icon/thumbnail · title + meta · side text.

    A QFrame rather than a QPushButton: a button doesn't grow to fit a layout
    inside it, which made rows overlap. Keyboard: Tab to it, Enter/Space to open.

    `fit` is what happens to text that's too long: "elide" ends it in "…" (for names),
    "wrap" gives it more lines (for advice, which must be read whole), and "" widens the
    row."""

    clicked = Signal()

    def __init__(
        self,
        icon_pixmap: QPixmap | None,
        title: str,
        meta: str,
        side: str = "",
        on_click: Callable[[], None] | None = None,
        rich: bool = False,
        fit: str = "",
    ) -> None:
        super().__init__()
        self.setObjectName("RowButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 6, 6, 6)
        h.setSpacing(12)
        self.picture: QLabel | None = None
        if icon_pixmap is not None:
            self.picture = QLabel()
            self.picture.setPixmap(icon_pixmap)
            self.picture.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            h.addWidget(self.picture)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        t = ElidedLabel(title) if fit == "elide" else QLabel(title)
        t.setObjectName("RowTitle")
        if rich:
            t.setTextFormat(Qt.TextFormat.RichText)
        m = ElidedLabel(meta) if fit == "elide" else QLabel(meta)
        m.setObjectName("RowMeta")
        if fit == "wrap":
            t.setWordWrap(True)
            m.setWordWrap(True)
        for w in (t, m):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            texts.addWidget(w)
        h.addLayout(texts, 1)
        if side:
            s = QLabel(side)
            s.setObjectName("RowSide")
            s.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            s.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            h.addWidget(s)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)  # lets the stylesheet show :hover
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if on_click else Qt.FocusPolicy.NoFocus)
        if on_click:
            self.clicked.connect(on_click)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setAccessibleName(f"{title}, {meta}")

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
            return
        super().keyPressEvent(event)


def _cover(ctx: AppContext, s: Sighting) -> Photo | None:
    """The sighting's first photo."""
    photos = ctx.photos.for_sighting(s.id) if s.cover_photo else None
    return photos[0] if photos else None


def _picture(
    ctx: AppContext, theme: ThemeManager, photo: Photo | None, category_id: int, size: int
) -> QPixmap:
    """The photo as a rounded thumbnail if it's been made already, else the category's
    swatch (see _fetch_picture for the rest)."""
    thumb = ctx.photos.cached_thumbnail(photo, 256) if photo else None
    if thumb:
        return rounded(QPixmap(str(thumb)), size, 9)
    return swatch(ctx.catalogue.category(category_id), theme.tokens, size)


def _fetch_picture(ctx: AppContext, row: RowButton, photo: Photo | None, size: int) -> None:
    """A thumbnail not made yet is made in the background and swapped in when ready,
    so a list of many photographed sightings appears straight away."""
    if photo is None or ctx.photos.cached_thumbnail(photo, 256):
        return

    def ready(path) -> None:
        if path and shiboken6.isValid(row) and row.picture is not None:
            row.picture.setPixmap(rounded(QPixmap(str(path)), size, 9))

    run_in_background(lambda: ctx.photos.thumbnail(photo, 256), ready, lambda _e: None)


def _count_suffix(s: Sighting) -> str:
    if (s.count or 0) > 1 or s.count_qualifier.value != "exact":
        return f"  × {format_count(s.count, s.count_qualifier)}"
    return ""


def _where(s: Sighting) -> str:
    return s.where


def sighting_row(ctx: AppContext, theme: ThemeManager, s: Sighting, on_click) -> RowButton:
    category = ctx.catalogue.category(s.category_id)
    side = relative_day(s.observed_date, ctx.sightings._today()) + (
        f"\n{s.observed_time}" if s.observed_time else ""
    )
    photo = _cover(ctx, s)
    row = RowButton(
        _picture(ctx, theme, photo, s.category_id, 44),
        f"{s.display_name}{_count_suffix(s)}",
        f"{_where(s)} · {category.name}",
        side,
        lambda: on_click(s.id),
        fit="elide",
    )
    _fetch_picture(ctx, row, photo, 44)
    return row


FIRST_BADGES = {"lifer": "★ Lifer", "year": "★ First of the year"}


def day_row(
    ctx: AppContext, theme: ThemeManager, s: Sighting, mark: str | None, on_click
) -> RowButton:
    """A sighting within a day's list: time on the right, a badge for lifers and year firsts."""
    title = html.escape(f"{s.display_name}{_count_suffix(s)}")
    if mark in FIRST_BADGES:
        title += (
            f'&nbsp;&nbsp;<span style="color:{theme.tokens.accent}; font-weight:600;">'
            f"{FIRST_BADGES[mark]}</span>"
        )
    photo = _cover(ctx, s)
    row = RowButton(
        _picture(ctx, theme, photo, s.category_id, 40),
        title,
        f"{s.evidence.label} · {_where(s)}",
        s.observed_time or "–",
        lambda: on_click(s.id),
        rich=True,
    )
    _fetch_picture(ctx, row, photo, 40)
    return row


PAST_DAY_NAMES = 3  # species named in a row of the "On this day" card


def past_day_text(past: PastDay, today: date) -> tuple[str, str]:
    """("2025 · 1 year ago", "12 sightings, 8 species: Kingfisher ★, Robin, Wren and 5
    more · Minsmere"). A day that isn't today's date has its own date in the title."""
    s = past.summary
    same_date = (s.day.month, s.day.day) == (today.month, today.day)
    title = str(s.day.year) if same_date else fmt_date(s.day, "medium")
    names = [
        f"{name} ★" if i < s.lifers else name for i, name in enumerate(s.names[:PAST_DAY_NAMES])
    ]
    more = s.species - len(names)
    listed = ", ".join(names)
    if more:
        listed += f" and {more:,} more"
    elif len(names) > 1:
        listed = ", ".join(names[:-1]) + f" and {names[-1]}"
    seen = plural(s.sightings, "sighting")
    if s.species > 1:
        seen += f", {s.species:,} species"
    where = ""
    if past.place:
        others = past.places - 1
        where = f" · {past.place}" + (f" and {plural(others, 'other place')}" if others else "")
    return f"{title} · {plural(past.years_ago, 'year')} ago", f"{seen}: {listed}{where}"


def past_day_row(
    ctx: AppContext, theme: ThemeManager, past: PastDay, today: date, on_click
) -> RowButton:
    """An earlier year's row on the "On this day" card."""
    photo = ctx.photos.get(past.photo_id) if past.photo_id is not None else None
    title, meta = past_day_text(past, today)
    row = RowButton(
        _picture(ctx, theme, photo, past.summary.category_ids[0], 44),
        title,
        meta,
        "›",
        lambda: on_click(past.summary.day),
        fit="elide",
    )
    _fetch_picture(ctx, row, photo, 44)
    return row


def attention_row(
    theme: ThemeManager,
    icon_name: str,
    title: str,
    meta: str,
    tone: str,
    on_click: Callable[[], None] | None,
) -> RowButton:
    t = theme.tokens
    colour = {"warning": t.warning, "good": t.good_text}.get(tone, t.text_2)
    return RowButton(
        pixmap(icon_name, colour, 20),
        title,
        meta,
        "›" if on_click else "",
        on_click,
        fit="wrap",
    )
