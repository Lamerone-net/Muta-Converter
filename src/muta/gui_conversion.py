"""Ask before converting; persist defaults only after the whole batch is accepted."""
from copy import deepcopy

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QCheckBox,
                              QScrollArea, QVBoxLayout, QMessageBox)

from .catalog import family_for, normalize, format_label
from .engines import ConversionError, IMAGE_FORMATS
from .gui_options import OptionEditor
from .gui_svg import SvgRasterDialog
from .i18n import tr
from .resources import icon_path
from .settings import Preset, save_settings


class ConversionOptionsDialog(QDialog):
    def __init__(self, source, target, options, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Preferenze di conversione'))
        self.setWindowIcon(QIcon(str(icon_path())))
        self.resize(560, 560)
        layout = QVBoxLayout(self)
        label = QLabel(tr('{0} → {1}', source.name, target.upper()))
        label.setWordWrap(True)
        layout.addWidget(label)
        self.editor = OptionEditor()
        self.editor.load(options, family_for(source.suffix).name, target)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.editor)
        layout.addWidget(scroll)
        self.save_defaults = QCheckBox(tr('Usa questi parametri come predefiniti'))
        layout.addWidget(self.save_defaults)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText(tr('Converti'))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_options(self):
        return self.editor.selected_options()

    def accept(self):
        try:
            self.selected_options().validate()
        except ConversionError as exc:
            QMessageBox.warning(self, tr('Preferenze'), str(exc))
            return
        super().accept()


def prepare_conversion_options(files, target, options, settings, preset_id=None, parent=None):
    choices, defaults = {}, {}
    target = normalize(target)
    try:
        for source in files:
            family = family_for(source.suffix)
            if family is None or target not in family.outputs or target == normalize(source.suffix):
                raise ConversionError(tr('Conversione {0} → {1} non supportata.', source.suffix, target))
            identifier = preset_id or f'{family.name}_{target}'
            dialog_type = SvgRasterDialog if source.suffix.lower() == '.svg' and target in IMAGE_FORMATS else ConversionOptionsDialog
            dialog = dialog_type(source, target, options, parent)
            try:
                if dialog.exec() != QDialog.Accepted:
                    return None
                chosen = dialog.selected_options()
                chosen.validate()
                choices[source] = chosen
                if dialog.save_defaults.isChecked():
                    defaults[identifier] = chosen
            finally:
                dialog.deleteLater()
        if defaults:
            updated = deepcopy(settings)
            for source in files:
                family = family_for(source.suffix)
                identifier = f'{family.name}_{target}'
                if identifier in defaults and not any(p.id == identifier for p in updated.presets):
                    updated.presets.append(Preset(identifier, format_label(target, settings.language),
                                                  family.name, target, list(family.inputs)))
            for preset in updated.presets:
                if preset.id in defaults:
                    preset.options = defaults[preset.id]
            save_settings(updated)
            # Retain objects already displayed by Preferences, including the selected preset.
            for preset in updated.presets:
                existing = next((p for p in settings.presets if p.id == preset.id), None)
                if existing and preset.id in defaults:
                    existing.options = preset.options
                elif existing is None:
                    settings.presets.append(preset)
        return choices
    except Exception as exc:
        QMessageBox.warning(parent, tr('Preferenze di conversione'), str(exc))
        return False
