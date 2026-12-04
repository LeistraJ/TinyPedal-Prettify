"""Qt integration checks. Run in a fresh Python process with PySide2 installed.

Uses temporary settings, never a user's profile. Telemetry may connect to a
running game. Set TINYPEDAL_UI_ARTIFACTS to capture window previews.
"""

import copy
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


class ControlCenterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path(__file__).resolve().parents[1]
        sys.path[:0] = [str(cls.source), str(cls.source / "thirdparty")]
        cls.temp = tempfile.TemporaryDirectory(prefix="tinypedal-ui-")
        cls.work = Path(cls.temp.name)
        cls.previous_cwd = os.getcwd()
        cls.env = patch.dict(os.environ, {"APPDATA": str(cls.work), "PYSIDE_OVERRIDE": "2"})
        cls.env.start()
        os.chdir(str(cls.work))
        shutil.copytree(cls.source / "packaging" / "settings", cls.work / "settings")
        shutil.copytree(cls.source / "images", cls.work / "images")
        profile = cls.work / "TinyPedal"
        profile.mkdir()
        (profile / "config.json").write_text(json.dumps({"application": {
            "check_for_updates_on_startup": False, "minimize_to_tray": False,
            "enable_high_dpi_scaling": False,
        }}))
        import tinypedal
        cls.tp = tinypedal
        tinypedal.start(0, False)
        from PySide2.QtWidgets import QApplication
        from tinypedal.ui.app import AppWindow
        cls.app = QApplication.instance()
        cls.window = next(w for w in cls.app.topLevelWidgets() if isinstance(w, AppWindow))
        cls.center = cls.window.centralWidget()
        cls.workspace = cls.center.pages.widget(0)
        cls.app.processEvents()

    @classmethod
    def tearDownClass(cls):
        cls.tp.cfg.save(0)
        while cls.tp.cfg.is_saving:
            time.sleep(0.01)
        cls.window.quit_app()
        cls.app.processEvents()
        os.chdir(cls.previous_cwd)
        cls.env.stop()
        cls.temp.cleanup()

    def test_01_navigation_and_window_sizes(self):
        for index in range(self.center.pages.count()):
            self.center.navigation.button(index).click()
            self.assertEqual(self.center.pages.currentIndex(), index)
        self.center.select_preset_tab()
        self.assertEqual(self.center.pages.currentIndex(), 2)
        self.center.select_hotkey_tab()
        self.assertEqual(self.center.pages.currentIndex(), 5)
        self.center.select_page(0)
        from PySide2.QtCore import Qt
        self.assertTrue(self.window.windowFlags() & Qt.WindowMaximizeButtonHint)
        for width, height in ((980, 680), (1280, 840)):
            self.window.resize(width, height)
            self.app.processEvents()
            self.assertLessEqual(self.workspace.width(), self.window.width())
            self.assertGreaterEqual(self.workspace.preview.width(), 250)
            artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
            if artifacts:
                Path(artifacts).mkdir(parents=True, exist_ok=True)
                self.window.grab().save(str(Path(artifacts) / f"control-center-{width}.png"))

    def test_02_filter_toggle_and_persistence(self):
        ws, cfg = self.workspace, self.tp.cfg
        ws.search.setText("input telemetry")
        self.assertEqual(ws.name, "trailing")
        self.assertFalse(ws.cards["trailing"][0].isHidden())
        ws.search.setText("no-such-overlay")
        self.assertFalse(ws.empty.isHidden())
        ws.search.clear()
        ws.select_name("trailing")
        initial = cfg.user.setting["trailing"]["enable"]
        ws.cards["trailing"][1].click()
        self.assertEqual(cfg.user.setting["trailing"]["enable"], not initial)
        ws.cards["trailing"][1].click()
        self.assertEqual(cfg.user.setting["trailing"]["enable"], initial)
        ws.active_filter.click()
        for name, (card, _) in ws.cards.items():
            self.assertEqual(not card.isHidden(), bool(cfg.user.setting[name]["enable"]))
        ws.active_filter.click()
        ws.select_name("trailing")
        ws.width_bar.setValue(112)
        ws.height_bar.setValue(108)
        ws.alpha_bar.setValue(65)
        self.assertEqual(ws.opts["stretch_width"], 1.12)
        self.assertEqual(ws.opts["stretch_height"], 1.08)
        self.assertEqual(ws.opts["opacity"], 0.65)
        cfg.save(0)
        while cfg.is_saving:
            time.sleep(0.01)
        saved = json.loads((self.work / "settings" / cfg.filename.setting).read_text())
        self.assertEqual(saved["trailing"]["stretch_width"], 1.12)
        self.assertEqual(saved["trailing"]["opacity"], 0.65)
        self.assertIsNotNone(ws.preview.image)

    def test_03_lock_and_preview(self):
        cfg = self.tp.cfg
        original = cfg.overlay["fixed_position"]
        self.center.lock.click()
        self.assertEqual(cfg.overlay["fixed_position"], not original)
        self.workspace.update_preview()
        self.assertEqual(self.workspace.unlocked.isChecked(), original)
        self.center.lock.click()
        original = cfg.overlay["auto_hide"]
        self.center.preview_button.click()
        self.assertEqual(cfg.overlay["auto_hide"], not original)
        self.center.preview_button.click()

    def test_04_settings_categories_and_invalid_save(self):
        from tinypedal.ui.config import UserConfig
        cfg = self.tp.cfg
        dialog = UserConfig(self.workspace, "trailing", cfg.filename.setting,
                            self.tp.wctrl.type_id, cfg.user.setting, cfg.default.setting,
                            lambda: self.tp.wctrl.reload("trailing"))
        dialog.show()
        self.app.processEvents()
        for category in ("Appearance", "Layout", "Behavior", "Advanced", "All settings"):
            dialog.category.setCurrentText(category)
            for key, row in dialog.option_rows.items():
                editor = dialog.layout_option.itemAtPosition(row, 1).widget()
                self.assertEqual(not editor.isHidden(), category == "All settings" or dialog.setting_category(key) == category)
        dialog.edit_search.setText("stretch_width")
        self.assertFalse(dialog.option_edit["stretch_width"].isHidden())
        dialog.edit_search.setText("nonexistent setting")
        self.assertFalse(dialog.search_empty.isHidden())
        dialog.edit_search.clear()
        original = copy.deepcopy(cfg.user.setting["trailing"])
        dialog.option_edit["stretch_width"].setText("1.25")
        dialog.option_edit["stretch_height"].setText("")
        with patch.object(type(dialog), "value_error_message") as warning:
            dialog.saving()
            warning.assert_called_once()
        self.assertEqual(cfg.user.setting["trailing"], original)
        self.assertTrue(dialog.isVisible())
        dialog.option_edit["stretch_height"].setText("1.15")
        self.assertTrue(dialog.save_setting())
        self.assertEqual(cfg.user.setting["trailing"]["stretch_width"], 1.25)
        artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
        if artifacts:
            self.app.processEvents()
            dialog.grab().save(str(Path(artifacts) / "settings.png"))
        dialog.close()
        self.app.processEvents()
        from PySide2.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def test_05_preset_reload_and_locked_notice(self):
        cfg, ws = self.tp.cfg, self.workspace
        old_options = ws.opts
        new_name = "UI Test.json"
        shutil.copyfile(self.work / "settings" / cfg.filename.setting, self.work / "settings" / new_name)
        cfg.set_next_to_load(new_name)
        self.window.reload_preset(True)
        self.app.processEvents()
        self.assertEqual(cfg.filename.setting, new_name)
        self.assertIsNot(ws.opts, old_options)
        self.assertIs(ws.opts, cfg.user.setting[ws.name])
        self.assertTrue(ws.isVisible())
        self.assertIn("UI Test", self.center.preset.text())
        cfg.user.filelock[new_name] = True
        ws.refresh()
        self.assertIn("session only", ws.preset_caption.text())
        cfg.user.filelock.pop(new_name)

    def test_06_legacy_editor_and_light_theme(self):
        from tinypedal.ui.overlay_controls import OverlayControls
        dialog = OverlayControls(self.workspace, self.tp.wctrl, "trailing")
        dialog.show()
        self.app.processEvents()
        self.assertEqual(dialog.name, "trailing")
        dialog.update_preview()
        self.assertIsNotNone(dialog.preview.image)
        dialog.close()
        self.window.statusBar().toggle_color_theme()
        self.app.processEvents()
        self.assertEqual(self.window.last_style, "Light")
        self.window.statusBar().toggle_color_theme()
        self.assertEqual(self.window.last_style, "Dark")

    def test_07_list_buttons_fit_rows(self):
        from PySide2.QtWidgets import QPushButton
        for index, list_name in ((1, "listbox_module"), (5, "listbox_hotkey")):
            self.center.select_page(index)
            self.app.processEvents()
            listing = getattr(self.center.pages.widget(index), list_name)
            for row in range(listing.count()):
                item = listing.item(row)
                widget = listing.itemWidget(item)
                buttons = widget.findChildren(QPushButton)
                if not buttons:
                    continue
                self.assertGreaterEqual(listing.visualItemRect(item).height(), widget.sizeHint().height())
                for control in buttons:
                    self.assertGreaterEqual(control.height(), control.sizeHint().height())
                    self.assertTrue(widget.rect().contains(control.geometry()),
                                    (index, row, widget.rect(), widget.sizeHint(), widget.minimumSizeHint(), control.geometry(), control.sizeHint(), control.minimumSize(), control.text()))
            artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
            if artifacts:
                self.window.grab().save(str(Path(artifacts) / f"aligned-{index}.png"))

    def test_08_shared_accent_changes_only_decoration(self):
        from PySide2.QtGui import QPalette
        from tinypedal.theme import foreground
        from tinypedal.widget import _race_panels as panels
        cfg = self.tp.cfg
        before = copy.deepcopy(cfg.user.setting)
        hosts = dict(self.tp.wctrl.active_modules)
        self.assertFalse(self.center.set_accent("invalid"))
        self.assertTrue(self.center.set_accent("#4098ed"))
        self.app.processEvents()
        self.assertEqual(self.window.last_accent, "#4098ed")
        self.assertEqual(self.app.palette().color(QPalette.Highlight).name(), "#4098ed")
        self.assertEqual(cfg.user.setting, before)
        self.assertEqual(dict(self.tp.wctrl.active_modules), hosts)
        self.assertEqual(foreground("#000000"), "#ffffff")
        self.assertEqual(foreground("#ffffff"), "#000000")
        panel = hosts["trailing"].content
        self.assertEqual(panel.accent, "#4098ed")
        image = panel.grab().toImage()
        self.assertEqual(image.pixelColor(round(11 * panel.scale), round(12 * panel.scale)).name(), "#4098ed")
        self.assertEqual((panels.ORANGE, panels.GREEN, panels.RED, panels.BLUE),
                         ("#ff932e", "#54e79a", "#ff625e", "#75c7ff"))
        tower = hosts["standings"].content.tower
        tower.refresh_accent()
        self.assertEqual(tower._accent, "#4098ed")
        first_stop = tower.player_fill.stops()[0][1]
        self.assertGreater(first_stop.blue(), first_stop.red())
        from tinypedal.widget._timing_tower import TimingTower
        from PySide2.QtWidgets import QWidget
        relative_host = QWidget()
        relative_host.cfg = cfg
        relative_host.wcfg = cfg.user.setting["relative"]
        relative = TimingTower(relative_host, 3)
        self.assertEqual(relative._accent, "#4098ed")
        self.assertGreater(relative.highlight.stops()[0][1].blue(), relative.highlight.stops()[0][1].red())
        relative.deleteLater()
        relative_host.deleteLater()
        from PySide2.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.center.select_page(0)
        self.workspace.select_name("trailing")
        self.workspace.update_preview()
        self.app.processEvents()
        artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
        if artifacts:
            self.window.grab().save(str(Path(artifacts) / "accent-blue-overlays.png"))
            self.center.select_page(6)
            self.app.processEvents()
            self.window.grab().save(str(Path(artifacts) / "accent-settings.png"))
        from tinypedal.constant import CONFIG
        cfg.save(0, config_type=CONFIG.TYPE_CONFIG)
        while cfg.is_saving:
            time.sleep(.01)
        saved = json.loads((self.work / "TinyPedal" / "config.json").read_text())
        self.assertEqual(saved["application"]["accent_color"], "#4098ed")

    def test_09_overlay_accent_override_and_preset_reload(self):
        from tinypedal.theme import DEFAULT_ACCENT, accent_color, overlay_accent
        cfg = self.tp.cfg
        options = cfg.user.setting["trailing"]
        options["enable_global_accent"] = False
        options["accent_color"] = "#bb44dd"
        self.tp.wctrl.reload("trailing")
        panel = self.tp.wctrl.active_modules["trailing"].content
        self.assertEqual(panel.accent, "#bb44dd")
        self.center.set_accent("#22cc99")
        self.assertEqual(panel.accent, "#bb44dd")
        cfg.save(0)
        while cfg.is_saving:
            time.sleep(.01)
        self.window.reload_preset(True)
        self.assertEqual(accent_color(), "#22cc99")
        self.assertEqual(overlay_accent(cfg.user.setting["trailing"]), "#bb44dd")
        self.center.set_accent(DEFAULT_ACCENT)
        self.assertEqual(accent_color(), DEFAULT_ACCENT)

    def test_10_accent_picker_cancel_hex_and_contrast(self):
        from PySide2.QtGui import QColor
        from tinypedal.theme import DEFAULT_ACCENT, accent_color, luminance, readable_accent
        with patch("tinypedal.ui.control_center.QColorDialog.getColor", return_value=QColor()):
            self.center.choose_accent()
        self.assertEqual(accent_color(), DEFAULT_ACCENT)
        with patch("tinypedal.ui.control_center.QColorDialog.getColor", return_value=QColor("#9955ee")):
            self.center.choose_accent()
        self.assertEqual(accent_color(), "#9955ee")
        self.center.accent_input.setText("#xyz")
        self.center.apply_accent_input()
        self.assertEqual(accent_color(), "#9955ee")
        self.assertEqual(self.center.accent_input.text(), "#9955ee")
        for color in ("#000000", "#ffffff", "#291708"):
            self.center.set_accent(color)
            self.assertIn(f"background: {color}", self.window.styleSheet())
            for background in ("#0b0b0c", "#f3f1ee"):
                ink = luminance(readable_accent(color, background))
                back = luminance(background)
                self.assertGreaterEqual((max(ink, back) + .05) / (min(ink, back) + .05), 4.5)
        self.center.set_accent(DEFAULT_ACCENT)

    def test_11_shortcut_status_is_compact_and_follows_accent(self):
        from tinypedal.ui.notification import NotifyBar
        from tinypedal.theme import DEFAULT_ACCENT, readable_accent
        cfg = self.tp.cfg
        notify = self.center.findChild(NotifyBar)
        enabled = cfg.application["enable_global_hotkey"]
        cfg.application["enable_global_hotkey"] = True
        self.center.set_accent("#ff007f")
        self.app.processEvents()
        self.assertTrue(notify.hotkey.isVisible())
        self.assertIs(notify.hotkey.parentWidget(), self.window.statusBar())
        self.assertLess(notify.hotkey.width(), 200)
        self.assertLessEqual(notify.hotkey.height(), self.window.statusBar().height())
        self.assertIn(readable_accent("#ff007f", "#0b0b0c"), notify.hotkey.styleSheet())
        self.assertIn("background: transparent", notify.hotkey.styleSheet())
        notify.hotkey.click()
        self.assertEqual(self.center.pages.currentIndex(), 5)
        self.center.select_page(6)
        self.app.processEvents()
        artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
        if artifacts:
            self.window.grab().save(str(Path(artifacts) / "compact-shortcut-status.png"))
        cfg.notification["notify_global_hotkey"] = False
        notify.refresh()
        self.assertTrue(notify.hotkey.isHidden())
        cfg.notification["notify_global_hotkey"] = True
        cfg.application["enable_global_hotkey"] = False
        notify.refresh()
        self.assertTrue(notify.hotkey.isHidden())
        cfg.application["enable_global_hotkey"] = enabled
        self.center.set_accent(DEFAULT_ACCENT)

    def test_12_top_bar_theme_toggle(self):
        from tinypedal.constant import CONFIG
        from tinypedal.theme import accent_color
        original_accent = accent_color()
        self.assertEqual(self.center.theme_toggle.text(), "Light mode")
        self.center.theme_toggle.click()
        self.app.processEvents()
        self.assertEqual(self.tp.cfg.application["window_color_theme"], "Light")
        self.assertEqual(self.window.last_style, "Light")
        self.assertEqual(self.center.theme_toggle.text(), "Dark mode")
        self.assertEqual(accent_color(), original_accent)
        self.tp.cfg.save(0, config_type=CONFIG.TYPE_CONFIG)
        while self.tp.cfg.is_saving:
            time.sleep(.01)
        saved = json.loads((self.work / "TinyPedal" / "config.json").read_text())
        self.assertEqual(saved["application"]["window_color_theme"], "Light")
        artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
        if artifacts:
            self.window.grab().save(str(Path(artifacts) / "light-mode-toggle.png"))
        self.center.theme_toggle.click()
        self.app.processEvents()
        self.assertEqual(self.window.last_style, "Dark")
        self.assertEqual(self.center.theme_toggle.text(), "Light mode")

    def test_13_spectate_status_is_compact_and_follows_accent(self):
        from tinypedal.ui.notification import NotifyBar
        from tinypedal.theme import DEFAULT_ACCENT, readable_accent
        cfg = self.tp.cfg
        notify = self.center.findChild(NotifyBar)
        original = cfg.api["enable_player_index_override"]
        cfg.api["enable_player_index_override"] = True
        self.center.set_accent("#ff007f")
        for theme, background in (("Dark", "#0b0b0c"), ("Light", "#f3f1ee")):
            if cfg.application["window_color_theme"] != theme:
                self.center.theme_toggle.click()
            self.app.processEvents()
            self.assertTrue(notify.spectate.isVisible())
            self.assertIs(notify.spectate.parentWidget(), self.window.statusBar())
            self.assertLess(notify.spectate.width(), 200)
            self.assertLessEqual(notify.spectate.height(), self.window.statusBar().height())
            self.assertIn(readable_accent("#ff007f", background), notify.spectate.styleSheet())
            self.assertIn("background: transparent", notify.spectate.styleSheet())
        notify.spectate.click()
        self.assertEqual(self.center.pages.currentIndex(), 3)
        artifacts = os.getenv("TINYPEDAL_UI_ARTIFACTS")
        if artifacts:
            self.window.grab().save(str(Path(artifacts) / "compact-spectate-status.png"))
        cfg.notification["notify_spectate_mode"] = False
        notify.refresh()
        self.assertTrue(notify.spectate.isHidden())
        cfg.notification["notify_spectate_mode"] = True
        cfg.api["enable_player_index_override"] = False
        notify.refresh()
        self.assertTrue(notify.spectate.isHidden())
        cfg.api["enable_player_index_override"] = original
        self.center.theme_toggle.click()
        self.center.set_accent(DEFAULT_ACCENT)



if __name__ == "__main__":
    unittest.main()
