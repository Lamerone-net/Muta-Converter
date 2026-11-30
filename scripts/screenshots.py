"""Capture real Qt widgets with demonstration data for the GitHub README."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from pathlib import Path
import tempfile

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from muta.gui import Preferences
from muta.gui_conversion import ConversionOptionsDialog
from muta.gui_svg import SvgRasterDialog
from muta.i18n import configure_qt, set_language
from muta.service import Options
from muta.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'docs/screenshots'


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    if os.name == 'nt':
        QFontDatabase.addApplicationFont('C:/Windows/Fonts/segoeui.ttf')
        app.setFont(QFont('Segoe UI', 10))
    set_language('en')
    configure_qt(app)

    def capture(widget, name):
        widget.show()
        app.processEvents()
        if not widget.grab().save(str(OUTPUT / name)):
            raise RuntimeError(f'Cannot save {name}')
        widget.close()
        widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    preferences = Preferences(Settings(language='en'))
    preferences.presets.setCurrentRow(next(i for i, p in enumerate(preferences.settings.presets)
                                          if p.id == 'markdown_pdf'))
    capture(preferences, 'preferences.png')
    capture(ConversionOptionsDialog(Path('photo.bmp'), 'jpg', Options()), 'jpg-options.png')
    capture(ConversionOptionsDialog(Path('backup.zip'), '7z', Options()), 'archive-options.png')
    temporary_root = ROOT / 'build'
    temporary_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temporary_root) as folder:
        source = Path(folder) / 'illustration.svg'
        source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800"><rect width="1200" height="800" fill="#3886c7"/></svg>', encoding='utf-8')
        dialog = SvgRasterDialog(source, 'png', Options(svg_width=2400, svg_height=1600, svg_dpi=300))
        dialog.resize(640, 700)
        capture(dialog, 'svg-options.png')
    print(OUTPUT)


if __name__ == '__main__':
    main()
