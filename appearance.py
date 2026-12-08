from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPalette
from PySide6.QtWidgets import QApplication


ASSETS = Path(__file__).resolve().parent / "assets"
PALETTES = {
    "light": {
        "background": "#f3f5fa", "surface": "#ffffff", "border": "#d9e0ed",
        "text": "#162138", "muted": "#64718a", "control": "#edf1f8", "hover": "#e0e7f4",
        "accent": "#263bc9", "accent_hover": "#1c2da5", "on_accent": "#ffffff",
        "selection": "#dfe6ff", "error": "#a12436",
    },
    "dark": {
        "background": "#111725", "surface": "#1b2436", "border": "#3e4b65",
        "text": "#edf2ff", "muted": "#a6b3cd", "control": "#28334a", "hover": "#344361",
        "accent": "#aabaff", "accent_hover": "#becaff", "on_accent": "#151e36",
        "selection": "#3c4c78", "error": "#ffa9b4",
    },
}


def _stylesheet(c: dict[str, str]) -> str:
    return f"""
        QMainWindow, QDialog {{ background: {c['background']}; }}
        QFrame#card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}
        QFrame#divider {{ background: {c['border']}; }}
        QFrame#avatar {{ border: 1px solid {c['muted']}; border-radius: 38px; }}
        QLabel#brand {{ font-size: 41px; font-weight: bold; }}
        QLabel#heading {{ font-size: 23px; font-weight: bold; }}
        QLabel#problem {{ font-size: 29px; font-weight: bold; }}
        QLabel#error {{ color: {c['error']}; }}
        QGroupBox {{ border: 1px solid {c['border']}; border-radius: 10px; margin-top: 9px; font-weight: bold; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; background: {c['surface']}; }}
        QDialog QGroupBox::title {{ background: {c['background']}; }}
        QPushButton, QToolButton {{
            background: {c['control']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 5px 10px;
        }}
        QPushButton:hover, QToolButton:hover {{ background: {c['hover']}; }}
        QPushButton:focus, QToolButton:focus {{ border-color: {c['accent']}; }}
        QPushButton:disabled {{ color: {c['muted']}; }}
        QToolButton#roundAction {{ border-radius: 16px; padding: 0; }}
        QPushButton#theme {{ background: #e6ecff; border-color: #aab7dc; color: #172341; text-align: left; }}
        QPushButton#theme:hover {{ background: #dbe5ff; }}
        QPushButton#theme:focus {{ border-color: #344a88; }}
        QPushButton#timeOption {{ background: {c['surface']}; padding: 3px 4px; }}
        QPushButton#timeOption:checked {{ background: {c['selection']}; border-color: {c['accent']}; }}
        QPushButton#play {{
            background: {c['accent']}; border-color: {c['accent']}; color: {c['on_accent']};
            border-radius: 12px; font-size: 17px; font-weight: bold;
        }}
        QPushButton#play:hover {{ background: {c['accent_hover']}; }}
        QPushButton#play:focus {{ border-color: {c['text']}; }}
        QLineEdit, QComboBox {{
            background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 7px; padding: 5px 8px;
        }}
        QLineEdit:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
        QRadioButton {{ spacing: 7px; font-size: 14px; }}
        QRadioButton::indicator {{
            width: 10px; height: 10px; border: 1px solid {c['muted']}; border-radius: 6px; background: {c['surface']};
        }}
        QRadioButton::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
        QProgressBar {{ background: {c['control']}; border: 1px solid {c['border']}; border-radius: 3px; }}
        QProgressBar::chunk {{ background: {c['accent']}; }}
        QToolTip {{
            background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 7px;
        }}
    """


class Appearance:
    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._mode = "light"
        app.setStyle("Fusion")
        app.setEffectEnabled(Qt.UIEffect.UI_AnimateTooltip, False)
        app.setEffectEnabled(Qt.UIEffect.UI_FadeTooltip, False)
        font_id = QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / "GoogleSans-Regular.ttf"))
        if font_id >= 0:
            QFontDatabase.addApplicationFont(str(ASSETS / "fonts" / "GoogleSans-Bold.ttf"))
            app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], 9))

        self.logo = QIcon(str(ASSETS / "logo-mark.png"))
        app.setWindowIcon(QIcon(str(ASSETS / "window.ico")))
        self._theme_icons = {
            "light": QIcon(str(ASSETS / "icons" / "moon.png")),
            "dark": QIcon(str(ASSETS / "icons" / "sun.png")),
        }
        self._action_icons = {
            mode: {name: QIcon(str(ASSETS / "icons" / f"{name}-{mode}.png")) for name in ("info", "settings")}
            for mode in PALETTES
        }
        self._styles = {mode: _stylesheet(colors) for mode, colors in PALETTES.items()}
        self._apply()

    @property
    def switch_icon(self) -> QIcon:
        return self._theme_icons[self._mode]

    @property
    def switch_label(self) -> str:
        return "Dark mode" if self._mode == "light" else "Light mode"

    def action_icon(self, name: str) -> QIcon:
        return self._action_icons[self._mode][name]

    def toggle(self) -> None:
        self._mode = "dark" if self._mode == "light" else "light"
        self._apply()

    def _apply(self) -> None:
        colors = PALETTES[self._mode]
        roles = QPalette.ColorRole
        palette = self._app.style().standardPalette()
        for role, name in (
            (roles.Window, "background"), (roles.Base, "surface"),
            (roles.WindowText, "text"), (roles.Text, "text"), (roles.ButtonText, "text"),
            (roles.Button, "control"), (roles.Mid, "border"),
            (roles.Highlight, "selection"), (roles.HighlightedText, "text"),
            (roles.ToolTipBase, "surface"), (roles.ToolTipText, "text"),
        ):
            palette.setColor(role, QColor(colors[name]))
        self._app.setPalette(palette)
        self._app.setStyleSheet(self._styles[self._mode])
