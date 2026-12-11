"""Applies the light or dark theme, and follows Windows when set to System."""

from __future__ import annotations

from importlib import resources

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from wildlife.config.settings import Theme
from wildlife.ui.theme.style import ThicketStyle
from wildlife.ui.theme.stylesheet import build_palette, build_qss
from wildlife.ui.theme.tokens import DARK, FONT_UI, LIGHT, SIZE_BODY, Tokens, font_families


def add_bundled_fonts() -> list[int]:
    """Make the fonts shipped with Thicket available to Qt. Returns their ids."""
    ids = []
    for font in resources.files("wildlife.resources.fonts").iterdir():
        if font.name.endswith((".ttf", ".otf")):
            with resources.as_file(font) as path:
                font_id = QFontDatabase.addApplicationFont(str(path))
            if font_id >= 0:
                ids.append(font_id)
    return ids


def load_bundled_fonts() -> list[str]:
    """Make the fonts shipped with Thicket available to Qt. Returns their families."""
    return [f for i in add_bundled_fonts() for f in QFontDatabase.applicationFontFamilies(i)]


class ThemeManager(QObject):
    changed = Signal()  # widgets that draw their own colours (icons, charts) listen to this

    def __init__(self, app: QApplication, theme: Theme = Theme.SYSTEM) -> None:
        super().__init__(app)
        self._app, self._theme = app, theme
        self.tokens: Tokens = LIGHT
        # Fusion, a neutral base we fully control with the stylesheet, drawing checkboxes
        # in the theme's colours (style.py). The app owns it; kept here to update its colours.
        self._style = ThicketStyle()
        app.setStyle(self._style)
        self._font_ids = add_bundled_fonts()
        self._script: str | None = None
        self._families = font_families()
        self._set_app_font()
        app.styleHints().colorSchemeChanged.connect(self._on_system_scheme_changed)

    def _set_app_font(self) -> None:
        font = QFont(FONT_UI)
        font.setFamilies(self._families)
        font.setPixelSize(SIZE_BODY)
        # At 14 px, Qt's hinting (fitting letters to the pixel grid) squeezes these fonts'
        # bold strokes back to one pixel: their bold names had only 1.15-1.33 times the
        # ink of the regular ones (English bold: 1.7). Without it, 1.4-1.5 times. Only
        # where a region writes in them: elsewhere the letters stay exactly as they were.
        font.setHintingPreference(
            QFont.HintingPreference.PreferNoHinting
            if self._script
            else QFont.HintingPreference.PreferDefaultHinting
        )
        self._app.setFont(font)

    def set_script(self, script: str | None) -> None:
        """Fonts for a region writing Chinese, Japanese or Korean (domain.names.cjk_script:
        "ja", "zh-Hant"...; None for the rest): a Japanese name is then drawn in a Japanese
        font, in bold where it should be (tokens.font_families)."""
        if script == self._script:
            return
        self._script, self._families = script, font_families(script)
        self._forget_chosen_fonts()
        self._set_app_font()
        if self._app.styleSheet():  # already styled: again, with the new order
            self._app.setStyleSheet(build_qss(self.tokens, self._families))

    def _forget_chosen_fonts(self) -> None:
        """Qt keeps the fallback fonts it has chosen under the first font's name alone
        ("Segoe UI Variable Text"), so it would go on with the old order. Adding or
        removing a font empties that store: Thicket's own font is taken out and put back."""
        for font_id in self._font_ids:
            QFontDatabase.removeApplicationFont(font_id)
        self._font_ids = add_bundled_fonts()

    @property
    def theme(self) -> Theme:
        return self._theme

    def set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self.apply()

    def apply(self) -> None:
        hints = self._app.styleHints()
        if self._theme is Theme.SYSTEM:
            hints.unsetColorScheme()  # back to whatever Windows says
            dark = hints.colorScheme() == Qt.ColorScheme.Dark
        else:
            dark = self._theme is Theme.DARK
            # Also tells Windows to draw a matching (light/dark) title bar
            hints.setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
        tokens = DARK if dark else LIGHT
        if tokens is self.tokens and self._app.styleSheet():
            return
        self.tokens = self._style.tokens = tokens
        self._app.setPalette(build_palette(tokens))
        self._app.setStyleSheet(build_qss(tokens, self._families))
        self.changed.emit()

    def _on_system_scheme_changed(self, _scheme: Qt.ColorScheme) -> None:
        if self._theme is Theme.SYSTEM:
            self.apply()
