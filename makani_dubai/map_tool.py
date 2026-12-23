# SPDX-License-Identifier: GPL-2.0-or-later
"""Map tool: click the map, read the Makani number of that point."""
from qgis.core import QgsCoordinateTransform, QgsProject
from qgis.gui import QgsMapToolEmitPoint
from qgis.PyQt.QtWidgets import QApplication

from . import compat, logic


class ReadMakaniTool(QgsMapToolEmitPoint):
    def __init__(self, iface, action):
        super().__init__(iface.mapCanvas())
        self.iface = iface
        self.setAction(action)
        self.canvasClicked.connect(self.clicked)

    def clicked(self, point, button=None):
        canvas = self.iface.mapCanvas()
        crs = canvas.mapSettings().destinationCrs()
        bar = self.iface.messageBar()
        try:
            if crs.isValid() and crs != compat.wgs84():
                point = QgsCoordinateTransform(crs, compat.wgs84(), QgsProject.instance()).transform(point)
            status, row = logic.point_to_number(point.y(), point.x())
        except Exception:  # QgsCsException: the click cannot be taken to WGS 84
            status, row = logic.OUTSIDE_ZONE, {"makani": None}
        if status == logic.OK:
            QApplication.clipboard().setText(row["makani"])
            bar.pushMessage("Makani", "%s  ·  MGRS %s  ·  copied" % (row["makani"], row["mgrs"]),
                            compat.SUCCESS, 10)
        else:
            bar.pushMessage("Makani", "This point is %s. Makani numbers exist only in the Emirate of Dubai."
                            % status, compat.WARNING, 6)
