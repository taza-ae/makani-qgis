# SPDX-License-Identifier: GPL-2.0-or-later
"""The small window: type a Makani number (or latitude, longitude), see it, go to it."""
import contextlib

from qgis.core import (
    QgsCoordinateTransform,
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from . import compat, logic

LAYER_NAME = "Makani points"


class MakaniDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent or iface.mainWindow())
        self.iface = iface
        self.points = []
        self.setWindowTitle("Makani number")
        self.setMinimumWidth(460)

        box = QVBoxLayout(self)
        box.addWidget(QLabel("Makani number, or latitude and longitude:"))
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("30032 95320   or   25.26464, 55.31217")
        self.edit.setClearButtonEnabled(True)
        box.addWidget(self.edit)

        self.result = QLabel("")
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.result.setMinimumHeight(54)
        box.addWidget(self.result)

        row = QHBoxLayout()
        self.zoom_button = QPushButton("Zoom to")
        self.add_button = QPushButton("Add to a layer")
        self.copy_button = QPushButton("Copy")
        for button in (self.zoom_button, self.add_button, self.copy_button):
            row.addWidget(button)
        box.addLayout(row)

        links = QHBoxLayout()
        self.official_button = QPushButton("Official map (makani.ae)")
        self.taza_button = QPushButton("Home prices around it (taza.ae)")
        links.addWidget(self.official_button)
        links.addWidget(self.taza_button)
        box.addLayout(links)

        note = QLabel("Works offline. The point is the grid point of the number, exact to one metre; "
                      "Makani covers the Emirate of Dubai only.")
        note.setWordWrap(True)
        note.setEnabled(False)
        box.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

        self.edit.textChanged.connect(self.read)
        self.edit.returnPressed.connect(self.zoom)
        self.zoom_button.clicked.connect(self.zoom)
        self.add_button.clicked.connect(self.add)
        self.copy_button.clicked.connect(self.copy)
        self.official_button.clicked.connect(self.open_official)
        self.taza_button.clicked.connect(self.open_taza)
        self.read("")

    # ------------------------------------------------------------------
    def read(self, text):
        found = logic.read_any(text)
        self.points = found["points"]
        self.result.setText(found["message"])
        for button in (self.zoom_button, self.add_button, self.copy_button, self.official_button, self.taza_button):
            button.setEnabled(bool(self.points))

    def _on_canvas(self, point):
        """A WGS 84 point in the coordinates of the map canvas."""
        canvas = self.iface.mapCanvas()
        crs = canvas.mapSettings().destinationCrs()
        xy = QgsPointXY(point["lon"], point["lat"])
        if crs.isValid() and crs != compat.wgs84():
            xy = QgsCoordinateTransform(compat.wgs84(), crs, QgsProject.instance()).transform(xy)
        return xy

    def zoom(self):
        if not self.points:
            return
        canvas = self.iface.mapCanvas()
        try:
            xy = self._on_canvas(self.points[0])
        except Exception:  # QgsCsException: the map's CRS does not cover Dubai
            self.result.setText("The map's coordinate reference system does not cover this point.")
            return
        canvas.setCenter(xy)
        if canvas.scale() > 5000:
            canvas.zoomScale(2500)
        canvas.refresh()
        with contextlib.suppress(Exception):  # flashing is a nicety; the zoom has already happened
            canvas.flashGeometries([QgsGeometry.fromPointXY(QgsPointXY(p["lon"], p["lat"])) for p in self.points],
                                   compat.wgs84())

    def _layer(self):
        project = QgsProject.instance()
        for layer in project.mapLayersByName(LAYER_NAME):
            if isinstance(layer, QgsVectorLayer) and layer.fields().lookupField("makani") >= 0:
                return layer
        layer = QgsVectorLayer(
            "Point?crs=EPSG:4326&field=makani:string(11)&field=mgrs:string(20)&field=region:string(8)"
            "&field=lat:double&field=lon:double", LAYER_NAME, "memory")
        project.addMapLayer(layer)
        return layer

    def add(self):
        if not self.points:
            return
        layer = self._layer()
        features = []
        for p in self.points:
            feature = QgsFeature(layer.fields())
            feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(p["lon"], p["lat"])))
            feature.setAttributes([p["makani"], p["mgrs"], p["region"], p["lat"], p["lon"]])
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        layer.updateExtents()
        layer.triggerRepaint()
        self.iface.messageBar().pushMessage("Makani", "%s added to the layer '%s'."
                                            % (self.points[0]["makani"], LAYER_NAME), compat.SUCCESS, 5)

    def copy(self):
        if self.points:
            p = self.points[0]
            QApplication.clipboard().setText("%s\t%.7f\t%.7f" % (p["makani"], p["lat"], p["lon"]))

    def open_official(self):
        if self.points:
            QDesktopServices.openUrl(QUrl(logic.official_map_url(self.points[0]["makani"])))

    def open_taza(self):
        if self.points:
            p = self.points[0]
            QDesktopServices.openUrl(QUrl(logic.taza_map_url(p["lat"], p["lon"])))
