# CANlab 0.6.2 | Local vehicle profiles and opt-in NHTSA lookup
import re
from queue import SimpleQueue
from threading import Thread

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)
from vin_decoder.decoder import NHTSAVinDecoder

SPECS = ('year make model trim body_class drive_type engine_model engine_cylinders '
         'engine_displacement_l fuel_type transmission_style transmission_speeds '
         'doors vehicle_type manufacturer gvwr plant_city plant_state plant_country').split()


def normalize(text):
    vin = text.strip().upper()
    if not re.fullmatch('[A-HJ-NPR-Z0-9]{17}', vin):
        raise ValueError('Enter 17 letters or digits, excluding I, O and Q.')
    return vin


def lookup(text, online):
    vin = normalize(text)
    decoder = NHTSAVinDecoder()
    data = decoder.decode(vin) if online else decoder.decode_offline(vin)
    raw = data.raw_data or {}
    if not raw or raw.get('source'):
        data = decoder.decode_offline(vin)
        status = ('Online lookup unavailable. ' if online else '') + 'Offline estimate · Check make and model year.'
        keys = ('make', 'year')
    else:
        status = 'NHTSA vPIC · ' + (data.error_text or 'Review returned details.')
        keys = SPECS
    return dict(status=status, specs={k: str(getattr(data, k)) for k in keys
                                      if getattr(data, k) not in (None, '', 'Unknown')})


def fetch(queue, vin):
    try:
        queue.put(lookup(vin, True))
    except Exception:
        queue.put(None)


class VehicleDialog(QDialog):
    def __init__(self, attributes):
        super().__init__()
        self.setWindowTitle('Vehicle profile')
        self.resize(570, 560)
        self.setStyleSheet("""
            QDialog, QLabel {background:#1b1c23;color:#e4e6ef}
            QLineEdit,QTableWidget,QPushButton,QHeaderView::section {
                background:#292b35;color:#edf0f8;border:1px solid #414452;padding:7px}
            QPushButton:hover {background:#46495c}
            QPushButton:disabled {color:#85889a}
            QPushButton#apply {background:#89ddc4;color:#171920;font-weight:bold}
            QTableWidget {alternate-background-color:#22242c}
        """)
        layout = QVBoxLayout(self)
        self.attrs = attributes.copy()
        self.details = self.attrs.pop('VIN', {})
        self.name = QLineEdit(attributes.get('Vehicle', {}).get('value', ''))
        self.vin = QLineEdit(self.details.get('value', ''))
        self.vin.setPlaceholderText('Optional · 17 characters')
        self.vin.setClearButtonEnabled(True)
        form = QFormLayout()
        form.addRow('Profile name', self.name)
        form.addRow('VIN', self.vin)
        layout.addLayout(form)
        layout.addWidget(QLabel('Online lookup sends this VIN to NHTSA. Offline lookup stays on this device.'))
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.offline = self.button(actions, 'Decode offline', lambda: self.decode(False))
        self.online = self.button(actions, 'Decode online', lambda: self.decode(True))
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(['Specification', 'Value'])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 200)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)
        footer = QHBoxLayout()
        layout.addLayout(footer)
        footer.addStretch()
        self.button(footer, 'Cancel', self.reject)
        self.apply = self.button(footer, 'Apply to vehicle', self.commit)
        self.apply.setObjectName('apply')
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.queue = SimpleQueue()
        self.suggestion = ''
        self.vin.textChanged.connect(self.clear_details)
        self.show_details(self.details)

    def button(self, row, text, callback):
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(callback)
        row.addWidget(button)
        return button

    def clear_details(self):
        if self.name.text() == self.suggestion:
            self.name.clear()
        self.show_details({})

    def show_details(self, result):
        self.details = result
        self.status.setText(result.get('status', 'Enter a name manually or decode a VIN to suggest one.'))
        specs = result.get('specs', {})
        self.table.setRowCount(0)
        for key in SPECS:
            if key in specs:
                row = self.table.rowCount()
                self.table.insertRow(row)
                label = {'gvwr':'GVWR', 'engine_displacement_l':'Displacement (L)'}.get(key, key.replace('_', ' ').capitalize())
                self.table.setItem(row, 0, QTableWidgetItem(label))
                self.table.setItem(row, 1, QTableWidgetItem(specs[key]))
        if specs and (not self.name.text().strip() or self.name.text() == self.suggestion):
            self.suggestion = ' '.join(specs[k] for k in ('year','make','model') if k in specs)
            if self.suggestion:
                self.name.setText(self.suggestion)

    def decode(self, online):
        try:
            vin = normalize(self.vin.text())
        except ValueError as error:
            self.status.setText(str(error))
            return
        if not online:
            self.show_details(lookup(vin, False))
            return
        self.status.setText('Looking up vehicle…')
        self.busy(True)
        Thread(target=fetch, args=(self.queue, vin), daemon=True).start()
        self.timer.start(80)

    def busy(self, active):
        for control in (self.vin, self.online, self.offline, self.apply):
            control.setEnabled(not active)

    def poll(self):
        if self.queue.empty():
            return
        self.timer.stop()
        self.busy(False)
        result = self.queue.get()
        if result is None:
            self.status.setText('Lookup failed. Try offline decoding.')
        else:
            self.show_details(result)

    def commit(self):
        name = self.name.text().strip()
        if not name:
            self.status.setText('Enter a vehicle name before applying.')
            return
        if self.vin.text().strip():
            try:
                vin = normalize(self.vin.text())
            except ValueError as error:
                self.status.setText(str(error))
                return
            if vin in name.upper():
                self.status.setText('Choose a name without the full VIN. Names appear in logs.')
                return
            self.attrs['VIN'] = dict(self.details, value=vin)
        self.attrs['Vehicle'] = dict(value=name, source='Manual')
        self.accept()
