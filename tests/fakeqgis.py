"""A stand-in for the QGIS Python API, small enough to read in one sitting.

It lets the plugin's own code run where QGIS is not installed: the algorithms move
real values through fake sources and sinks, the plugin object adds and removes its
menu entries on a fake interface. It proves the plugin's logic and wiring, not the
QGIS API itself: tests/test_in_qgis.py does that inside a real QGIS.
"""
import math
import sys
import types


class Anything:
    """Accepts any call and any attribute; used for widgets and signals."""

    def __init__(self, *args, **kwargs):
        self.args, self.kwargs = args, kwargs

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = Anything()
        object.__setattr__(self, name, value)
        return value

    def __call__(self, *args, **kwargs):
        return Anything()

    def __iter__(self):
        return iter(())


class _Null:
    def __eq__(self, other):
        return other is None or isinstance(other, _Null)

    def __hash__(self):
        return 0

    def __repr__(self):
        return "NULL"


NULL = _Null()


def _enum(**members):
    return type("Enum", (), members)


class Qgis:
    ProcessingSourceType = _enum(Vector="table", VectorAnyGeometry="any geometry", VectorPoint="point")
    WkbType = _enum(Point="Point", NoGeometry="NoGeometry", Polygon="Polygon")
    GeometryType = _enum(Point="point geometry", Polygon="polygon geometry")
    MessageLevel = _enum(Info="info", Warning="warning", Success="success")


class QgsFeatureSink:
    Flag = _enum(FastInsert="fast")


class QgsField:
    def __init__(self, name, kind=None, type_name="", length=0, precision=0):
        self._name, self.kind = name, kind

    def name(self):
        return self._name


class QgsFields:
    def __init__(self, other=None):
        self._fields = list(other._fields) if other is not None else []

    def append(self, field):
        self._fields.append(field)
        return True

    def lookupField(self, name):
        for i, f in enumerate(self._fields):
            if f.name().lower() == str(name).lower():
                return i
        return -1

    def names(self):
        return [f.name() for f in self._fields]

    def __iter__(self):
        return iter(self._fields)

    def __len__(self):
        return len(self._fields)


class QgsPointXY:
    def __init__(self, x, y):
        self._x, self._y = float(x), float(y)

    def x(self):
        return self._x

    def y(self):
        return self._y


class QgsGeometry:
    def __init__(self, points=None, kind=None):
        self.points = list(points or [])
        self.kind = kind

    @staticmethod
    def fromPointXY(point):
        return QgsGeometry([point], Qgis.GeometryType.Point)

    @staticmethod
    def fromRing(points):
        return QgsGeometry(points, Qgis.GeometryType.Polygon)

    def isNull(self):
        return not self.points

    def isEmpty(self):
        return not self.points

    def type(self):
        return self.kind

    def isMultipart(self):
        return False

    def asPoint(self):
        if self.kind != Qgis.GeometryType.Point:
            raise TypeError("not a point")
        return self.points[0]

    def pointOnSurface(self):
        x = sum(p.x() for p in self.points) / len(self.points)
        y = sum(p.y() for p in self.points) / len(self.points)
        return QgsGeometry.fromPointXY(QgsPointXY(x, y))

    centroid = pointOnSurface


class QgsFeature:
    def __init__(self, fields=None):
        self._fields, self._attributes, self._geometry = fields, [], None

    def setGeometry(self, geometry):
        self._geometry = geometry

    def geometry(self):
        return self._geometry

    def hasGeometry(self):
        return self._geometry is not None and not self._geometry.isNull()

    def setAttributes(self, attributes):
        self._attributes = list(attributes)

    def attributes(self):
        return list(self._attributes)


class QgsCoordinateReferenceSystem:
    def __init__(self, authid=""):
        self._authid = authid

    def isValid(self):
        return bool(self._authid)

    def authid(self):
        return self._authid

    def __eq__(self, other):
        return isinstance(other, QgsCoordinateReferenceSystem) and other._authid == self._authid

    def __ne__(self, other):
        return not self == other


class QgsCoordinateTransform:
    """Web Mercator <-> WGS 84 only: enough to check that the plugin transforms at all."""
    R = 6378137.0

    def __init__(self, source, destination, context=None):
        self.pair = (source.authid(), destination.authid())

    def transform(self, point):
        if self.pair == ("EPSG:3857", "EPSG:4326"):
            lon = math.degrees(point.x() / self.R)
            lat = math.degrees(2 * math.atan(math.exp(point.y() / self.R)) - math.pi / 2)
            return QgsPointXY(lon, lat)
        if self.pair == ("EPSG:4326", "EPSG:3857"):
            x = math.radians(point.x()) * self.R
            y = math.log(math.tan(math.pi / 4 + math.radians(point.y()) / 2)) * self.R
            return QgsPointXY(x, y)
        raise ValueError("the fake transform knows only EPSG:3857 and EPSG:4326, not %s -> %s" % self.pair)


class QgsProcessingException(Exception):
    pass


class _Parameter:
    def __init__(self, name, description="", *args, **kwargs):
        self._name, self.description, self.args, self.kwargs = name, description, args, kwargs

    def name(self):
        return self._name


QgsProcessingParameterFeatureSource = type("QgsProcessingParameterFeatureSource", (_Parameter,), {})
QgsProcessingParameterFeatureSink = type("QgsProcessingParameterFeatureSink", (_Parameter,), {})
QgsProcessingParameterField = type("QgsProcessingParameterField", (_Parameter,), {})
QgsProcessingParameterEnum = type("QgsProcessingParameterEnum", (_Parameter,), {})
QgsProcessingOutputNumber = type("QgsProcessingOutputNumber", (_Parameter,), {})


class Source:
    """What parameterAsSource hands to an algorithm."""

    def __init__(self, field_names, rows, crs="EPSG:4326", wkb=Qgis.WkbType.NoGeometry):
        self._fields = QgsFields()
        for name in field_names:
            self._fields.append(QgsField(name))
        self._features = []
        for row in rows:
            attributes, geometry = row if isinstance(row, tuple) else (row, None)
            feature = QgsFeature(self._fields)
            feature.setAttributes(attributes)
            if geometry is not None:
                feature.setGeometry(geometry)
            self._features.append(feature)
        self._crs, self._wkb = QgsCoordinateReferenceSystem(crs), wkb

    def fields(self):
        return self._fields

    def featureCount(self):
        return len(self._features)

    def getFeatures(self):
        return iter(self._features)

    def sourceCrs(self):
        return self._crs

    def wkbType(self):
        return self._wkb


class Sink:
    def __init__(self, fields, wkb, crs):
        self.fields, self.wkb, self.crs, self.features = fields, wkb, crs, []

    def addFeature(self, feature, flag=None):
        assert len(feature.attributes()) == len(self.fields), "attribute count must match the fields"
        self.features.append(feature)
        return True

    def table(self):
        names = self.fields.names()
        return [dict(zip(names, f.attributes())) for f in self.features]


class Feedback:
    def __init__(self):
        self.info, self.warnings, self.progress = [], [], []

    def isCanceled(self):
        return False

    def setProgress(self, value):
        self.progress.append(value)

    def pushInfo(self, text):
        self.info.append(text)

    def pushWarning(self, text):
        self.warnings.append(text)


class Context:
    def transformContext(self):
        return None


class QgsProcessingAlgorithm:
    def __init__(self):
        self.parameters, self.outputs, self.sinks = [], [], {}

    def addParameter(self, parameter):
        self.parameters.append(parameter)

    def addOutput(self, output):
        self.outputs.append(output)

    def parameterAsSource(self, parameters, name, context):
        return parameters.get(name)

    def parameterAsString(self, parameters, name, context):
        return str(parameters.get(name, ""))

    def parameterAsEnum(self, parameters, name, context):
        return int(parameters.get(name, 0))

    def parameterAsSink(self, parameters, name, context, fields, wkb, crs):
        if not parameters.get(name):
            return None, None
        self.sinks[name] = Sink(fields, wkb, crs)
        return self.sinks[name], "sink:" + name

    def invalidSourceError(self, parameters, name):
        return "no source for " + name

    def invalidSinkError(self, parameters, name):
        return "no sink for " + name


class QgsProcessingProvider:
    def __init__(self):
        self.algorithms = []

    def addAlgorithm(self, algorithm):
        self.algorithms.append(algorithm)


class _Registry:
    def __init__(self):
        self.providers = []

    def addProvider(self, provider):
        provider.loadAlgorithms()
        self.providers.append(provider)
        return True

    def removeProvider(self, provider):
        self.providers.remove(provider)


class QgsApplication:
    _registry = _Registry()

    @classmethod
    def processingRegistry(cls):
        return cls._registry


class QgsExpression:
    functions = {}

    @classmethod
    def isFunctionName(cls, name):
        return name in cls.functions

    @classmethod
    def unregisterFunction(cls, name):
        return cls.functions.pop(name, None) is not None


def qgsfunction(args="auto", group="custom", **kwargs):
    def wrap(function):
        QgsExpression.functions[function.__name__] = function
        return function
    return wrap


class QgsMapToolEmitPoint:
    def __init__(self, canvas):
        self._canvas = canvas
        self.canvasClicked = Anything()
        self.action = None

    def setAction(self, action):
        self.action = action

    def canvas(self):
        return self._canvas


class Canvas(Anything):
    def __init__(self, crs="EPSG:3857"):
        super().__init__()
        self.crs, self.tool = QgsCoordinateReferenceSystem(crs), None

    def mapSettings(self):
        settings = Anything()
        settings.destinationCrs = lambda: self.crs
        return settings

    def scale(self):
        return self.__dict__.get("_scale", 100000.0)

    def zoomScale(self, scale):
        self.__dict__["_scale"] = scale

    def setCenter(self, point):
        self.__dict__["centre"] = point

    def setMapTool(self, tool):
        self.tool = tool

    def unsetMapTool(self, tool):
        if self.tool is tool:
            self.tool = None


class MessageBar:
    def __init__(self):
        self.messages = []

    def pushMessage(self, title, text, level=None, duration=0):
        self.messages.append((title, text, level))


class Interface:
    def __init__(self, crs="EPSG:3857"):
        self.canvas, self.bar = Canvas(crs), MessageBar()
        self.vector_menu, self.vector_toolbar = [], []

    def mainWindow(self):
        return None

    def mapCanvas(self):
        return self.canvas

    def messageBar(self):
        return self.bar

    def addPluginToVectorMenu(self, menu, action):
        self.vector_menu.append((menu, action))

    def removePluginVectorMenu(self, menu, action):
        self.vector_menu.remove((menu, action))

    def addVectorToolBarIcon(self, action):
        self.vector_toolbar.append(action)

    def removeVectorToolBarIcon(self, action):
        self.vector_toolbar.remove(action)


class QAction(Anything):
    def __init__(self, icon=None, text="", parent=None):
        super().__init__()
        self.text_ = text


class _Clipboard:
    text = None

    def setText(self, text):
        _Clipboard.text = text


class QApplication:
    @staticmethod
    def clipboard():
        return _Clipboard()


def install():
    """Put the fake modules where `import qgis...` finds them. Does nothing if QGIS is really there."""
    try:
        import qgis.core  # noqa: F401
        if not getattr(sys.modules["qgis"], "__fake__", False):
            return False
    except ImportError:
        pass
    here = sys.modules[__name__]

    def module(name, **members):
        m = types.ModuleType(name)
        m.__dict__.update(members)
        sys.modules[name] = m
        return m

    core_names = [n for n in dir(here) if n.startswith(("Qgs", "Qgis", "qgsfunction", "NULL"))]
    core = module("qgis.core", **{n: getattr(here, n) for n in core_names})
    core.QgsProcessing = _enum(TypeVector="table", TypeVectorAnyGeometry="any geometry", TypeVectorPoint="point")
    core.QgsWkbTypes = _enum(Point="Point", NoGeometry="NoGeometry", PointGeometry="point geometry")
    core.QgsProject = type("QgsProject", (), {"instance": staticmethod(lambda: Anything())})
    core.QgsVectorLayer = Anything
    gui = module("qgis.gui", QgsMapToolEmitPoint=QgsMapToolEmitPoint)
    qtcore = module("qgis.PyQt.QtCore",
                    QVariant=_enum(String="string", Double="double", Bool="bool"),
                    QMetaType=_enum(Type=_enum(QString="string", Double="double", Bool="bool")),
                    Qt=Anything(), QUrl=Anything)
    qtgui = module("qgis.PyQt.QtGui", QIcon=Anything, QDesktopServices=Anything())
    widgets = {n: Anything for n in ("QDialog", "QDialogButtonBox", "QHBoxLayout", "QLabel", "QLineEdit",
                                     "QPushButton", "QVBoxLayout")}
    widgets["QDialogButtonBox"] = type("QDialogButtonBox", (Anything,), {"StandardButton": Anything()})
    qtwidgets = module("qgis.PyQt.QtWidgets", QAction=QAction, QApplication=QApplication, **widgets)
    pyqt = module("qgis.PyQt", QtCore=qtcore, QtGui=qtgui, QtWidgets=qtwidgets)
    module("qgis", core=core, gui=gui, PyQt=pyqt, __fake__=True)
    return True
