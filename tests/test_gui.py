import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QCoreApplication, QEvent, QTimer
from muta.gui import Preferences, ConversionDialog, run_conversion
from muta.gui_svg import SvgRasterDialog, prepare_svg_options
from muta.gui_conversion import ConversionOptionsDialog, prepare_conversion_options
from muta.service import Options
from muta.settings import Settings, load_settings
from muta.updates import Release
from muta.i18n import LANGUAGES, tr, set_language
from PySide6.QtWidgets import QMessageBox

TEMP_ROOT = Path(__file__).resolve().parents[1] / '.test-output'
TEMP_ROOT.mkdir(exist_ok=True)


class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        for widget in self.app.topLevelWidgets():
            widget.close()
            widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        set_language('it')

    def test_windows_and_standard_buttons_follow_selected_language(self):
        expected_tabs = {'en': 'Conversion Presets', 'fr': 'Préréglages de conversion',
                         'de': 'Konvertierungsvorlagen', 'es': 'Ajustes de conversión', 'it': 'Preset di conversione'}
        expected_yes = {'en': 'Yes', 'fr': 'Oui', 'de': 'Ja', 'es': 'Sí', 'it': 'Sì'}
        for code in LANGUAGES:
            with self.subTest(language=code):
                window = Preferences(Settings(language=code))
                self.assertEqual(window.tabs.tabText(0), expected_tabs[code])
                self.assertEqual(window.check_button.text(), tr('Controlla aggiornamenti', language=code))
                prompt = QMessageBox()
                prompt.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
                self.assertEqual(prompt.button(QMessageBox.Yes).text().replace('&', ''), expected_yes[code])
                prompt.deleteLater()
                window.close()
                window.deleteLater()

    def test_language_change_saves_and_refreshes_shell(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder, patch.dict(os.environ, {'MUTA_CONFIG_DIR': folder}), \
                patch('muta.gui.set_autostart'), patch('muta.gui.menu_installed', return_value=True), \
                patch('muta.gui.install_menu') as install:
            window = Preferences(Settings(language='it'))
            window.language_choice.setCurrentIndex(window.language_choice.findData('en'))
            self.assertTrue(window.save())
            self.assertEqual(load_settings().language, 'en')
            if os.name == 'nt':
                self.assertEqual(install.call_args.args[0].language, 'en')
            else:
                install.assert_not_called()
            window.close()

    def test_edit_select_save_preset(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder, patch.dict(os.environ, {'MUTA_CONFIG_DIR': folder}), \
                patch('muta.gui.set_autostart'), patch('muta.gui.menu_installed', return_value=False), \
                patch('muta.gui.QMessageBox.warning', side_effect=lambda *args: (_ for _ in ()).throw(AssertionError(args[-1]))):
            window = Preferences(Settings())
            identifier = window.settings.presets[0].id
            window.fields['quality'].setValue(77)
            window.name.setText('Web quality')
            window.presets.setCurrentRow(1)
            self.assertEqual(window.settings.presets[0].options.quality, 77)
            self.assertTrue(window.save())
            self.assertEqual(load_settings().preset(identifier).name, 'Web quality')
            self.assertEqual(window.tabs.count(), 4)
            window.close()

    def test_svg_raster_popup_size_ratio_and_resolution(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            source = Path(folder) / 'sample.svg'
            source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40"/>')
            dialog = SvgRasterDialog(source, 'png', Options())
            self.assertEqual((dialog.width_choice.value(), dialog.height_choice.value()), (80, 40))
            dialog.width_choice.setValue(400)
            self.assertEqual(dialog.height_choice.value(), 200)
            dialog.height_choice.setValue(100)
            self.assertEqual(dialog.width_choice.value(), 200)
            dialog.dpi_choice.setValue(300)
            self.assertEqual(dialog.width_choice.value(), 200)
            dialog.lock_ratio.setChecked(False)
            dialog.height_choice.setValue(250)
            chosen = dialog.selected_options()
            self.assertEqual((chosen.svg_width, chosen.svg_height, chosen.svg_dpi), (200, 250, 300))
            self.assertEqual(dialog.options.svg_width, 0)
            dialog.width_choice.setValue(10000)
            dialog.height_choice.setValue(10000)
            self.assertFalse(dialog.buttons.button(dialog.buttons.StandardButton.Ok).isEnabled())

    def test_svg_popup_cancel_does_not_start_conversion(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            source = Path(folder) / 'sample.svg'
            source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"/>')
            with patch('muta.gui.ConversionDialog') as conversion:
                QTimer.singleShot(0, lambda: self.app.activeModalWidget().reject())
                self.assertEqual(run_conversion([source], 'png', Options(), None), 0)
                conversion.assert_not_called()
            with patch('muta.gui_svg.SvgRasterDialog') as popup:
                self.assertEqual(prepare_svg_options([Path('a.png')], 'jpg', Options()), {})
                popup.assert_not_called()

    def test_svg_popup_choices_reach_the_conversion(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder:
            source = Path(folder) / 'sample.svg'
            source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="80" height="40"/>')
            def choose():
                dialog = self.app.activeModalWidget()
                dialog.width_choice.setValue(600)
                dialog.dpi_choice.setValue(300)
                dialog.accept()
            with patch('muta.gui.ConversionDialog') as conversion:
                conversion.return_value.worker.failures = 0
                conversion.return_value.worker.completed = 1
                QTimer.singleShot(0, choose)
                self.assertEqual(run_conversion([source], 'png', Options(), None), 0)
                chosen = conversion.call_args.kwargs['per_file_options'][source]
                self.assertEqual((chosen.svg_width, chosen.svg_height, chosen.svg_dpi), (600, 300, 300))
            source.write_text('invalid XML')
            with patch('muta.gui_conversion.QMessageBox.warning'), patch('muta.gui.ConversionDialog') as conversion:
                self.assertEqual(run_conversion([source], 'png', Options(), None), 1)
                conversion.assert_not_called()

    def test_every_preset_displays_alphabetically_without_management_buttons(self):
        window = Preferences(Settings())
        for index in range(len(window.settings.presets)):
            window.presets.setCurrentRow(index)
            self.assertEqual(window.target.currentText(), window.settings.presets[index].target)
        labels = [window.presets.item(i).text().split('  ·  ')[0].casefold() for i in range(window.presets.count())]
        self.assertEqual(labels, sorted(labels))
        from PySide6.QtWidgets import QPushButton
        self.assertFalse({'+', '−', '↑', '↓', tr('Duplica')} & {b.text() for b in window.findChildren(QPushButton)})
        window.close()

    def test_update_download_and_install_require_separate_consent(self):
        release = Release('0.2.0', 'Changes', 'https://github.com/Lamerone-net/Muta-Converter/releases/tag/v0.2.0',
                          'https://github.com/Lamerone-net/Muta-Converter/releases/download/v0.2.0/setup.exe', '0' * 64, 100)
        window = Preferences(Settings())
        with patch('muta.gui.sys.platform', 'win32'), patch('muta.gui.QMessageBox.exec', return_value=QMessageBox.No), \
                patch.object(window, 'start_update_worker') as start:
            window.offer_update(release, False)
            start.assert_not_called()
        with patch('muta.gui.QMessageBox.question', return_value=QMessageBox.No), \
                patch('muta.gui.launch_installer') as launch:
            window.offer_install(Path('not-downloaded.exe'), release)
            launch.assert_not_called()
        self.assertFalse(window.settings.check_updates_on_start)
        window.close()

    def test_conversion_dialog_shows_destination_settings(self):
        jpg = ConversionOptionsDialog(Path('photo.bmp'), 'jpg', Options())
        self.assertFalse(jpg.editor.fields['quality'].isHidden())
        self.assertTrue(jpg.editor.fields['archive_level'].isHidden())
        archive = ConversionOptionsDialog(Path('backup.zip'), 'tgz', Options())
        self.assertFalse(archive.editor.fields['archive_level'].isHidden())
        self.assertTrue(archive.editor.fields['quality'].isHidden())
        archive.editor.fields['archive_level'].setValue(9)
        self.assertEqual(archive.selected_options().archive_level, 9)

    def test_main_window_waits_for_conversion_even_before_worker_starts(self):
        window = Preferences(Settings())
        window.show()
        dialog = ConversionDialog([Path('unused.bmp')], 'jpg', Options(), None, window)
        self.assertFalse(window.close())
        self.assertFalse(dialog.close())
        dialog.worker.cancelled.set()
        self.app.processEvents()
        self.assertTrue(dialog.worker.wait(5000))
        self.app.processEvents()
        self.assertFalse(dialog.busy)
        self.assertTrue(dialog.close())
        self.assertTrue(window.close())

    def test_conversion_defaults_require_checked_box_and_acceptance(self):
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT) as folder, patch.dict(os.environ, {'MUTA_CONFIG_DIR': folder}):
            settings = Settings()
            source = Path('photo.bmp')
            def choose(save):
                dialog = self.app.activeModalWidget()
                dialog.editor.fields['quality'].setValue(71)
                dialog.save_defaults.setChecked(save)
                dialog.accept()
            QTimer.singleShot(0, lambda: choose(False))
            choices = prepare_conversion_options([source], 'jpg', Options(), settings)
            self.assertEqual(choices[source].quality, 71)
            self.assertFalse((Path(folder) / 'settings.json').exists())
            QTimer.singleShot(0, lambda: choose(True))
            prepare_conversion_options([source], 'jpg', Options(), settings)
            self.assertEqual(load_settings().preset('image_jpg').options.quality, 71)
            self.assertEqual(load_settings().preset('image_png').options.quality, 90)
            def cancel():
                dialog = self.app.activeModalWidget()
                dialog.editor.fields['quality'].setValue(20)
                dialog.save_defaults.setChecked(True)
                dialog.reject()
            QTimer.singleShot(0, cancel)
            self.assertIsNone(prepare_conversion_options([source], 'jpg', Options(), settings))
            self.assertEqual(load_settings().preset('image_jpg').options.quality, 71)

    def test_cancel_batch_does_not_save_partial_defaults(self):
        settings = Settings()
        def first():
            dialog = self.app.activeModalWidget()
            dialog.save_defaults.setChecked(True)
            dialog.editor.fields['quality'].setValue(55)
            dialog.accept()
            QTimer.singleShot(0, lambda: self.app.activeModalWidget().reject())
        with patch('muta.gui_conversion.save_settings') as save:
            QTimer.singleShot(0, first)
            self.assertIsNone(prepare_conversion_options([Path('a.bmp'), Path('b.bmp')], 'jpg', Options(), settings))
            save.assert_not_called()
        self.assertEqual(settings.preset('image_jpg').options.quality, 90)
