# SPDX-License-Identifier: GPL-2.0-or-later
"""The Processing provider: the plugin's algorithms in the toolbox, in models and in batch runs."""
from qgis.core import QgsProcessingProvider
from qgis.PyQt.QtGui import QIcon

from . import __version__
from .algorithms import ALL
from .algorithms.base import ICON


class MakaniProvider(QgsProcessingProvider):
    def id(self):
        return "makani"

    def name(self):
        return "Makani (Dubai)"

    def longName(self):
        return "Makani numbers of Dubai"

    def versionInfo(self):
        return __version__

    def icon(self):
        return QIcon(ICON)

    def loadAlgorithms(self):
        for algorithm in ALL:
            self.addAlgorithm(algorithm())
