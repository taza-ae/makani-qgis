"""The plugin inside a real QGIS. Skipped where QGIS is not installed.

    python3 -m unittest tests/test_in_qgis.py

The workflow .github/workflows/tests.yml runs this in the official qgis/qgis images.
"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    import qgis.core  # noqa: F401
    REAL = not getattr(sys.modules["qgis"], "__fake__", False)
except ImportError:
    REAL = False

with open(os.path.join(ROOT, "tests", "vectors.json"), encoding="utf-8") as f:
    V = json.load(f)


@unittest.skipUnless(REAL, "QGIS is not installed here")
class InQgis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from qgis.core import QgsApplication
        from qgis.testing import start_app
        cls.app = start_app()
        for folder in (os.path.join(QgsApplication.pkgDataPath(), "python", "plugins"),
                       "/usr/share/qgis/python/plugins"):
            if os.path.isdir(folder) and folder not in sys.path:
                sys.path.append(folder)
        import processing  # noqa: F401
        from processing.core.Processing import Processing
        Processing.initialize()
        from makani_dubai import expressions
        from makani_dubai.provider import MakaniProvider
        cls.provider = MakaniProvider()
        QgsApplication.processingRegistry().addProvider(cls.provider)
        expressions.register()

    @classmethod
    def tearDownClass(cls):
        from qgis.core import QgsApplication
        from makani_dubai import expressions
        expressions.unregister()
        QgsApplication.processingRegistry().removeProvider(cls.provider)

    def table(self, rows):
        from qgis.core import QgsFeature, QgsVectorLayer
        layer = QgsVectorLayer("None?field=id:integer&field=makani:string(20)", "numbers", "memory")
        features = []
        for i, value in enumerate(rows, 1):
            feature = QgsFeature(layer.fields())
            feature.setAttributes([i, value])
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        return layer

    def test_provider_is_in_the_registry(self):
        from qgis.core import QgsApplication
        registry = QgsApplication.processingRegistry()
        self.assertIsNotNone(registry.providerById("makani"))
        for name in ("makani:numberstopoints", "makani:pointstonumbers", "makani:checknumbers"):
            algorithm = registry.algorithmById(name)
            self.assertIsNotNone(algorithm, name)
            self.assertTrue(algorithm.shortHelpString())

    def test_numbers_to_points(self):
        import processing
        cases = [c for c in V["decode"] if not c["hatta"]][:60]
        layer = self.table([c["makani"] for c in cases] + ["12345", None])
        result = processing.run("makani:numberstopoints", {"INPUT": layer, "FIELD": "makani", "HATTA": 0,
                                                           "OUTPUT": "memory:", "NOT_PLACED": "memory:"})
        self.assertEqual((result["PLACED_COUNT"], result["NOT_PLACED_COUNT"]), (len(cases), 2))
        out = result["OUTPUT"]
        self.assertEqual(out.crs().authid(), "EPSG:4326")
        self.assertEqual(out.featureCount(), len(cases))
        for feature, c in zip(out.getFeatures(), cases):
            point = feature.geometry().asPoint()
            self.assertAlmostEqual(point.y(), c["lat"], delta=V["tolerance_deg"])
            self.assertAlmostEqual(point.x(), c["lon"], delta=V["tolerance_deg"])
            self.assertEqual(feature["makani_2"], c["makani"])
        self.assertEqual(sorted(f["makani_status"] for f in result["NOT_PLACED"].getFeatures()),
                         ["empty", "not a Makani number"])

    def test_points_to_numbers_with_a_real_transform(self):
        import processing
        from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeature, QgsGeometry,
                               QgsPointXY, QgsProject, QgsVectorLayer)
        cases = [c for c in V["decode"] if not c["hatta"]][:60]
        layer = QgsVectorLayer("Point?crs=EPSG:3857&field=id:integer", "points", "memory")
        to_mercator = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"),
                                             QgsCoordinateReferenceSystem("EPSG:3857"), QgsProject.instance())
        features = []
        for i, c in enumerate(cases):
            feature = QgsFeature(layer.fields())
            feature.setAttributes([i])
            feature.setGeometry(QgsGeometry.fromPointXY(to_mercator.transform(QgsPointXY(c["lon"], c["lat"]))))
            features.append(feature)
        layer.dataProvider().addFeatures(features)
        result = processing.run("makani:pointstonumbers", {"INPUT": layer, "OUTSIDE": 0, "OUTPUT": "memory:"})
        out = result["OUTPUT"]
        self.assertEqual(out.crs().authid(), "EPSG:3857")
        self.assertEqual(result["INSIDE_COUNT"], len(cases))
        for feature, c in zip(out.getFeatures(), cases):
            self.assertEqual(feature["makani"], c["makani"])
            self.assertEqual(feature["makani_status"], "ok")

    def test_check_numbers(self):
        import processing
        layer = self.table(["3003295320", "30032-95320", "abc", V["decode_outside"][0]])
        result = processing.run("makani:checknumbers", {"INPUT": layer, "FIELD": "makani", "OUTPUT": "memory:"})
        self.assertEqual((result["GOOD_COUNT"], result["BAD_COUNT"]), (2, 2))
        rows = [(f["makani_clean"], f["makani_status"]) for f in result["OUTPUT"].getFeatures()]
        self.assertEqual(rows[0], ("30032 95320", "ok"))
        self.assertEqual(rows[1], ("30032 95320", "ok"))
        self.assertEqual(rows[2][1], "not a Makani number")
        self.assertEqual(rows[3][1], "outside Dubai")

    def test_expression_functions(self):
        from qgis.core import QgsExpression

        def value(text):
            expression = QgsExpression(text)
            result = expression.evaluate()
            self.assertFalse(expression.hasEvalError(), expression.evalErrorString())
            return result

        self.assertEqual(value("makani_format('3003295320')"), "30032 95320")
        self.assertEqual(value("makani_from_lat_lon(25.2646384, 55.3121655)"), "30032 95320")
        self.assertTrue(value("makani_is_valid('30032 95320')"))
        self.assertFalse(value("makani_is_valid('12345')"))
        self.assertAlmostEqual(value("x(makani_to_point('30032 95320'))"), 55.3121655, places=7)
        self.assertAlmostEqual(value("y(makani_to_point('30032 95320'))"), 25.2646384, places=7)

    def test_plugin_object_loads_and_unloads(self):
        from qgis.testing.mocked import get_iface
        from makani_dubai import classFactory
        plugin = classFactory(get_iface())
        plugin.provider = self.provider  # the class already registered one
        plugin.initGui()
        self.assertEqual(len(plugin.actions), 5)
        plugin.provider = None
        plugin.unload()
        self.assertEqual(plugin.actions, [])
        from makani_dubai import expressions
        expressions.register()


if __name__ == "__main__":
    unittest.main()
