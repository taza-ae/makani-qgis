# SPDX-License-Identifier: GPL-2.0-or-later
"""The plugin object QGIS talks to: menu entries, toolbar buttons, provider, expressions."""
import os

from qgis.core import QgsApplication
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from . import expressions
from .provider import MakaniProvider

MENU = "Makani (Dubai)"
ICONS = os.path.join(os.path.dirname(__file__), "icons")


class MakaniPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.provider = None
        self.actions = []
        self.toolbar_actions = []
        self.dialog = None
        self.tool = None

    # -- Processing ------------------------------------------------------
    def initProcessing(self):
        if self.provider is None:
            self.provider = MakaniProvider()
            QgsApplication.processingRegistry().addProvider(self.provider)

    # -- interface -------------------------------------------------------
    def _action(self, text, slot, icon=None, tip=None, checkable=False, toolbar=False):
        action = QAction(QIcon(os.path.join(ICONS, icon)) if icon else QIcon(), text, self.iface.mainWindow())
        action.setCheckable(checkable)
        if tip:
            action.setStatusTip(tip)
            action.setToolTip(tip)
        action.triggered.connect(slot)
        self.iface.addPluginToVectorMenu(MENU, action)
        if toolbar:
            self.iface.addVectorToolBarIcon(action)
            self.toolbar_actions.append(action)
        self.actions.append(action)
        return action

    def initGui(self):
        self.initProcessing()
        expressions.register()
        self._action("Go to a Makani number…", self.show_dialog, "makani.svg",
                     "Type a Dubai Makani number and zoom to it", toolbar=True)
        self.read_action = self._action("Read the Makani number of a map point", self.toggle_tool,
                                        "makani_read.svg", "Click the map to read and copy the Makani number",
                                        checkable=True, toolbar=True)
        self._action("Makani numbers to points (a whole table)…", lambda: self.run("makani:numberstopoints"))
        self._action("Points to Makani numbers (a whole layer)…", lambda: self.run("makani:pointstonumbers"))
        self._action("Check Makani numbers…", lambda: self.run("makani:checknumbers"))

    def unload(self):
        if self.tool is not None:
            self.iface.mapCanvas().unsetMapTool(self.tool)
            self.tool = None
        for action in self.actions:
            self.iface.removePluginVectorMenu(MENU, action)
        for action in self.toolbar_actions:
            self.iface.removeVectorToolBarIcon(action)
        self.actions = []
        self.toolbar_actions = []
        if self.dialog is not None:
            self.dialog.close()
            self.dialog = None
        expressions.unregister()
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
            self.provider = None

    # -- what the entries do ----------------------------------------------
    def show_dialog(self):
        if self.dialog is None:
            from .dialog import MakaniDialog
            self.dialog = MakaniDialog(self.iface)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def toggle_tool(self, checked=False):
        canvas = self.iface.mapCanvas()
        if self.tool is None:
            from .map_tool import ReadMakaniTool
            self.tool = ReadMakaniTool(self.iface, self.read_action)
        if checked:
            canvas.setMapTool(self.tool)
        else:
            canvas.unsetMapTool(self.tool)

    def run(self, algorithm_id):
        import processing
        processing.execAlgorithmDialog(algorithm_id, {})
