"""Shared format-specific conversion controls for preferences and conversion popups."""
from dataclasses import asdict, replace
from PySide6.QtWidgets import (QWidget, QFormLayout, QSpinBox, QComboBox, QLineEdit,
                              QCheckBox, QLabel)
from .i18n import tr


class OptionEditor(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.form = QFormLayout(self)
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.fields = {}
        specifications = [
            ("quality", tr('Qualità immagine (JPG/WebP/AVIF)'), 1, 100),
            ("svg_color_precision", tr('Dettaglio colori SVG (1–8)'), 1, 8),
            ("svg_speckle", tr('Rimuovi macchie SVG (pixel)'), 0, 16),
            ("scale", tr('Dimensioni (%)'), 1, 200),
            ("video_crf", tr('Qualità video CRF (minore = migliore)'), 0, 51),
            ("audio_bitrate", tr('Bitrate AAC/Opus (kbps)'), 32, 320),
            ("pdf_quality", tr('Qualità immagini PDF'), 1, 100),
            ("timeout", tr('Timeout motore esterno (secondi)'), 1, 86400),
            ("archive_level", tr('Livello compressione (0–9)'), 0, 9),
            ("archive_limit_mb", tr('Limite estrazione (MiB)'), 1, 1048576),
            ("archive_max_files", tr("Limite elementi nell'archivio"), 1, 1000000),
        ]
        for key, label, low, high in specifications:
            widget = QSpinBox()
            widget.setRange(low, high)
            self.fields[key] = widget
            self.form.addRow(label, widget)
        for key, label, choices in (
            ("rotation", tr('Rotazione oraria'), ["0", "90", "180", "270"]),
            ("video_preset", tr('Velocità encoder H.264'), ["ultrafast", "fast", "medium", "slow", "veryslow"]),
            ("csv_separator", tr('Separatore CSV'), [",", ";", "Tab"]),
        ):
            widget = QComboBox()
            widget.addItems(choices)
            self.fields[key] = widget
            self.form.addRow(label, widget)
        for key, label in (("background", tr('Sfondo per formati senza trasparenza')),
                            ("name_template", tr('Nome file: {name}, {format}'))):
            widget = QLineEdit()
            self.fields[key] = widget
            self.form.addRow(label, widget)
        for key, label in (("first_frame", tr('Solo prima pagina/fotogramma (scarta gli altri)')),
                            ("svg_monochrome", tr('SVG in bianco e nero')),
                            ("include_audio", tr('Includi la prima traccia audio')),
                            ("pdf_lossless", tr('Immagini PDF senza perdita'))):
            widget = QCheckBox(label)
            self.fields[key] = widget
            self.form.addRow(widget)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.form.addRow(self.note)

    def load(self, options, family, target):
        self.options = options
        for key, value in asdict(options).items():
            if key not in self.fields:
                continue
            widget = self.fields[key]
            if isinstance(widget, QSpinBox):
                widget.setValue(value)
            elif isinstance(widget, QCheckBox):
                widget.setChecked(value)
            elif isinstance(widget, QComboBox):
                widget.setCurrentText("Tab" if value == "\t" else str(value))
            else:
                widget.setText(value)
        video = family == "video" and target in {"mp4", "mkv", "mov", "webm"}
        visible = {"name_template"}
        if family == "image":
            visible |= {"scale", "rotation", "first_frame", "timeout"}
            if target == "svg":
                visible |= {"svg_color_precision", "svg_speckle", "svg_monochrome", "background"}
            if target in {"jpg", "webp", "avif"}:
                visible.add("quality")
            if target in {"jpg", "pdf", "bmp"}:
                visible.add("background")
        else:
            visible.add("timeout")
        if video:
            visible |= {"scale", "rotation", "video_crf", "include_audio", "audio_bitrate"}
            if target != "webm":
                visible.add("video_preset")
        if family in {"audio", "video"} and target in {"m4a", "opus"}:
            visible.add("audio_bitrate")
        if family in {"document", "markdown", "spreadsheet", "presentation"} and target == "pdf":
            visible |= {"pdf_quality", "pdf_lossless"}
        if target == "csv":
            visible.add("csv_separator")
        if family == "archive":
            visible |= {"archive_limit_mb", "archive_max_files"}
            if target != "tar":
                visible.add("archive_level")
        if family == "markdown" and target == "html":
            visible.discard("timeout")
        for key, widget in self.fields.items():
            self.form.setRowVisible(widget, key in visible)
        notes = {"image": tr("L'orientamento EXIF viene applicato; i metadati vengono rimossi. Le animazioni e le immagini multipagina richiedono la scelta esplicita del primo fotogramma."),
                 "markdown": tr('Markdown: titoli, elenchi, tabelle e codice. Le immagini locali vengono incorporate; quelle remote restano come testo alternativo. HTML incorporato, formule e diagrammi non vengono eseguiti.'),
                 "document": tr('Pages → DOC/DOCX/ODT/PDF. Compatibilità e impaginazione dipendono dal file e da LibreOffice.'),
                 "spreadsheet": tr('Numbers → XLS/XLSX/ODS/PDF. CSV esporta un solo foglio e perde formattazione e formule.'),
                 "presentation": tr('Keynote → PPT/PPTX/ODP/PDF. Alcune versioni di Keynote non sono importabili da LibreOffice.'),
                 "audio": tr('MP3 usa qualità VBR 2; OGG qualità 5. WAV/AIFF: PCM 16 bit. FLAC: senza perdita.'),
                 "video": tr('Si convertono la prima traccia video e la prima audio. Sottotitoli e altre tracce non vengono trasferiti.'),
                 "archive": tr('Si estraggono i file e si crea un nuovo archivio. ARJ/RAR: solo lettura. Password, link, file speciali e percorsi non sicuri sono rifiutati. Permessi e metadati possono cambiare.')}
        self.note.setText(notes[family])
        if family == "image" and target == "svg":
            self.note.setText(tr("SVG con tracciati vettoriali. Più dettaglio aumenta dimensioni e complessità. Ideale per loghi e illustrazioni; le fotografie vengono approssimate. La trasparenza parziale usa il colore di sfondo."))


    def selected_options(self):
        values = {}
        for key, widget in self.fields.items():
            if isinstance(widget, QSpinBox):
                value = widget.value()
            elif isinstance(widget, QCheckBox):
                value = widget.isChecked()
            elif isinstance(widget, QComboBox):
                value = widget.currentText()
                if key == "rotation":
                    value = int(value)
                elif key == "csv_separator" and value == "Tab":
                    value = "\t"
            else:
                value = widget.text()
            values[key] = value
        return replace(self.options, **values)

