# SPDX-License-Identifier: GPL-2.0-or-later
"""Processing algorithm: every feature of a layer gets the Makani number of its point."""
from qgis.core import (
    QgsCoordinateTransform,
    QgsFeature,
    QgsFields,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
)

from .. import compat, logic
from .base import HELP_FOOT, MakaniAlgorithm


def representative_point(geometry):
    """The point a feature is measured at: itself for a point, a point on the feature otherwise."""
    if geometry is None or geometry.isNull() or geometry.isEmpty():
        return None
    if geometry.type() == compat.GEOMETRY_POINT and not geometry.isMultipart():
        return geometry.asPoint()
    on_surface = geometry.pointOnSurface()
    if on_surface is None or on_surface.isNull() or on_surface.isEmpty():
        on_surface = geometry.centroid()
    if on_surface is None or on_surface.isNull() or on_surface.isEmpty():
        return None
    return on_surface.asPoint()


class PointsToNumbers(MakaniAlgorithm):
    INPUT = "INPUT"
    OUTSIDE = "OUTSIDE"
    OUTPUT = "OUTPUT"
    INSIDE_COUNT = "INSIDE_COUNT"
    OUTSIDE_COUNT = "OUTSIDE_COUNT"

    def name(self):
        return "pointstonumbers"

    def displayName(self):
        return "Points to Makani numbers"

    def shortHelpString(self):
        return (
            "<p>Adds the Dubai Makani number of each feature to a copy of the layer. The layer may be in any "
            "coordinate reference system: each point is taken to WGS 84 first. For a line or a polygon the "
            "number is that of a point on the feature.</p>"
            "<p>New fields:</p>"
            "<ul><li><b>makani</b>: ten digits as 12345 67890, the grid point nearest to the feature, to one "
            "metre</li>"
            "<li><b>mgrs</b>: the full MGRS reference</li>"
            "<li><b>makani_status</b>: <i>ok</i> inside Dubai, <i>outside Dubai</i>, <i>outside the grid "
            "zone</i> or <i>no geometry</i></li></ul>"
            "<p>Makani numbers exist only in the Emirate of Dubai, so by default a feature outside Dubai gets "
            "no number. The inside test uses a coarse outline drawn a little outside the emirate: near the "
            "border, check the official map.</p>"
            "<p>The plate on a building marks its entrance. A number worked out from a point you picked can "
            "differ from the plate by the distance between the two.</p>" + HELP_FOOT
        )

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.INPUT, "Layer", [compat.SOURCE_WITH_GEOMETRY]))
        self.addParameter(QgsProcessingParameterEnum(
            self.OUTSIDE, "A feature outside Dubai", options=list(logic.OUTSIDE_LABELS), defaultValue=0))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, "Layer with Makani numbers"))
        self.addOutput(QgsProcessingOutputNumber(self.INSIDE_COUNT, "Features inside Dubai"))
        self.addOutput(QgsProcessingOutputNumber(self.OUTSIDE_COUNT, "Features without a Makani number"))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        outside = logic.OUTSIDE_CHOICES[self.parameterAsEnum(parameters, self.OUTSIDE, context)]

        names = [f.name() for f in source.fields()]
        fields = QgsFields(source.fields())
        for name in ("makani", "mgrs", "makani_status"):
            unique = logic.unique_name(names, name)
            names.append(unique)
            fields.append(compat.field(unique, "string"))
        sink, sink_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields,
                                             source.wkbType(), source.sourceCrs())
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))

        crs = source.sourceCrs()
        transform = None
        if crs.isValid() and crs != compat.wgs84():
            transform = QgsCoordinateTransform(crs, compat.wgs84(), context.transformContext())
        elif not crs.isValid():
            feedback.pushWarning("The layer has no coordinate reference system: its coordinates are read as "
                                 "longitude and latitude in WGS 84.")

        count = source.featureCount()
        step = 100.0 / count if count and count > 0 else 0
        inside = without = 0
        reasons = {}
        for n, feature in enumerate(source.getFeatures()):
            if feedback.isCanceled():
                break
            point = representative_point(feature.geometry() if feature.hasGeometry() else None)
            if point is None:
                status, row = logic.NO_GEOMETRY, {"makani": None, "mgrs": None}
            else:
                try:
                    if transform is not None:
                        point = transform.transform(point)
                    status, row = logic.point_to_number(point.y(), point.x(), outside)
                except Exception:  # QgsCsException: the point cannot be taken to WGS 84
                    status, row = logic.OUTSIDE_ZONE, {"makani": None, "mgrs": None}
            if status == logic.OK:
                inside += 1
            else:
                without += 1
                reasons[status] = reasons.get(status, 0) + 1
            out = QgsFeature(fields)
            if feature.hasGeometry():
                out.setGeometry(feature.geometry())
            out.setAttributes(list(feature.attributes()) + [row["makani"], row["mgrs"], status])
            sink.addFeature(out, compat.FAST_INSERT)
            feedback.setProgress(int((n + 1) * step))

        feedback.pushInfo("%d features inside Dubai, %d elsewhere." % (inside, without))
        for status, k in sorted(reasons.items()):
            feedback.pushInfo("  %s: %d (%s)" % (status, k, logic.STATUS_HELP[status]))
        return {self.OUTPUT: sink_id, self.INSIDE_COUNT: inside, self.OUTSIDE_COUNT: without}
