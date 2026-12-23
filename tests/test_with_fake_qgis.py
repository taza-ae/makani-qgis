"""The algorithms and the plugin object, run against the stand-in API of fakeqgis.py.

Skipped inside a real QGIS, where test_in_qgis.py does the same work for real.
"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (ROOT, os.path.join(ROOT, "tests")):
    if path not in sys.path:
        sys.path.insert(0, path)

import fakeqgis  # noqa: E402

FAKE = fakeqgis.install()
with open(os.path.join(ROOT, "tests", "vectors.json"), encoding="utf-8") as f:
    V = json.load(f)

if FAKE:
    from fakeqgis import Context, Feedback, Interface, QgsGeometry, QgsPointXY, Source
    from makani_dubai import logic
    from makani_dubai.algorithms import ALL, CheckNumbers, NumbersToPoints, PointsToNumbers
    from makani_dubai.plugin import MENU, MakaniPlugin


def run(algorithm, parameters):
    algorithm.initAlgorithm()
    feedback = Feedback()
    result = algorithm.processAlgorithm(parameters, Context(), feedback)
    return result, algorithm.sinks, feedback


@unittest.skipUnless(FAKE, "a real QGIS is present: see test_in_qgis.py")
class Algorithms(unittest.TestCase):
    ROWS = [[1, "30032 95320"], [2, "2603671492"], [3, None], [4, "12345"], [5, 710642654],
            [6, V["decode_outside"][0]], [7, V["decode_ambiguous"][0]["makani"]], [8, fakeqgis.NULL]]

    def test_numbers_to_points(self):
        source = Source(["id", "makani"], self.ROWS)
        result, sinks, feedback = run(NumbersToPoints(), {"INPUT": source, "FIELD": "makani", "HATTA": 0,
                                                          "OUTPUT": "memory:", "NOT_PLACED": "memory:"})
        self.assertEqual((result["PLACED_COUNT"], result["NOT_PLACED_COUNT"]), (4, 4))
        out = sinks["OUTPUT"]
        self.assertEqual(out.crs.authid(), "EPSG:4326")
        self.assertEqual(out.fields.names(), ["id", "makani", "makani_2", "makani_status", "mgrs", "region",
                                              "lat", "lon"])
        rows = out.table()
        self.assertEqual([r["id"] for r in rows], [1, 2, 5, 7])
        first = out.features[0]
        self.assertAlmostEqual(first.geometry().asPoint().x(), 55.3121655, places=7)
        self.assertAlmostEqual(first.geometry().asPoint().y(), 25.2646384, places=7)
        self.assertEqual(rows[0]["makani_2"], "30032 95320")
        self.assertEqual(rows[1]["makani_2"], "26036 71492")
        self.assertEqual(rows[2]["makani_2"], "07106 42654")  # the lost leading zero is back
        # a Hatta number also reads as a point in the mainland desert: the default keeps the mainland one
        self.assertEqual((rows[2]["region"], rows[2]["makani_status"]), ("dubai", logic.AMBIGUOUS))
        self.assertEqual(rows[3]["makani_status"], logic.AMBIGUOUS)
        rest = sinks["NOT_PLACED"].table()
        self.assertEqual([(r["id"], r["makani_status"]) for r in rest],
                         [(3, logic.EMPTY), (4, logic.UNREADABLE), (6, logic.OUTSIDE), (8, logic.EMPTY)])
        self.assertEqual(feedback.progress[-1], 100)
        self.assertIn("4 rows placed, 4 not placed.", feedback.info)

    def test_hatta_reading_on_request(self):
        hatta = [c for c in V["decode"] if c["hatta"]]
        source = Source(["n"], [[c["makani"]] for c in hatta])
        result, sinks, feedback = run(NumbersToPoints(), {"INPUT": source, "FIELD": "n", "HATTA": 1,
                                                          "OUTPUT": "memory:"})
        self.assertEqual(result["PLACED_COUNT"], len(hatta))
        for feature, row, c in zip(sinks["OUTPUT"].features, sinks["OUTPUT"].table(), hatta):
            self.assertEqual(row["region"], "hatta")
            self.assertAlmostEqual(feature.geometry().asPoint().y(), c["lat"], delta=V["tolerance_deg"])
            self.assertAlmostEqual(feature.geometry().asPoint().x(), c["lon"], delta=V["tolerance_deg"])

    def test_both_readings_make_two_points(self):
        source = Source(["makani_no"], [[V["decode_ambiguous"][0]["makani"]]])
        result, sinks, feedback = run(NumbersToPoints(), {"INPUT": source, "FIELD": "makani_no", "HATTA": 2,
                                                          "OUTPUT": "memory:"})
        self.assertEqual(result["PLACED_COUNT"], 1)
        self.assertEqual([r["region"] for r in sinks["OUTPUT"].table()], ["dubai", "hatta"])
        self.assertNotIn("NOT_PLACED", result)

    def test_all_vectors_through_the_algorithm(self):
        source = Source(["n"], [[c["makani"]] for c in V["decode"] if not c["hatta"]])
        result, sinks, feedback = run(NumbersToPoints(), {"INPUT": source, "FIELD": "n", "OUTPUT": "memory:"})
        wanted = [c for c in V["decode"] if not c["hatta"]]
        self.assertEqual(result["PLACED_COUNT"], len(wanted))
        for feature, c in zip(sinks["OUTPUT"].features, wanted):
            self.assertAlmostEqual(feature.geometry().asPoint().y(), c["lat"], delta=V["tolerance_deg"])
            self.assertAlmostEqual(feature.geometry().asPoint().x(), c["lon"], delta=V["tolerance_deg"])

    def test_points_to_numbers_in_another_crs(self):
        to_mercator = fakeqgis.QgsCoordinateTransform(fakeqgis.QgsCoordinateReferenceSystem("EPSG:4326"),
                                                      fakeqgis.QgsCoordinateReferenceSystem("EPSG:3857"))
        cases = V["encode"][:40]
        rows = [([i], QgsGeometry.fromPointXY(to_mercator.transform(QgsPointXY(c["lon"], c["lat"]))))
                for i, c in enumerate(cases)]
        rows.append(([99], QgsGeometry.fromPointXY(to_mercator.transform(QgsPointXY(54.3773, 24.4539)))))
        rows.append(([100], None))
        source = Source(["id"], rows, crs="EPSG:3857", wkb="Point")
        result, sinks, feedback = run(PointsToNumbers(), {"INPUT": source, "OUTSIDE": 0, "OUTPUT": "memory:"})
        out = sinks["OUTPUT"]
        self.assertEqual(out.crs.authid(), "EPSG:3857")  # the layer keeps its own CRS and geometry
        table = out.table()
        inside = [c for c in cases if c.get("in_dubai", True)]
        for row, c in zip(table, cases):
            if row["makani_status"] == logic.OK:
                self.assertEqual(row["makani"], c["makani"])
                self.assertEqual(row["mgrs"], c["mgrs"])
        self.assertGreaterEqual(result["INSIDE_COUNT"], len(inside) - 5)
        self.assertEqual((table[-2]["makani"], table[-2]["makani_status"]), (None, logic.OUTSIDE))
        self.assertEqual((table[-1]["makani"], table[-1]["makani_status"]), (None, logic.NO_GEOMETRY))
        self.assertEqual(result["INSIDE_COUNT"] + result["OUTSIDE_COUNT"], len(rows))

    def test_a_polygon_gets_the_number_of_a_point_on_it(self):
        ring = [QgsPointXY(55.3120, 25.2645), QgsPointXY(55.3124, 25.2645), QgsPointXY(55.3124, 25.2649),
                QgsPointXY(55.3120, 25.2649)]
        source = Source(["name"], [(["plot"], QgsGeometry.fromRing(ring))], wkb="Polygon")
        result, sinks, feedback = run(PointsToNumbers(), {"INPUT": source, "OUTPUT": "memory:"})
        row = sinks["OUTPUT"].table()[0]
        self.assertEqual(row["makani_status"], logic.OK)
        self.assertEqual(row["makani"], logic.point_to_number(25.2647, 55.3122)[1]["makani"])
        self.assertIs(sinks["OUTPUT"].features[0].geometry().kind, fakeqgis.Qgis.GeometryType.Polygon)

    def test_grid_code_outside_dubai_on_request(self):
        source = Source(["id"], [([1], QgsGeometry.fromPointXY(QgsPointXY(54.3773, 24.4539)))], wkb="Point")
        result, sinks, feedback = run(PointsToNumbers(), {"INPUT": source, "OUTSIDE": 1, "OUTPUT": "memory:"})
        row = sinks["OUTPUT"].table()[0]
        self.assertRegex(row["makani"], r"^\d{5} \d{5}$")
        self.assertEqual(row["makani_status"], logic.OUTSIDE)

    def test_check_numbers(self):
        source = Source(["id", "makani_clean"], [[r[0], r[1]] for r in self.ROWS])
        result, sinks, feedback = run(CheckNumbers(), {"INPUT": source, "FIELD": "makani_clean", "OUTPUT": "x"})
        self.assertEqual((result["GOOD_COUNT"], result["BAD_COUNT"]), (4, 4))
        out = sinks["OUTPUT"]
        self.assertEqual(out.fields.names(), ["id", "makani_clean", "makani_clean_2", "makani_status"])
        self.assertEqual([r["makani_clean_2"] for r in out.table()],
                         ["30032 95320", "26036 71492", None, None, "07106 42654", None,
                          V["decode_ambiguous"][0]["makani"], None])

    def test_a_missing_field_is_an_error_with_words(self):
        source = Source(["id"], [[1]])
        with self.assertRaises(fakeqgis.QgsProcessingException) as raised:
            run(NumbersToPoints(), {"INPUT": source, "FIELD": "makani", "OUTPUT": "memory:"})
        self.assertIn("'makani'", str(raised.exception))

    def test_names_and_help(self):
        names = [a().name() for a in ALL]
        self.assertEqual(names, ["numberstopoints", "pointstonumbers", "checknumbers"])
        for cls in ALL:
            a = cls()
            self.assertRegex(a.name(), r"^[a-z]+$")
            self.assertIsInstance(a.createInstance(), cls)
            text = a.shortHelpString()
            self.assertIn("Dubai", text)
            self.assertIn("https://taza.ae/", text)
            self.assertIn("makani.ae", text)
            a.initAlgorithm()
            self.assertGreaterEqual(len(a.parameters), 3)


@unittest.skipUnless(FAKE, "a real QGIS is present: see test_in_qgis.py")
class Plugin(unittest.TestCase):
    def test_load_and_unload_leave_nothing_behind(self):
        iface = Interface()
        registry = fakeqgis.QgsApplication.processingRegistry()
        plugin = MakaniPlugin(iface)
        plugin.initGui()
        self.assertEqual(len(iface.vector_menu), 5)
        self.assertTrue(all(menu == MENU for menu, action in iface.vector_menu))
        self.assertEqual(len(iface.vector_toolbar), 2)
        self.assertEqual([p.id() for p in registry.providers], ["makani"])
        self.assertEqual(len(registry.providers[0].algorithms), 3)
        self.assertEqual(sorted(fakeqgis.QgsExpression.functions),
                         ["makani_format", "makani_from_lat_lon", "makani_is_valid", "makani_to_point"])
        plugin.show_dialog()
        plugin.toggle_tool(True)
        self.assertIsNotNone(iface.canvas.tool)
        plugin.unload()
        self.assertEqual((iface.vector_menu, iface.vector_toolbar, registry.providers), ([], [], []))
        self.assertEqual(fakeqgis.QgsExpression.functions, {})
        self.assertIsNone(iface.canvas.tool)

    def test_expression_functions(self):
        from makani_dubai import expressions
        expressions.register()
        f = fakeqgis.QgsExpression.functions
        point = f["makani_to_point"]("30032 95320", None, None).asPoint()
        self.assertAlmostEqual(point.x(), 55.3121655, places=7)
        self.assertIsNone(f["makani_to_point"]("nonsense", None, None))
        self.assertIsNone(f["makani_to_point"](fakeqgis.NULL, None, None))
        self.assertEqual(f["makani_from_lat_lon"](25.2646384, 55.3121655, None, None), "30032 95320")
        self.assertIsNone(f["makani_from_lat_lon"](24.4539, 54.3773, None, None))
        self.assertEqual(f["makani_format"](3003295320, None, None), "30032 95320")
        self.assertIs(f["makani_is_valid"]("30032 95320", None, None), True)
        self.assertIs(f["makani_is_valid"]("12345", None, None), False)
        expressions.unregister()

    def test_map_click_reads_and_copies_the_number(self):
        from makani_dubai.map_tool import ReadMakaniTool
        iface = Interface(crs="EPSG:3857")
        tool = ReadMakaniTool(iface, None)
        to_mercator = fakeqgis.QgsCoordinateTransform(fakeqgis.QgsCoordinateReferenceSystem("EPSG:4326"),
                                                      fakeqgis.QgsCoordinateReferenceSystem("EPSG:3857"))
        tool.clicked(to_mercator.transform(QgsPointXY(55.3121655, 25.2646384)))
        self.assertIn("30032 95320", iface.bar.messages[-1][1])
        self.assertEqual(fakeqgis.QApplication.clipboard().text, "30032 95320")
        tool.clicked(to_mercator.transform(QgsPointXY(54.3773, 24.4539)))
        self.assertIn("outside Dubai", iface.bar.messages[-1][1])

    def test_dialog_reads_what_is_typed(self):
        from makani_dubai.dialog import MakaniDialog
        dialog = MakaniDialog(Interface())
        dialog.read("30032 95320")
        self.assertEqual(dialog.points[0]["makani"], "30032 95320")
        dialog.zoom()
        self.assertEqual(dialog.iface.canvas.scale(), 2500)
        self.assertAlmostEqual(dialog.iface.canvas.centre.x(), 6157322.6, delta=1)  # Web Mercator metres
        dialog.read("nonsense")
        self.assertEqual(dialog.points, [])


if __name__ == "__main__":
    unittest.main()
