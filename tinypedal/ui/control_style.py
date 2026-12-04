"""Application chrome inspired by a quiet, high-contrast race dashboard."""

from PySide2.QtGui import QColor
from ..theme import accent_color, foreground, readable_accent

def control_center_style(theme):
    accent = accent_color()
    ink = foreground(accent)
    hover = QColor(accent).lighter(120).name()
    dark = theme == "Dark"
    bg, panel, card = ("#0b0b0c", "#121213", "#19191b") if dark else ("#f3f1ee", "#ffffff", "#faf8f5")
    text, muted, border = ("#f5f3f0", "#a39d96", "#37312b") if dark else ("#2b2118", "#695b4e", "#d7cec3")
    accent_text = readable_accent(accent, bg)
    return """
        AppWindow { background: BG; }
        ControlCenter, ControlCenter QWidget { color: TEXT; font-family: 'Segoe UI'; font-size: 10pt; }
        ControlCenter QLabel { background: transparent; border: none; }
        ControlCenter #brand { font-size: 11pt; font-weight: 700; letter-spacing: 1px; }
        ControlCenter #pageTitle { font-size: 26pt; font-weight: 700; }
        ControlCenter #sectionTitle { font-size: 17pt; font-weight: 600; }
        ControlCenter #eyebrow { color: MUTED; font-size: 9pt; font-weight: 600; }
        ControlCenter #muted { color: MUTED; font-size: 9pt; }
        ControlCenter #topBar, ControlCenter #sidebar, ControlCenter #previewPanel {
            background: transparent; border: none; border-radius: 0px;
        }
        ControlCenter #topBar { border-bottom: 1px solid BORDER; }
        ControlCenter #sidebar { border-right: 1px solid BORDER; }
        ControlCenter #previewPanel { border-left: 1px solid BORDER; }
        ControlCenter QPushButton {
            background: CARD; border: 1px solid BORDER; border-radius: 6px;
            padding: 9px 14px; color: TEXT; min-height: 18px;
        }
        ControlCenter QPushButton:hover { border-color: ACCENT; background: BORDER; }
        ControlCenter QPushButton:focus, ControlCenter QLineEdit:focus { border: 1px solid ACCENT; }
        ControlCenter QPushButton:checked { color: ACCENT_TEXT; border-color: ACCENT; }
        ControlCenter ModuleControlItem QPushButton, ControlCenter HotkeyConfigItem QPushButton {
            padding: 0px 12px; margin: 0px; height: 28px;
            min-height: 28px; max-height: 28px; border-radius: 5px;
        }
        ControlCenter ModuleControlItem #buttonToggle { min-width: 36px; background: CARD; color: MUTED; border-radius: 14px; }
        ControlCenter ModuleControlItem #buttonToggle:checked {
            background: ACCENT; color: ACCENT_INK; border-color: ACCENT;
        }
        ControlCenter ModuleControlItem #buttonConfig { color: TEXT; }
        ControlCenter ModuleList > QListView::item,
        ControlCenter HotkeyList > QListView::item { padding: 0px 0px 0px 6px; }
        ControlCenter #primary { background: ACCENT; color: ACCENT_INK; font-weight: 600; border-color: ACCENT; }
        ControlCenter #primary:hover { background: ACCENT_HOVER; }
        ControlCenter #pageAction { padding: 8px 14px; }
        ControlCenter #pageAction::menu-indicator { image: none; width: 0px; }
        ControlCenter #navItem { text-align: left; border: none; border-left: 2px solid transparent; background: transparent; border-radius: 0px; padding: 12px; }
        ControlCenter #navItem:checked { background: transparent; color: ACCENT_TEXT; border-left: 2px solid ACCENT; }
        ControlCenter #overlayCard { background: transparent; border: none; border-bottom: 1px solid BORDER; border-left: 2px solid transparent; border-radius: 0px; }
        ControlCenter #overlayCard[selected="true"] { background: PANEL; border-left: 2px solid ACCENT; }
        ControlCenter #cardTitle { text-align: left; font-weight: 600; border: none; border-radius: 0px; background: transparent; }
        ControlCenter #overlayToggle { padding: 3px 10px; min-width: 28px; margin-right: 7px; border-radius: 12px; color: MUTED; }
        ControlCenter #overlayToggle:checked { background: ACCENT; color: ACCENT_INK; border-color: ACCENT; }
        ControlCenter QLineEdit { background: PANEL; border: 1px solid BORDER; border-radius: 6px; padding: 10px; color: TEXT; }
        ControlCenter QScrollArea, ControlCenter QScrollArea > QWidget > QWidget { background: transparent; border: none; }
        ControlCenter QSplitter::handle { background: transparent; width: 6px; }
        ControlCenter QSlider::groove:horizontal { background: BORDER; height: 2px; border-radius: 0px; }
        ControlCenter QSlider::sub-page:horizontal { background: ACCENT; border-radius: 0px; }
        ControlCenter QSlider::handle:horizontal { background: ACCENT; width: 12px; margin: -5px 0; border-radius: 6px; }
        ControlCenter QCheckBox { spacing: 9px; padding: 4px 0; }
        ControlCenter QCheckBox::indicator { width: 15px; height: 15px; border: 1px solid MUTED; border-radius: 3px; }
        ControlCenter QCheckBox::indicator:checked { background: ACCENT; border-color: ACCENT; }
        ControlCenter QScrollBar:vertical { background: transparent; width: 7px; margin: 0; }
        ControlCenter QScrollBar::handle:vertical { background: BORDER; border-radius: 0px; min-height: 24px; }
        ControlCenter QScrollBar::add-line:vertical, ControlCenter QScrollBar::sub-line:vertical { height: 0; }
        ControlCenter QScrollBar::add-page:vertical, ControlCenter QScrollBar::sub-page:vertical { background: transparent; }
        AppWindow QMenuBar { background: BG; color: MUTED; padding: 3px 16px; }
        AppWindow QMenuBar::item:selected { background: BORDER; color: TEXT; }
        AppWindow QStatusBar { background: BG; color: MUTED; border-top: 1px solid BORDER; padding: 4px 12px; }
        AppWindow QStatusBar QPushButton { color: MUTED; }
        UserConfig { background: PANEL; color: TEXT; }
        UserConfig QLabel { color: TEXT; padding: 3px; }
        UserConfig QScrollArea { border: 1px solid BORDER; border-radius: 0px; }
        UserConfig QLineEdit, UserConfig QComboBox { padding: 6px; border: 1px solid BORDER; border-radius: 4px; }
        UserConfig QPushButton { padding: 7px 12px; border: 1px solid BORDER; border-radius: 5px; }
    """.replace("ACCENT_TEXT", accent_text).replace("BG", bg).replace("PANEL", panel).replace("CARD", card).replace("TEXT", text).replace("MUTED", muted).replace("BORDER", border).replace("ACCENT_HOVER", hover).replace("ACCENT_INK", ink).replace("ACCENT", accent)
