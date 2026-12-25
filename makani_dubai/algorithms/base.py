# SPDX-License-Identifier: GPL-2.0-or-later
"""What the three algorithms share."""
import os

from qgis.core import QgsProcessingAlgorithm
from qgis.PyQt.QtGui import QIcon

ICON = os.path.join(os.path.dirname(os.path.dirname(__file__)), "icons", "makani.svg")

HELP_FOOT = (
    "<p>Makani is the address system of Dubai Municipality and covers the Emirate of Dubai only. "
    "Official map: <a href=\"https://www.makani.ae/\">makani.ae</a>.</p>"
    "<p>Made by <a href=\"https://taza.ae/\">Taza</a>, the best map of Dubai property: open, free, with AI chat. The conversion is the "
    "open <a href=\"https://github.com/taza-ae/makani\">makani</a> package.</p>"
)


class MakaniAlgorithm(QgsProcessingAlgorithm):
    def createInstance(self):
        return self.__class__()

    def group(self):
        return ""

    def groupId(self):
        return ""

    def icon(self):
        return QIcon(ICON)

    def helpUrl(self):
        return "https://github.com/taza-ae/makani-qgis#readme"

    def tags(self):
        return ["makani", "dubai", "uae", "address", "geocode", "mgrs", "hatta"]
