# SPDX-License-Identifier: GPL-2.0-or-later
"""Processing algorithm: check a column of Makani numbers and write them in one form."""
from qgis.core import (
    QgsFeature,
    QgsFields,
    QgsProcessingException,
    QgsProcessingOutputNumber,
    QgsProcessingParameterFeatureSink,
    QgsProcessingParameterFeatureSource,
    QgsProcessingParameterField,
)

from .. import compat, logic
from .base import HELP_FOOT, MakaniAlgorithm


class CheckNumbers(MakaniAlgorithm):
    INPUT = "INPUT"
    FIELD = "FIELD"
    OUTPUT = "OUTPUT"
    GOOD_COUNT = "GOOD_COUNT"
    BAD_COUNT = "BAD_COUNT"

    def name(self):
        return "checknumbers"

    def displayName(self):
        return "Check Makani numbers"

    def shortHelpString(self):
        return (
            "<p>Reads a column of Dubai Makani numbers and adds two fields to a copy of the table, leaving "
            "geometry and attributes as they are:</p>"
            "<ul><li><b>makani_clean</b>: the number as 12345 67890, or empty when it cannot be read</li>"
            "<li><b>makani_status</b>: <i>ok</i>; <i>two readings</i> (the digits read both as mainland "
            "Dubai and as Hatta); <i>outside Dubai</i> (ten digits, no reading inside the emirate); "
            "<i>not a Makani number</i> (not ten digits); <i>empty</i></li></ul>"
            "<p>Use it before a join or a geocoding run: it finds typing errors, numbers that lost a leading "
            "zero in a spreadsheet, and codes from other systems.</p>"
            "<p>A number with status <i>ok</i> is a valid grid point inside Dubai. Whether a plate with that "
            "number exists is a question for the official map.</p>" + HELP_FOOT
        )

    def initAlgorithm(self, config=None):
        self.addParameter(QgsProcessingParameterFeatureSource(
            self.INPUT, "Table or layer with Makani numbers", [compat.SOURCE_TABLE]))
        self.addParameter(QgsProcessingParameterField(
            self.FIELD, "Field with the Makani number", parentLayerParameterName=self.INPUT))
        self.addParameter(QgsProcessingParameterFeatureSink(self.OUTPUT, "Checked"))
        self.addOutput(QgsProcessingOutputNumber(self.GOOD_COUNT, "Numbers inside Dubai"))
        self.addOutput(QgsProcessingOutputNumber(self.BAD_COUNT, "Rows without a usable number"))

    def processAlgorithm(self, parameters, context, feedback):
        source = self.parameterAsSource(parameters, self.INPUT, context)
        if source is None:
            raise QgsProcessingException(self.invalidSourceError(parameters, self.INPUT))
        field_name = self.parameterAsString(parameters, self.FIELD, context)
        index = source.fields().lookupField(field_name)
        if index < 0:
            raise QgsProcessingException("The field '%s' is not in the input." % field_name)

        names = [f.name() for f in source.fields()]
        fields = QgsFields(source.fields())
        for name in ("makani_clean", "makani_status"):
            unique = logic.unique_name(names, name)
            names.append(unique)
            fields.append(compat.field(unique, "string"))
        sink, sink_id = self.parameterAsSink(parameters, self.OUTPUT, context, fields,
                                             source.wkbType(), source.sourceCrs())
        if sink is None:
            raise QgsProcessingException(self.invalidSinkError(parameters, self.OUTPUT))

        count = source.featureCount()
        step = 100.0 / count if count and count > 0 else 0
        good = bad = 0
        seen = {}
        for n, feature in enumerate(source.getFeatures()):
            if feedback.isCanceled():
                break
            value = feature.attributes()[index]
            status, number = logic.check_number(None if compat.is_null(value) else value)
            if number:
                good += 1
            else:
                bad += 1
            seen[status] = seen.get(status, 0) + 1
            out = QgsFeature(fields)
            if feature.hasGeometry():
                out.setGeometry(feature.geometry())
            out.setAttributes(list(feature.attributes()) + [number, status])
            sink.addFeature(out, compat.FAST_INSERT)
            feedback.setProgress(int((n + 1) * step))

        for status, k in sorted(seen.items()):
            feedback.pushInfo("%s: %d (%s)" % (status, k, logic.STATUS_HELP[status]))
        return {self.OUTPUT: sink_id, self.GOOD_COUNT: good, self.BAD_COUNT: bad}
