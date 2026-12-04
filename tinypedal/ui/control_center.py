"""Overlay control center: navigation, expandable cards, and a live preview."""

from PySide2.QtCore import Qt, QTimer
from PySide2.QtGui import QColor, QIcon
from PySide2.QtWidgets import (
    QButtonGroup, QCheckBox, QColorDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from .. import app_signal, cfg, mctrl, octrl, wctrl
from ..constant import CONFIG, FILE
from ..theme import DEFAULT_ACCENT, accent_color, foreground, normalize_accent
from ._common import UIScaler
from .config import UserConfig
from .hotkey_view import HotkeyList
from .menu import APIMenu, ConfigMenu, ToolsMenu
from .module_view import ModuleList
from .notification import NotifyBar
from .overlay_controls import AppearanceActions, Preview
from .pace_notes_view import PaceNotesControl
from .preset_view import PresetList
from .spectate_view import SpectateList


def label(text, role=""):
    widget = QLabel(text)
    widget.setObjectName(role)
    widget.setWordWrap(True)
    return widget


def button(text, callback, role=""):
    widget = QPushButton(text.replace("&", "&&"))
    widget.setObjectName(role)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(callback)
    return widget


def page_action(title, callback, menu=None):
    """Compact navigation action with a label and a trailing arrow."""
    entry = button("", callback, "pageAction")
    entry.setAccessibleName(title)
    entry.setFixedWidth(UIScaler.pixel(340))
    row = QHBoxLayout(entry)
    row.setContentsMargins(UIScaler.pixel(14), 0, UIScaler.pixel(14), 0)
    title_label = QLabel(title)
    title_label.setAttribute(Qt.WA_TransparentForMouseEvents)
    arrow = QLabel("▾" if menu else "→")
    arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
    row.addWidget(title_label, 1)
    row.addWidget(arrow)
    if menu:
        entry.setMenu(menu)
    return entry


class OverlayWorkspace(AppearanceActions, QWidget):
    """Use the same appearance actions as the standalone editor."""

    def __init__(self, parent):
        super().__init__(parent)
        self.control = wctrl
        self.name = ""
        self.opts = None
        self.cards = {}
        self.only_enabled = False
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter)

        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(0, 0, 16, 0)
        toolbar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find an overlay…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_cards)
        toolbar.addWidget(self.search, 1)
        self.active_filter = button("Enabled only", self.toggle_filter)
        self.active_filter.setCheckable(True)
        toolbar.addWidget(self.active_filter)
        center_layout.addLayout(toolbar)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.card_container = QWidget()
        self.card_layout = QVBoxLayout(self.card_container)
        self.card_layout.setContentsMargins(0, 4, 4, 0)
        self.card_layout.setSpacing(10)
        self.scroll.setWidget(self.card_container)
        center_layout.addWidget(self.scroll, 1)
        self.empty = label("No matching overlays.", "muted")
        center_layout.addWidget(self.empty)

        self.details = QWidget()
        details = QVBoxLayout(self.details)
        details.setContentsMargins(14, 4, 14, 14)
        details.setSpacing(10)
        self.enabled = QCheckBox("Show this overlay")
        self.enabled.clicked.connect(self.toggle)
        details.addWidget(self.enabled)
        details.addWidget(label("SIZE & APPEARANCE", "eyebrow"))
        self.width_bar, self.width_value = self.add_slider(details, "Width", 25, 400)
        self.height_bar, self.height_value = self.add_slider(details, "Height", 25, 400)
        self.alpha_bar, self.alpha_value = self.add_slider(details, "Background opacity", 0, 100)
        for slider in (self.width_bar, self.height_bar):
            slider.setTracking(True)
            slider.valueChanged.connect(self.resize_widget)
        self.alpha_bar.sliderMoved.connect(self.preview_opacity)
        self.alpha_bar.valueChanged.connect(self.set_opacity)
        details.addWidget(button("More settings  →", self.open_settings), 0, Qt.AlignLeft)

        preview_panel = QFrame()
        preview_panel.setObjectName("previewPanel")
        preview_panel.setMinimumWidth(290)
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(18, 20, 18, 20)
        preview_layout.setSpacing(14)
        preview_layout.addWidget(label("LIVE PREVIEW", "eyebrow"))
        self.heading = label("Select an overlay", "sectionTitle")
        preview_layout.addWidget(self.heading)
        self.preview = Preview(self)
        self.preview.setMinimumSize(250, 220)
        preview_layout.addWidget(self.preview, 1)
        self.unlocked = QCheckBox("Unlock overlays to move && resize")
        self.unlocked.clicked.connect(self.toggle_lock)
        preview_layout.addWidget(self.unlocked)
        self.preset_caption = label("", "muted")
        preview_layout.addWidget(self.preset_caption)
        preview_scroll = QScrollArea()
        preview_scroll.setWidgetResizable(True)
        preview_scroll.setFrameShape(QFrame.NoFrame)
        preview_scroll.setMinimumWidth(290)
        preview_scroll.setWidget(preview_panel)
        splitter.addWidget(center)
        splitter.addWidget(preview_scroll)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setChildrenCollapsible(False)
        self.rebuild()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_preview)
        self.timer.start(300)
        app_signal.refresh.connect(self.refresh)

    def rebuild(self):
        self.details.setParent(self)
        self.details.hide()
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.cards.clear()
        names = sorted(self.control.names, key=lambda n: (not cfg.user.setting[n]["enable"], self.title(n)))
        for name in names:
            card = QFrame()
            card.setObjectName("overlayCard")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(3, 3, 3, 3)
            row = QHBoxLayout()
            select = button(self.title(name), lambda checked=False, n=name: self.select_name(n), "cardTitle")
            row.addWidget(select, 1)
            toggle = button("", lambda checked=False, n=name: self.toggle_card(n), "overlayToggle")
            toggle.setCheckable(True)
            toggle.setAccessibleName("Enable " + self.title(name))
            row.addWidget(toggle)
            layout.addLayout(row)
            self.card_layout.addWidget(card)
            self.cards[name] = (card, toggle)
        self.card_layout.addStretch(1)
        if names:
            self.select_name(self.name if self.name in names else names[0])
        self.refresh()

    def select_name(self, name):
        self.name = name
        self.opts = cfg.user.setting[name]
        self.cards[name][0].layout().addWidget(self.details)
        self.details.show()
        self.heading.setText(self.title(name))
        self.enabled.setChecked(self.opts["enable"])
        for slider, readout, key in ((self.width_bar, self.width_value, "stretch_width"),
                                     (self.height_bar, self.height_value, "stretch_height"),
                                     (self.alpha_bar, self.alpha_value, "opacity")):
            value = round(100 * self.opts[key])
            slider.blockSignals(True)
            slider.setValue(value)
            slider.blockSignals(False)
            readout.setText(f"{value}%")
        self.preview.zoom = None
        for card_name, (card, _) in self.cards.items():
            card.setProperty("selected", card_name == name)
            card.style().unpolish(card)
            card.style().polish(card)
        self.update_preview()

    def toggle_card(self, name):
        self.control.toggle(name)
        app_signal.refresh.emit(True)

    def toggle(self):
        self.toggle_card(self.name)

    def toggle_filter(self):
        self.only_enabled = self.active_filter.isChecked()
        self.filter_cards()

    def filter_cards(self):
        query = self.search.text().strip().casefold()
        visible = []
        for name, (card, _) in self.cards.items():
            show = query in self.title(name).casefold() and (not self.only_enabled or cfg.user.setting[name]["enable"])
            card.setVisible(show)
            if show:
                visible.append(name)
        self.empty.setVisible(not visible)
        if visible and self.name not in visible:
            self.select_name(visible[0])

    def refresh(self, *_):
        if self.name and self.opts is not cfg.user.setting[self.name]:
            self.select_name(self.name)
        for name, (_, toggle) in self.cards.items():
            enabled = cfg.user.setting[name]["enable"]
            toggle.setChecked(enabled)
            toggle.setText("ON" if enabled else "OFF")
            title = self.cards[name][0].findChild(QPushButton, "cardTitle")
            title.setText(self.title(name).replace("&", "&&"))
        if self.opts is not None:
            self.enabled.setChecked(self.opts["enable"])
            if not self.alpha_bar.isSliderDown():
                value = round(100 * self.opts["opacity"])
                self.alpha_bar.blockSignals(True)
                self.alpha_bar.setValue(value)
                self.alpha_bar.blockSignals(False)
                self.alpha_value.setText(f"{value}%")
        caption = ""
        if cfg.filename.setting in cfg.user.filelock:
            caption = "Locked preset - Changes last for this session only"
        self.preset_caption.setText(caption)
        self.preset_caption.setVisible(bool(caption))
        self.filter_cards()

    def update_preview(self):
        if not self.name:
            return
        if self.opts is not cfg.user.setting[self.name]:
            self.refresh()
            return
        self.unlocked.setChecked(not cfg.overlay["fixed_position"])
        for slider, readout, key in ((self.width_bar, self.width_value, "stretch_width"),
                                     (self.height_bar, self.height_value, "stretch_height")):
            if not slider.isSliderDown():
                value = round(100 * self.opts[key])
                slider.blockSignals(True)
                slider.setValue(value)
                slider.blockSignals(False)
                readout.setText(f"{value}%")
        widget = self.control.active_modules.get(self.name)
        self.preview.image = widget.grab() if widget is not None else None
        self.preview.zoom = None  # Fit again when the panel or overlay is resized.
        self.preview.update()

    def open_settings(self):
        name = self.name
        dialog = UserConfig(self, name, cfg.filename.setting, self.control.type_id,
                            cfg.user.setting, cfg.default.setting,
                            lambda: self.reload_selected(name))
        dialog.open()

    def reload_selected(self, name):
        self.control.reload(name)
        app_signal.refresh.emit(True)


class ControlCenter(QWidget):
    """Main navigation; preserve notification and tray navigation entry points."""

    def __init__(self, parent):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 12)
        root.setSpacing(18)
        top = QFrame()
        top.setObjectName("topBar")
        top_layout = QHBoxLayout(top)
        top_layout.setContentsMargins(20, 12, 20, 12)
        logo = QLabel()
        logo.setAccessibleName("TinyPedal logo")
        logo_size = UIScaler.pixel(28)
        logo.setPixmap(QIcon(FILE.IMAGE_TINYPEDAL).pixmap(logo_size, logo_size))
        logo.setFixedSize(logo_size, logo_size)
        top_layout.addWidget(logo)
        top_layout.addSpacing(UIScaler.pixel(6))
        brand = label("Tiny Pedal  /  PRETTIFY", "brand")
        brand.setWordWrap(False)
        top_layout.addWidget(brand)
        top_layout.addStretch()
        self.preset = button("", self.select_preset_tab)
        top_layout.addWidget(self.preset)
        self.theme_toggle = button("", parent.statusBar().toggle_color_theme)
        top_layout.addWidget(self.theme_toggle)
        settings = button("Settings", lambda: self.select_page(6))
        top_layout.addWidget(settings)
        root.addWidget(top)

        hero = QHBoxLayout()
        titles = QVBoxLayout()
        self.page_title = label("Overlays", "pageTitle")
        titles.addWidget(self.page_title)
        hero.addLayout(titles, 1)
        self.lock = button("", self.toggle_lock)
        self.lock.setCheckable(True)
        hero.addWidget(self.lock)
        self.preview_button = button("", self.toggle_preview, "primary")
        self.preview_button.setToolTip("Show enabled overlays outside a driving session by turning off Auto Hide.")
        hero.addWidget(self.preview_button)
        root.addLayout(hero)

        body = QHBoxLayout()
        body.setSpacing(20)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(165)
        nav = QVBoxLayout(sidebar)
        nav.setContentsMargins(10, 18, 10, 12)
        nav.addWidget(label("WORKSPACE", "eyebrow"))
        self.navigation = QButtonGroup(self)
        self.pages = QStackedWidget()
        pages = [OverlayWorkspace(self), ModuleList(self, mctrl), PresetList(self),
                 SpectateList(self), PaceNotesControl(self), HotkeyList(self),
                 self.settings_page(parent), self.tools_page(parent)]
        self.titles = ["Overlays", "Modules", "Presets", "Spectate", "Pace notes", "Shortcuts", "Settings", "Tools"]
        for index, (title, page) in enumerate(zip(self.titles, pages)):
            self.pages.addWidget(page)
            entry = button(title, lambda checked=False, i=index: self.select_page(i), "navItem")
            entry.setCheckable(True)
            self.navigation.addButton(entry, index)
            nav.addWidget(entry)
        nav.addStretch()
        body.addWidget(sidebar)
        body.addWidget(self.pages, 1)
        root.addLayout(body, 1)
        notify = NotifyBar(self)
        notify.presetlocked.clicked.connect(self.select_preset_tab)
        notify.spectate.clicked.connect(self.select_spectate_tab)
        notify.pacenotes.clicked.connect(self.select_pacenotes_tab)
        notify.hotkey.clicked.connect(self.select_hotkey_tab)
        parent.statusBar().addWidget(notify.hotkey)
        parent.statusBar().addWidget(notify.spectate)
        app_signal.updates.connect(notify.updates.checking)
        app_signal.refresh.connect(notify.refresh)
        for page in pages[1:6]:
            app_signal.refresh.connect(page.refresh)
        root.addWidget(notify)
        app_signal.refresh.connect(self.refresh)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(600)
        self.select_page(0)
        self.refresh()

    def settings_page(self, parent):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(8)
        layout.addWidget(label("Accent color", "eyebrow"))
        color_row = QWidget()
        color_row.setFixedWidth(UIScaler.pixel(340))
        color_layout = QHBoxLayout(color_row)
        color_layout.setContentsMargins(0, 0, 0, 8)
        self.accent_input = QLineEdit(accent_color())
        self.accent_input.setMaxLength(7)
        self.accent_input.setAccessibleName("Accent color hex code")
        self.accent_input.setToolTip("#RRGGBB")
        self.accent_input.editingFinished.connect(self.apply_accent_input)
        self.accent_choose = button("Choose…", self.choose_accent)
        color_layout.addWidget(self.accent_input, 1)
        color_layout.addWidget(self.accent_choose)
        color_layout.addWidget(button("Reset", lambda: self.set_accent(DEFAULT_ACCENT)))
        layout.addWidget(color_row, 0, Qt.AlignLeft)
        menu = ConfigMenu("Settings", parent)
        for title, callback in (
            ("Application", menu.open_config_application),
            ("Units", menu.open_config_units),
            ("Fonts", menu.open_config_font),
            ("Notifications", menu.open_config_notification),
            ("Compatibility", menu.open_config_compatibility),
            ("Files & folders", menu.open_config_userpath),
        ):
            layout.addWidget(page_action(title, callback), 0, Qt.AlignLeft)
        telemetry = page_action("Game connection", lambda: None, APIMenu("Game connection", parent))
        layout.addWidget(telemetry, 0, Qt.AlignLeft)
        return page

    def apply_accent_input(self):
        if not self.set_accent(self.accent_input.text()):
            self.accent_input.setText(accent_color())

    def choose_accent(self):
        selected = QColorDialog.getColor(QColor(accent_color()), self, "Accent color")
        if selected.isValid():
            self.set_accent(selected.name())

    def set_accent(self, value):
        color = normalize_accent(value)
        if color is None:
            return False
        cfg.application["accent_color"] = color
        cfg.save(config_type=CONFIG.TYPE_CONFIG)
        app_signal.refresh.emit(True)
        # Paint existing overlays again without reloading or moving them.
        for host in wctrl.active_modules.values():
            host.update()
            for child in host.findChildren(QWidget):
                child.update()
        return True

    def tools_page(self, parent):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignTop)
        layout.setSpacing(8)
        menu = ToolsMenu("Tools", parent)
        for action in menu.actions():
            if action.isSeparator():
                continue
            entry = page_action(action.text(), action.trigger, action.menu())
            layout.addWidget(entry, 0, Qt.AlignLeft)
        return page

    def select_page(self, index):
        self.pages.setCurrentIndex(index)
        self.navigation.button(index).setChecked(True)
        self.page_title.setText(self.titles[index])

    def select_preset_tab(self):
        self.select_page(2)

    def select_spectate_tab(self):
        self.select_page(3)

    def select_pacenotes_tab(self):
        self.select_page(4)

    def select_hotkey_tab(self):
        self.select_page(5)

    def toggle_lock(self):
        octrl.toggle.lock()
        self.refresh()

    def toggle_preview(self):
        octrl.toggle.hide()
        self.refresh()

    def refresh(self, *_):
        color = accent_color()
        next_theme = "Light" if cfg.application["window_color_theme"] == "Dark" else "Dark"
        self.theme_toggle.setText(next_theme + " mode")
        self.theme_toggle.setToolTip("Switch to " + next_theme.lower() + " mode")
        self.theme_toggle.setAccessibleName("Switch to " + next_theme.lower() + " mode")
        if not self.accent_input.hasFocus():
            self.accent_input.setText(color)
        self.accent_choose.setStyleSheet(f"background:{color};color:{foreground(color)}")
        self.preset.setText("Preset: " + cfg.filename.setting.rsplit(".", 1)[0] + "  ▾")
        locked = cfg.overlay["fixed_position"]
        self.lock.setChecked(locked)
        self.lock.setText("Locked" if locked else "Lock layout")
        self.preview_button.setText("Preview overlays" if cfg.overlay["auto_hide"] else "End preview")
