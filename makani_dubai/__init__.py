# SPDX-License-Identifier: GPL-2.0-or-later
"""Makani Dubai: Dubai Makani numbers to points and back, for QGIS."""

__version__ = "0.1.0"


def classFactory(iface):
    from .plugin import MakaniPlugin
    return MakaniPlugin(iface)
