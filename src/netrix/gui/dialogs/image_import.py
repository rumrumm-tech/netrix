"""Review what was recognised in a picture before anything is added."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from netrix.core.library import Category, DeviceRegistry
from netrix.core.vision.recognize import Recognition

CATEGORIES = (Category.ROUTER, Category.SWITCH, Category.END_DEVICE, Category.SERVER,
              Category.WIRELESS)


class ImageImportDialog(QDialog):
    def __init__(self, recognition: Recognition, registry: DeviceRegistry,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.recognition = recognition
        self.setWindowTitle(self.tr("Topology from Image"))
        self.resize(620, 520)
        intro = QLabel(self.tr("Check what was recognised. Untick wrong rows, fix names and models; the new devices are marked for review."))  # noqa: E501
        intro.setWordWrap(True)
        self.table = QTableWidget(len(recognition.devices), 3, self)
        self.table.setObjectName("recognisedDevices")
        self.table.setHorizontalHeaderLabels([self.tr("Device"), self.tr("Model"),
                                              self.tr("Certainty")])
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.models: list[QComboBox] = []
        for row, device in enumerate(recognition.devices):
            name = QTableWidgetItem(device.hostname)
            name.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
                          | Qt.ItemFlag.ItemIsEditable)
            name.setCheckState(Qt.CheckState.Checked)
            combo = QComboBox(self.table)
            for category in CATEGORIES:
                for definition in registry.by_category(category):
                    combo.addItem(definition.display_name, definition.id)
            combo.setCurrentIndex(max(combo.findData(device.model_ref), 0))
            certainty = QTableWidgetItem(f"%{round(device.confidence * 100)}")
            certainty.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row, 0, name)
            self.table.setCellWidget(row, 1, combo)
            self.table.setItem(row, 2, certainty)
            self.models.append(combo)
        self.table.resizeColumnToContents(0)
        self.links_check = QCheckBox(self.tr("Also add the %1 connections that were found")
                                     .replace("%1", str(len(recognition.links))), self)
        self.links_check.setChecked(bool(recognition.links))
        self.links_check.setEnabled(bool(recognition.links))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel, self)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addWidget(self.table, 1)
        layout.addWidget(self.links_check)
        layout.addWidget(buttons)

    def selection(self) -> tuple[list[tuple[int, str, str]], bool]:
        """(index, hostname, model) of ticked rows, and whether to add links."""
        rows = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None or item.checkState() != Qt.CheckState.Checked:
                continue
            name = item.text().strip() or self.recognition.devices[row].hostname
            rows.append((row, name, str(self.models[row].currentData())))
        return rows, self.links_check.isChecked()
