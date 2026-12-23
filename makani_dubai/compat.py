# SPDX-License-Identifier: GPL-2.0-or-later
"""One place for the names that moved between QGIS 3.28 and QGIS 4.

QGIS 4 runs on Qt 6, where enum members are reached through their enum class,
and several QGIS enums moved into the `Qgis` namespace during the 3.x series.
Each constant below tries the current spelling first and the older one second,
so the rest of the plugin is written once.
"""
from qgis.core import (
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsFeatureSink,
    QgsField,
    QgsProcessing,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant


def _first(*getters):
    last = None
    for get in getters:
        try:
            return get()
        except (AttributeError, TypeError) as e:
            last = e
    raise last


# Processing source and sink kinds
SOURCE_TABLE = _first(lambda: Qgis.ProcessingSourceType.Vector, lambda: QgsProcessing.TypeVector)
SOURCE_WITH_GEOMETRY = _first(lambda: Qgis.ProcessingSourceType.VectorAnyGeometry,
                              lambda: QgsProcessing.TypeVectorAnyGeometry)
SINK_POINT = _first(lambda: Qgis.ProcessingSourceType.VectorPoint, lambda: QgsProcessing.TypeVectorPoint)

# geometry
WKB_POINT = _first(lambda: Qgis.WkbType.Point, lambda: QgsWkbTypes.Point)
WKB_NONE = _first(lambda: Qgis.WkbType.NoGeometry, lambda: QgsWkbTypes.NoGeometry)
GEOMETRY_POINT = _first(lambda: Qgis.GeometryType.Point, lambda: QgsWkbTypes.PointGeometry)

FAST_INSERT = _first(lambda: QgsFeatureSink.Flag.FastInsert, lambda: QgsFeatureSink.FastInsert)

INFO = _first(lambda: Qgis.MessageLevel.Info, lambda: Qgis.Info)
WARNING = _first(lambda: Qgis.MessageLevel.Warning, lambda: Qgis.Warning)
SUCCESS = _first(lambda: Qgis.MessageLevel.Success, lambda: Qgis.Success)


def _field_types():
    """QgsField takes QMetaType.Type from QGIS 3.38; before that, QVariant.Type."""
    try:
        from qgis.PyQt.QtCore import QMetaType
        kinds = {"string": QMetaType.Type.QString, "double": QMetaType.Type.Double, "bool": QMetaType.Type.Bool}
        QgsField("probe", kinds["string"])
        return kinds
    except Exception:  # an older QGIS: any failure here means "use the old spelling"
        return {"string": QVariant.String, "double": QVariant.Double, "bool": QVariant.Bool}


_KINDS = _field_types()


def field(name, kind, length=0, precision=0):
    """A QgsField of kind "string", "double" or "bool"."""
    return QgsField(name, _KINDS[kind], "", length, precision)


def wgs84():
    return QgsCoordinateReferenceSystem("EPSG:4326")


def is_null(value):
    """True for None and for the NULL of a QGIS attribute."""
    if value is None:
        return True
    try:
        from qgis.core import NULL
        return value == NULL
    except ImportError:
        return False
