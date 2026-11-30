"""Qt preferences and responsive conversion progress."""

from __future__ import annotations
from .i18n import tr, set_language, configure_qt, application, LANGUAGES

from dataclasses import asdict, replace
import hashlib
import os
from pathlib import Path
import sys
import threading

from PySide6.QtCore import QLockFile, QThread, QTimer, Qt, Signal, QUrl
from PySide6.QtGui import QIcon, QDesktopServices
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QSplitter, QStyle, QTabWidget, QTextEdit, QVBoxLayout, QWidget)

from . import __version__
from .catalog import FAMILIES, family_for
from .engines import ConversionError, diagnostics
from .integration import install_menu, menu_installed, set_autostart
from .service import Options, convert, targets_for
from .settings import Preset, Settings, config_dir, load_settings, save_settings
from .updates import check_latest, download_installer, launch_installer
from .resources import icon_path
from .runtime import is_portable, bundled_engine
from .gui_options import OptionEditor


class UpdateWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)
    progress = Signal(int)

    def __init__(self, release=None):
        super().__init__()
        self.release = release

    def run(self):
        try:
            result = download_installer(self.release, self.progress.emit) if self.release else check_latest(__version__)
            self.succeeded.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


def app_icon() -> QIcon:
    icon = icon_path()
    return QIcon(str(icon)) if icon.is_file() else QApplication.style().standardIcon(QStyle.SP_BrowserReload)


def about(parent=None):
    message = f"<h3>Muta {__version__}</h3>"
    message += "<p>" + tr("Sviluppato da {0}", "WoollySheep") + "</p>"
    message += "<p>Python · Qt · Pillow · LibreOffice · FFmpeg · 7-Zip</p>"
    message += "<p>" + tr("I file vengono elaborati sul computer. LibreOffice, FFmpeg e 7-Zip sono motori esterni.") + "</p>"
    message += '<p><a href="https://github.com/Lamerone-net/Muta-Converter">GitHub</a></p>'
    QMessageBox.about(parent, tr('About Muta'), message)


class ConversionWorker(QThread):
    result = Signal(str, bool)
    progress = Signal(int)

    def __init__(self, files, target, options, output_dir, per_file_options=None):
        super().__init__()
        self.files, self.target, self.options, self.output_dir = files, target, options, output_dir
        self.per_file_options = per_file_options or {}
        self.cancelled = threading.Event()
        self.failures = 0
        self.completed = 0

    def run(self):
        for index, source in enumerate(self.files):
            if self.cancelled.is_set():
                break
            try:
                output = convert(source, self.target, self.output_dir, self.per_file_options.get(source, self.options))
                self.result.emit(str(output), True)
            except Exception as exc:
                self.failures += 1
                self.result.emit(f"{source.name}: {exc}", False)
            self.completed += 1
            self.progress.emit(index + 1)


class ConversionDialog(QDialog):
    def __init__(self, files, target, options, output_dir, parent=None, per_file_options=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Muta · Conversione'))
        self.setWindowIcon(app_icon())
        self.resize(680, 360)
        layout = QVBoxLayout(self)
        self.heading = QLabel(tr('Conversione di {0} file in {1}…', len(files), target.upper()))
        layout.addWidget(self.heading)
        self.progress = QProgressBar()
        self.progress.setRange(0, len(files))
        layout.addWidget(self.progress)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)
        self.button = QPushButton(tr('Interrompi dopo il file corrente'))
        layout.addWidget(self.button)
        self.worker = ConversionWorker(files, target, options, output_dir, per_file_options)
        self.busy = True
        self.worker.result.connect(lambda text, ok: self.log.append(("OK · " if ok else tr('ERRORE · ')) + text.replace("<", "&lt;")))
        self.worker.progress.connect(self.progress.setValue)
        self.worker.finished.connect(self.done_work)
        self.button.clicked.connect(self.stop_or_close)
        QTimer.singleShot(0, self.worker.start)

    def stop_or_close(self):
        if self.busy:
            self.worker.cancelled.set()
            self.button.setText(tr('Attendo il completamento del file corrente…'))
            self.button.setEnabled(False)
        else:
            self.accept()

    def done_work(self):
        self.busy = False
        count, errors = self.worker.completed, self.worker.failures
        self.heading.setText(tr('Terminato · {0} riusciti · {1} errori · {2} non elaborati', count - errors, errors, len(self.worker.files) - count))
        self.button.setText(tr('Chiudi'))
        self.button.setEnabled(True)

    def reject(self):
        if not self.busy:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            event.accept()


class Preferences(QDialog):
    def __init__(self, settings: Settings):
        super().__init__()
        set_language(settings.language)
        configure_qt(QApplication.instance())
        self.ui_language = settings.language
        self.settings = settings
        self.current = None
        self.update_workers = []
        self.setWindowTitle("Muta Portable" if is_portable() else tr('Muta · Preferences'))
        self.setWindowIcon(app_icon())
        self.resize(1000, 720)
        self.setMinimumSize(800, 560)
        outer = QVBoxLayout(self)
        title = QLabel("Muta")
        title.setStyleSheet("font-size: 24px; font-weight: 600; margin: 8px 0;")
        outer.addWidget(title)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)
        self.make_presets_tab()
        self.make_application_tab()
        self.make_updates_tab()
        about_tab = QWidget()
        about_layout = QVBoxLayout(about_tab)
        about_layout.addWidget(QLabel(tr('Muta {0}\n\nConvertitore di file locale · Windows, macOS, Linux', __version__)))
        about_layout.addWidget(QLabel(tr("Sviluppato da {0}", "WoollySheep")))
        about_layout.addWidget(QLabel(tr("Apple iWork: Pages → documenti, Numbers → fogli, Keynote → presentazioni.\nL'importazione dipende dalla versione del file e da LibreOffice. Nessuna esportazione in iWork.\n\nIl menu contestuale è attualmente disponibile su Windows nel menu classico.\nSu Windows 11: Mostra altre opzioni.\nSelezione multipla: usa il pulsante Converti file.\n\nLe immagini vengono esportate senza metadati. CSV conserva un solo foglio;\ni video conservano la prima traccia video e, se richiesta, la prima traccia audio.")))
        about_layout.addStretch()
        self.tabs.addTab(about_tab, tr('About'))
        self.status = QLabel(tr('Premi Salva per applicare le modifiche.'))
        outer.addWidget(self.status)
        buttons = QHBoxLayout()
        convert_button = QPushButton(tr('Converti file…'))
        convert_button.clicked.connect(self.choose_conversion)
        buttons.addWidget(convert_button)
        buttons.addStretch()
        save = QPushButton(tr('Salva'))
        save.clicked.connect(self.save)
        close = QPushButton(tr('Chiudi'))
        close.clicked.connect(self.close)
        buttons.addWidget(close)
        buttons.addWidget(save)
        outer.addLayout(buttons)
        self.refresh_list()

    def make_updates_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.addWidget(QLabel(tr('Versione installata: {0}', __version__)))
        self.auto_updates = QCheckBox(tr("Controlla nuove versioni all'avvio (solo controllo, nessun download automatico)"))
        self.auto_updates.setChecked(self.settings.check_updates_on_start)
        layout.addWidget(self.auto_updates)
        self.check_button = QPushButton(tr('Controlla aggiornamenti'))
        self.check_button.clicked.connect(lambda: self.check_updates(False))
        layout.addWidget(self.check_button)
        self.update_status = QLabel(tr('Gli aggiornamenti provengono dalle GitHub Releases ufficiali di Muta.'))
        self.update_status.setWordWrap(True)
        layout.addWidget(self.update_status)
        self.update_progress = QProgressBar()
        self.update_progress.setRange(0, 100)
        self.update_progress.hide()
        layout.addWidget(self.update_progress)
        self.release_notes = QTextEdit()
        self.release_notes.setReadOnly(True)
        self.release_notes.setPlaceholderText(tr('Il changelog della nuova versione apparirà qui.'))
        layout.addWidget(self.release_notes)
        layout.addWidget(QLabel(tr("Download e avvio dell'installer richiedono due conferme separate.\nL'installer viene verificato tramite SHA-256. L'installazione guidata resta interattiva.")))
        self.tabs.addTab(tab, tr('Updates'))

    def start_update_worker(self, worker, callback):
        self.update_workers.append(worker)
        self.check_button.setEnabled(False)
        worker.succeeded.connect(callback)
        worker.failed.connect(self.update_failed)
        worker.progress.connect(self.update_progress.setValue)
        def finished():
            self.update_workers.remove(worker)
            self.check_button.setEnabled(not self.update_workers)
            worker.deleteLater()
        worker.finished.connect(finished)
        worker.start()

    def check_updates(self, quiet=False):
        if self.update_workers:
            return
        self.update_status.setText(tr('Controllo delle release stabili su GitHub…'))
        self.start_update_worker(UpdateWorker(), lambda release: self.offer_update(release, quiet))

    def update_failed(self, message):
        self.update_status.setText(message)
        self.update_progress.hide()

    def offer_update(self, release, quiet):
        if release is None:
            self.update_status.setText(tr('Nessun aggiornamento disponibile.'))
            return
        self.update_status.setText(tr('Disponibile Muta {0}.', release.version))
        self.release_notes.setPlainText(release.notes)
        self.showNormal()
        self.tabs.setCurrentIndex(self.tabs.indexOf(self.release_notes.parentWidget()))
        if sys.platform != 'win32' or not release.installer_url:
            answer = QMessageBox.question(self, tr('Aggiornamento disponibile'), tr('Aprire la pagina ufficiale per scaricare la nuova versione?'), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer == QMessageBox.Yes:
                QDesktopServices.openUrl(QUrl(release.page_url))
            return
        question = QMessageBox(self)
        question.setWindowTitle(tr('Aggiornamento disponibile'))
        question.setText(tr("Muta {0} è disponibile.\nScaricare l'installer ({1:.1f} MiB)?", release.version, release.size / 1024 / 1024))
        question.setDetailedText(release.notes)
        question.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        question.setDefaultButton(QMessageBox.No)
        if question.exec() == QMessageBox.Yes:
            self.update_status.setText(tr('Download e verifica SHA-256…'))
            self.update_progress.setValue(0)
            self.update_progress.show()
            self.start_update_worker(UpdateWorker(release), lambda path: self.offer_install(path, release))

    def offer_install(self, path, release):
        self.update_progress.hide()
        self.update_status.setText(tr('Installer {0} scaricato e verificato.', release.version))
        if any(isinstance(widget, ConversionDialog) and widget.worker.isRunning()
               for widget in QApplication.topLevelWidgets()):
            QMessageBox.information(self, tr('Aggiornamento pronto'), tr('Termina le conversioni prima di installare. Puoi ripetere il controllo aggiornamenti in seguito.'))
            return
        answer = QMessageBox.question(self, tr('Installa aggiornamento'), (tr("Aggiornare la copia portable? Muta verrà chiuso e l’installer userà la stessa cartella.") if is_portable() else tr("Avviare l'installer adesso?\nWindows richiederà l'autorizzazione amministratore.\nMuta verrà chiuso; l'installazione guidata chiederà come procedere.")), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            try:
                launch_installer(path, release)
                # Wait for the download worker's finished signal before exiting Qt.
                QTimer.singleShot(200, self.quit_after_update)
            except (OSError, ConversionError) as exc:
                self.update_failed(str(exc))

    def quit_after_update(self):
        if self.update_workers:
            QTimer.singleShot(100, self.quit_after_update)
        else:
            QApplication.quit()

    def closeEvent(self, event):
        if self.conversions_active():
            event.ignore()
        elif any(worker.isRunning() for worker in self.update_workers):
            self.update_status.setText(tr('Attendi il completamento del controllo o download in corso.'))
            event.ignore()
        else:
            event.accept()

    def reject(self):
        # Escape is another way to close a QDialog; keep downloads alive until done.
        if self.conversions_active():
            return
        if self.update_workers:
            self.update_status.setText(tr('Attendi il completamento del controllo o download in corso.'))
            return
        super().reject()

    def conversions_active(self):
        if any(isinstance(widget, ConversionDialog) and widget.busy for widget in QApplication.topLevelWidgets()):
            self.status.setText(tr('Attendi la conversione in corso oppure interrompi la coda dalla finestra di avanzamento.'))
            return True
        return False

    def make_presets_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        splitter = QSplitter()
        layout.addWidget(splitter)
        left = QWidget()
        left.setMaximumWidth(310)
        left_layout = QVBoxLayout(left)
        self.presets = QListWidget()
        self.presets.currentRowChanged.connect(self.select_preset)
        left_layout.addWidget(self.presets)
        splitter.addWidget(left)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        form_widget = QWidget()
        self.form = QFormLayout(form_widget)
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.name = QLineEdit()
        self.enabled = QCheckBox(tr('Mostra nel menu contestuale'))
        self.target = QComboBox()
        self.target.currentTextChanged.connect(self.update_fields)
        self.inputs = QListWidget()
        self.inputs.setMaximumHeight(110)
        self.form.addRow(tr('Nome preset'), self.name)
        self.form.addRow("", self.enabled)
        self.form.addRow(tr('Formato di uscita'), self.target)
        self.form.addRow(tr('Formati di ingresso'), self.inputs)
        self.editor = OptionEditor()
        self.fields = self.editor.fields
        self.form.addRow(self.editor)
        scroll.setWidget(form_widget)
        splitter.addWidget(scroll)
        splitter.setSizes([280, 650])
        self.tabs.addTab(tab, tr('Conversion Presets'))

    def make_application_tab(self):
        tab = QWidget()
        layout = QFormLayout(tab)
        layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.language_choice = QComboBox()
        for code, label in LANGUAGES.items():
            self.language_choice.addItem(label, code)
        self.language_choice.setCurrentIndex(self.language_choice.findData(self.settings.language))
        layout.addRow(tr("Lingua"), self.language_choice)
        self.app_fields = {}
        for key, label in (("output_dir", tr("Cartella output (vuota = accanto all'originale)")),
                            ("libreoffice", tr('LibreOffice (vuoto = rilevamento automatico)')),
                            ("ffmpeg", tr('FFmpeg (vuoto = rilevamento automatico)')),
                            ("sevenzip", tr('7-Zip (vuoto = rilevamento automatico)'))):
            if key != 'output_dir' and is_portable():
                continue
            row = QWidget()
            box = QHBoxLayout(row)
            box.setContentsMargins(0, 0, 0, 0)
            field = QLineEdit(getattr(self.settings, key))
            self.app_fields[key] = field
            button = QPushButton(tr('Sfoglia…'))
            button.clicked.connect(lambda checked=False, key=key: self.browse_path(key))
            box.addWidget(field)
            box.addWidget(button)
            layout.addRow(label, row)
        menu_buttons = QWidget()
        buttons = QHBoxLayout(menu_buttons)
        button = QPushButton(tr('Installa / aggiorna menu'))
        button.setEnabled(os.name == "nt" and not is_portable())
        button.clicked.connect(self.install_shell)
        buttons.addWidget(button)
        layout.addRow(tr('Esplora file'), menu_buttons)
        self.engine_status = QLabel()
        self.engine_status.setWordWrap(True)
        layout.addRow(tr('Motori rilevati'), self.engine_status)
        refresh = QPushButton(tr('Ricontrolla motori'))
        refresh.clicked.connect(self.refresh_engines)
        layout.addRow(refresh)
        info = QLabel(tr("Gli originali non vengono sovrascritti. I nomi già esistenti ricevono un numero.\nHEIC/HEIF richiede pillow-heif. I codec audio/video dipendono dalla build FFmpeg.\nInstalla LibreOffice per abilitare i documenti, inclusa l'importazione iWork.\nInstalla 7-Zip per ZIP, TGZ, 7Z e altri archivi; ARJ/RAR sono solo in ingresso.\nDopo l'installazione di un motore, aggiorna il menu contestuale.\nNot mutable indica l'assenza di preset disponibili; il menu Windows usa lo stile standard."))
        info.setWordWrap(True)
        info.setText(tr('Muta usa i programmi rilevati o i componenti privati scelti nel setup. Per aggiungere componenti mancanti, esegui di nuovo il setup. OpenOffice supporta meno formati di LibreOffice. Gli originali non vengono sovrascritti.'))
        if is_portable():
            info.setText(tr("Modalità portable: preferenze nella cartella data. Usa Converti file per scegliere i file. Chiudi Muta prima di rimuovere la chiavetta."))
        layout.addRow(info)
        self.tabs.addTab(tab, tr('Application'))
        self.refresh_engines()

    def refresh_list(self, index=None):
        selected = self.settings.presets[index].id if index is not None and self.settings.presets else None
        self.settings.presets.sort(key=lambda p: (p.display_name(self.ui_language).casefold(), p.family, p.id))
        index = next((i for i, p in enumerate(self.settings.presets) if p.id == selected), 0)
        self.current = None
        self.presets.blockSignals(True)
        self.presets.clear()
        for preset in self.settings.presets:
            family = next(f for f in FAMILIES if f.name == preset.family)
            self.presets.addItem(f"{preset.display_name(self.ui_language)}  ·  {tr(family.label)}")
        self.presets.blockSignals(False)
        if self.settings.presets:
            self.presets.setCurrentRow(min(index, len(self.settings.presets) - 1))

    def store_current(self):
        if self.current is None:
            return
        preset = self.settings.presets[self.current]
        preset.name = self.name.text()
        preset.enabled = self.enabled.isChecked()
        preset.target = self.target.currentText()
        preset.inputs = [self.inputs.item(i).text() for i in range(self.inputs.count())
                         if self.inputs.item(i).checkState() == Qt.Checked]
        preset.options = self.editor.selected_options()

    def select_preset(self, index):
        self.store_current()
        if index < 0:
            return
        self.current = index
        preset = self.settings.presets[index]
        family = next(f for f in FAMILIES if f.name == preset.family)
        self.name.setText(preset.display_name(self.ui_language))
        self.enabled.setChecked(preset.enabled)
        self.target.blockSignals(True)
        self.target.clear()
        self.target.addItems(sorted(family.outputs))
        self.target.setCurrentText(preset.target)
        self.target.blockSignals(False)
        self.inputs.clear()
        for extension in sorted(family.inputs):
            item = QListWidgetItem(extension)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if extension in preset.inputs else Qt.Unchecked)
            self.inputs.addItem(item)
        self.editor.load(preset.options, preset.family, preset.target)

    def update_fields(self):
        if self.current is not None:
            self.editor.load(self.editor.selected_options(), self.settings.presets[self.current].family,
                             self.target.currentText())

    def browse_path(self, key):
        path = QFileDialog.getExistingDirectory(self, tr('Cartella di destinazione')) if key == "output_dir" else QFileDialog.getOpenFileName(self, tr('Seleziona eseguibile'))[0]
        if path:
            self.app_fields[key].setText(path)

    def refresh_engines(self):
        self.settings.apply_engines()
        self.engine_status.setText("\n".join(f"{key}: {value or tr('non disponibile')}" for key, value in diagnostics().items()))

    def save(self):
        try:
            self.store_current()
            for key, field in self.app_fields.items():
                value = field.text().strip()
                if key != "output_dir" and value and not Path(value).is_file():
                    raise ConversionError(tr('Eseguibile non trovato: {0}', value))
                setattr(self.settings, key, value)
            self.settings.autostart = False
            self.settings.check_updates_on_start = self.auto_updates.isChecked()
            self.settings.language = self.language_choice.currentData()
            save_settings(self.settings)
            self.settings.apply_engines()
            if os.name == "nt" and not is_portable():
                set_autostart(self.settings.autostart)
                if menu_installed():
                    install_menu(self.settings)
            self.refresh_engines()
            self.status.setText(tr('Lingua salvata. Riavvia Muta per aggiornare l’interfaccia; il menu contestuale è già aggiornato.')
                                if self.settings.language != self.ui_language else tr('Preferenze salvate.'))
            self.refresh_list(self.current or 0)
            return True
        except (OSError, ConversionError) as exc:
            QMessageBox.warning(self, tr('Preferenze'), str(exc))
            return False

    def install_shell(self):
        if self.save():
            try:
                install_menu(self.settings)
                self.status.setText(tr('Menu contestuale aggiornato. Windows 11: Mostra altre opzioni.'))
            except (OSError, ConversionError) as exc:
                QMessageBox.warning(self, tr('Menu contestuale'), str(exc))

    def choose_conversion(self):
        if not self.save():
            return
        names, _ = QFileDialog.getOpenFileNames(self, tr('Seleziona file da convertire'))
        files = [Path(name) for name in names]
        if not files:
            return
        presets = [p for p in self.settings.presets if p.enabled and all(
            f.suffix.lower().lstrip(".") in p.inputs and p.target in targets_for(f) for f in files)]
        if not presets:
            QMessageBox.information(self, tr('Not mutable'), tr('Nessun preset disponibile per tutti i file selezionati. Controlla i motori in Application.'))
            return
        labels = [f"{i + 1}. {p.display_name(self.ui_language)} ({p.target.upper()})" for i, p in enumerate(presets)]
        label, ok = QInputDialog.getItem(self, tr('Converti in'), tr('Preset'), labels, 0, False)
        if ok:
            preset = presets[labels.index(label)]
            output = Path(self.settings.output_dir) if self.settings.output_dir else None
            from .gui_conversion import prepare_conversion_options
            choices = prepare_conversion_options(files, preset.target, preset.options, self.settings, preset.id, self)
            self.refresh_list(self.current)
            if choices is None or choices is False:
                return
            dialog = ConversionDialog(files, preset.target, preset.options, output, self, choices)
            dialog.exec()


def run_conversion(files, target, options, output_dir, settings=None, preset_id=None) -> int:
    app = application()
    from .gui_conversion import prepare_conversion_options
    choices = prepare_conversion_options(files, target, options, settings or load_settings(), preset_id)
    if choices is None:
        return 0
    if choices is False:
        return 1
    dialog = ConversionDialog(files, target, options, output_dir, per_file_options=choices)
    dialog.exec()
    return 1 if dialog.worker.failures or dialog.worker.completed != len(files) else 0


def main(show_preferences=True) -> int:
    app = application()
    app.setApplicationName("Muta")
    app.setWindowIcon(app_icon())
    folder = config_dir()
    folder.mkdir(parents=True, exist_ok=True)
    name = "muta-" + hashlib.sha256(str(folder.resolve()).encode()).hexdigest()[:20]
    lock = QLockFile(str(folder / "tray.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        socket = QLocalSocket()
        socket.connectToServer(name)
        if socket.waitForConnected(1000):
            socket.write(b"preferences")
            socket.waitForBytesWritten(1000)
        return 0
    try:
        settings = load_settings()
        settings.apply_engines()
        window = Preferences(settings)
        app.setQuitOnLastWindowClosed(True)
        def show():
            window.showNormal()
            window.raise_()
            window.activateWindow()
        server = QLocalServer(app)
        QLocalServer.removeServer(name)
        server.listen(name)
        def connected():
            socket = server.nextPendingConnection()
            def read():
                if bytes(socket.readAll()) == b"preferences":
                    show()
                socket.disconnectFromServer()
                socket.deleteLater()
            socket.readyRead.connect(read)
            if socket.bytesAvailable():
                read()
        server.newConnection.connect(connected)
        show()
        if settings.check_updates_on_start:
            QTimer.singleShot(1500, lambda: window.check_updates(True))
        result = app.exec()
        server.close()
        return result
    finally:
        lock.unlock()
