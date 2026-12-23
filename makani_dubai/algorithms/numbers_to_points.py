# SPDX-License-Identifier: GPL-2.0-or-later
"""Processing algorithm: a table with Makani numbers becomes a point layer."""
from qgis.core import (
    QgsFeature,
    QgsFields,
    QgsGeometry,
    QgsPointXY,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterEnum,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
)

from .. import compat, logic
from .base import HELP_FOOT, MakaniAlgorithm


class NumbersToPoints(MakaniAlgorithm):
    INPUT = "INPUT"
    FIELD = "FIELD"
    HATTA = "HATTA"
    OUTPUT = "OUTPUT"
    NOT_PLACED = "NOT_PLACED"
    PLACED_COUNT = "PLACED_COUNT"
    NOT_PLACED_COUNT = "NOT_PLACED_COUNT"

    def name(self):
        return "numberstopoints"

    def displayName(self):
        return "Makani numbers to points"

    def shortHelpString(self):
        return (
            "<p>Turns a table or layer that holds Dubai Makani numbers into a point layer in WGS 84 "
            "(EPSG:4326). A Makani number is the ten digits on the plate by a building's entrance, "
            "for example <b>30032 95320</b>. The conversion is plain arithmetic and runs offline.</p>"
            "<p>The number may be written with or without the space, with a dash, with the word Makani in "
            "front, in Arabic-Indic digits, or stored as a whole number that lost its leading zero.</p>"
            "<p>Every row keeps its attributes and gains:</p>"
            "<ul><li><b>makani</b>: the number as 12345 67890</li>"
            "<li><b>makani_status</b>: <i>ok</i>, or <i>two readings</i> when the digits read both as "
            "mainland Dubai and as Hatta</li>"
            "<li><b>mgrs</b>: the full MGRS reference, which the official Makani search accepts</li>"
            "<li><b>region</b>: dubai or hatta</li>"
            "<li><b>lat</b>, <b>lon</b></li></ul>"
            "<p><b>Hatta.</b> A Makani number leaves out the letters of its 100 km grid square, and the "
            "digits of a Hatta number also read as a point in the desert of mainland Dubai, 100 km to the "
            "west. Such rows are marked <i>two readings</i>. The default keeps the mainland point; for data "
            "from Hatta choose the Hatta reading, or keep both and pick by eye.</p>"
            "<p>Rows whose value is empty, is not ten digits, or falls outside Dubai get no point. Ask for "
            "the second output to receive them as a table with the reason.</p>"
            "<p>The point is the grid point of the number, exact to one metre. Whether a plate with that "
            "number exists is a question for the official map.</p>" + HELP_FOOT
        )

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.INPUT, "Table or layer with Makani numbers", [compat.SOURCE_TABLE]))
        self.addParameter(QgsProcessingParameterField(
            self.FIELD, "Field with the Makani number", parentLayerParameterName=self.INPUT))
        self.addParameter(QgsProcessingParameterEnum(
            self.HATTA, "A number that reads both as mainland Dubai and as Hatta",
            options=list(logic.HATTA_LABELS), defaultValue=0))
        self.addParameter(QgsProcessingParameterFeatureSink(
            self.OUTPUT, "Makani points", compat.SINK_POINT))
        self.addParameter(QgsProcessingParameterFeatureSink(
            self.NOT_PLACED, "Rows that could not be placed", compat.SOURCE_TABLE,
            optional=True, createByDefault=False))
        self.addOutput(QgsProcessingOutputNumber(self.PLACED_COUNT, "Rows placed"))
        self.addOutput(QgsProcessingOutputNumber(self.NOT_PLACED_COUNT, "Rows not placed"))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        field_name = self.parameterAsString(parameters, self.FIELD, context)
        index = source.fields().lookupField(field_name)
        if index < 0:
            raise QgsProcessingException("The field '%s' is not in the input." % field_name)
        hatta = logic.HATTA_CHOICES[self.parameterAsEnum(parameters, self.HATTA, context)]

        names = [f.name() for f in source.fields()]
        fields = QgsFields(source.fields())
        for name, kind in (("makani", "string"), ("makani_status", "string"), ("mgrs", "string"),
                           ("region", "string"), ("lat", "double"), ("lon", "double")):
            unique = logic.unique_name(names, name)
            names.append(unique)
            fields.append(compat.field(unique, kind, 0, 7 if kind == "double" else 0))
        sink, sink_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields,
                                             compat.WKB_POINT, compat.wgs84())
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))

        rest_fields = QgsFields(source.fields())
        rest_fields.append(compat.field(logic.unique_name([f.name() for f in source.fields()], "makani_status"),
                                        "string"))
        rest, rest_id = self.parameterAsSink(parameters, self.NOT_PLACED, context, rest_fields,
                                             compat.WKB_NONE, source.sourceCrs())

        count = source.featureCount()
        step = 100.0 / count if count and count > 0 else 0
        placed = not_placed = two = 0
        reasons = {}
        for n, feature in enumerate(source.getFeatures()):
            if feedback.isCanceled():
                break
            value = feature.attributes()[index]
            status, points = logic.number_to_points(None if compat.is_null(value) else value, hatta)
            attributes = list(feature.attributes())
            if points:
                placed += 1
                two += status == logic.AMBIGUOUS
                for p in points:
                    out = QgsFeature(fields)
                    out.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(p["lon"], p["lat"])))
                    out.setAttributes(attributes + [p["makani"], status, p["mgrs"], p["region"], p["lat"], p["lon"]])
                    sink.addFeature(out, compat.FAST_INSERT)
            else:
                not_placed += 1
                reasons[status] = reasons.get(status, 0) + 1
                if rest is not None:
                    out = QgsFeature(rest_fields)
                    out.setAttributes(attributes + [status])
                    rest.addFeature(out, compat.FAST_INSERT)
            feedback.setProgress(int((n + 1) * step))

        feedback.pushInfo("%d rows placed, %d not placed." % (placed, not_placed))
        if two:
            feedback.pushInfo("%d numbers read both as mainland Dubai and as Hatta (makani_status = '%s')."
                              % (two, logic.AMBIGUOUS))
        for status, k in sorted(reasons.items()):
            feedback.pushInfo("  %s: %d (%s)" % (status, k, logic.STATUS_HELP[status]))
        result = {self.OUTPUT: sink_id, self.PLACED_COUNT: placed, self.NOT_PLACED_COUNT: not_placed}
        if rest_id:
            result[self.NOT_PLACED] = rest_id
        return result
