"""Application preferences and per-vehicle connection assignments."""
import json
from pathlib import Path
from PyQt6.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QColorDialog

DEFAULTS = dict(accent='#c39afa', demo=True, sidebar=True, graph=True, inspector=41,
                tree=252, compact=False, order=[1, 2, 3, 4, 5, 6, 13, 7, 8, 9, 10, 11], vehicles={})


class Preferences(QObject):
    changed = pyqtSignal()

    def __init__(self, root):
        super().__init__()
        self.path = Path(root) / 'settings.json'
        self.data = DEFAULTS.copy()
        try:
            saved = json.loads(self.path.read_text())
            if isinstance(saved, dict):
                for key, default in DEFAULTS.items():
                    if type(saved.get(key)) is type(default):
                        self.data[key] = saved[key]
        except (OSError, ValueError):
            pass
        if not QColor(self.data['accent']).isValid():
            self.data['accent'] = DEFAULTS['accent']
        # Keep a saved order and slot in pages added since it was saved.
        order = [i for n, i in enumerate(self.data['order'])
                 if i in DEFAULTS['order'] and i not in self.data['order'][:n]]
        for position, page in enumerate(DEFAULTS['order']):
            if page not in order:
                before = DEFAULTS['order'][position - 1] if position else None
                order.insert(order.index(before) + 1 if before in order else len(order), page)
        self.data['order'] = order
        self.data['inspector'] = min(60, max(35, self.data['inspector']))
        self.data['tree'] = min(350, max(180, self.data['tree']))

    @pyqtProperty('QVariantMap', notify=changed)
    def options(self):
        return self.data.copy()

    @pyqtProperty(QColor, notify=changed)
    def accent(self):
        return QColor(self.data['accent'])

    @pyqtProperty(QColor, notify=changed)
    def ink(self):
        color = self.accent
        brightness = .299 * color.red() + .587 * color.green() + .114 * color.blue()
        return QColor('#17181f' if brightness >= 145 else '#ffffff')

    @pyqtProperty(QColor, notify=changed)
    def highlight(self):
        color = self.accent
        return color.lighter(160) if color.lightness() < 100 else color

    @pyqtSlot(str, str, result=str)
    def setOption(self, key, raw):
        try:
            value = json.loads(raw)
            if key not in DEFAULTS or type(value) is not type(DEFAULTS[key]):
                raise ValueError('Invalid preference')
            if key == 'accent':
                if not QColor(value).isValid():
                    raise ValueError('Enter a valid color')
                value = QColor(value).name()
            if key == 'order' and sorted(value) != sorted(DEFAULTS[key]):
                raise ValueError('Invalid page order')
            if key == 'inspector' and not 35 <= value <= 60 or key == 'tree' and not 180 <= value <= 350:
                raise ValueError('Width out of range')
            updated = dict(self.data, **{key: value})
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(updated, indent=2))
            tmp.replace(self.path)
            self.data = updated
            self.changed.emit()
            return ''
        except (OSError, ValueError, TypeError) as exc:
            return str(exc)

    @pyqtSlot(result=str)
    def pickColor(self):
        color = QColorDialog.getColor(self.accent, None, 'CANlab theme color')
        return self.setOption('accent', json.dumps(color.name())) if color.isValid() else ''

    @pyqtSlot(str, str, result=str)
    def assign(self, vehicle, preset):
        if not vehicle:
            return 'Choose a vehicle first'
        assignments = self.data['vehicles'].copy()
        if preset:
            assignments[vehicle] = preset
        else:
            assignments.pop(vehicle, None)
        return self.setOption('vehicles', json.dumps(assignments))
