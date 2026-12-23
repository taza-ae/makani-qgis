# SPDX-License-Identifier: GPL-2.0-or-later
"""Expression functions, for the field calculator, labels and virtual fields."""
from qgis.core import QgsExpression, QgsGeometry, QgsPointXY, qgsfunction

from . import compat, logic

GROUP = "Makani"
NAMES = ("makani_to_point", "makani_from_lat_lon", "makani_format", "makani_is_valid")

# QGIS keeps a plain pointer to each registered function and leaves the object to Python. Without a
# reference here the objects are freed when register() returns, and the next expression that calls
# one of them crashes QGIS.
_registered = []


def register():
    """Define the functions. Called when the plugin starts; safe to call again after a reload."""
    unregister()

    @qgsfunction(args="auto", group=GROUP)
    def makani_to_point(number, feature, parent):
        """
        Returns the point of a Dubai Makani number as a geometry in WGS 84 (EPSG:4326), or NULL when the
        value is not a Makani number inside Dubai. For digits that read both as mainland Dubai and as
        Hatta, the mainland point is returned.
        <h4>Syntax</h4>
        <p>makani_to_point(<i>number</i>)</p>
        <h4>Example</h4>
        <p>makani_to_point('30032 95320') &rarr; Point (55.3121655 25.2646384)</p>
        <p>transform(makani_to_point("makani"), 'EPSG:4326', @layer_crs)</p>
        """
        status, points = logic.number_to_points(None if compat.is_null(number) else number)
        if not points:
            return None
        return QgsGeometry.fromPointXY(QgsPointXY(points[0]["lon"], points[0]["lat"]))

    @qgsfunction(args="auto", group=GROUP)
    def makani_from_lat_lon(latitude, longitude, feature, parent):
        """
        Returns the Makani number of a point given as latitude and longitude in WGS 84, or NULL outside Dubai.
        <h4>Syntax</h4>
        <p>makani_from_lat_lon(<i>latitude</i>, <i>longitude</i>)</p>
        <h4>Example</h4>
        <p>makani_from_lat_lon(25.2646384, 55.3121655) &rarr; '30032 95320'</p>
        <p>With a layer in another CRS:<br>
        makani_from_lat_lon(y(transform($geometry, @layer_crs, 'EPSG:4326')),
        x(transform($geometry, @layer_crs, 'EPSG:4326')))</p>
        """
        if compat.is_null(latitude) or compat.is_null(longitude):
            return None
        status, row = logic.point_to_number(latitude, longitude)
        return row["makani"]

    @qgsfunction(args="auto", group=GROUP)
    def makani_format(number, feature, parent):
        """
        Returns a Makani number written as 12345 67890, or NULL when the value is not ten digits. Reads
        numbers with a dash, without the space, in Arabic-Indic digits, or stored as a whole number.
        <h4>Syntax</h4>
        <p>makani_format(<i>number</i>)</p>
        <h4>Example</h4>
        <p>makani_format('3003295320') &rarr; '30032 95320'</p>
        """
        status, clean = logic.check_number(None if compat.is_null(number) else number)
        return clean

    @qgsfunction(args="auto", group=GROUP)
    def makani_is_valid(number, feature, parent):
        """
        Returns true when the value is ten digits with at least one reading inside Dubai.
        <h4>Syntax</h4>
        <p>makani_is_valid(<i>number</i>)</p>
        <h4>Example</h4>
        <p>makani_is_valid('30032 95320') &rarr; true</p>
        """
        status, clean = logic.check_number(None if compat.is_null(number) else number)
        return clean is not None

    _registered[:] = [makani_to_point, makani_from_lat_lon, makani_format, makani_is_valid]


def unregister():
    for name in NAMES:
        if QgsExpression.isFunctionName(name):
            QgsExpression.unregisterFunction(name)
    del _registered[:]
