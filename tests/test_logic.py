"""The conversion and the plugin's own rules, without QGIS.

logic.py imports nothing from QGIS, so these tests run on any Python. The expected
coordinates in vectors.json come from PROJ (EPSG:32640), not from this code.
"""
import importlib.util
import json
import os
import sys
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_logic():
    """Import logic.py alone, under a private package name, so that no QGIS-facing module is touched."""
    name = "makani_logic_only"
    package = types.ModuleType(name)
    package.__path__ = [os.path.join(ROOT, "makani_dubai")]
    sys.modules[name] = package
    spec = importlib.util.spec_from_file_location(name + ".logic", os.path.join(ROOT, "makani_dubai", "logic.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name + ".logic"] = module
    spec.loader.exec_module(module)
    return module


logic = load_logic()
with open(os.path.join(ROOT, "tests", "vectors.json"), encoding="utf-8") as f:
    V = json.load(f)
TOL = V["tolerance_deg"]


class Numbers(unittest.TestCase):
    def test_every_vector_decodes(self):
        self.assertGreaterEqual(len(V["decode"]), 300)
        for c in V["decode"]:
            status, points = logic.number_to_points(c["makani"], "both")
            self.assertIn(status, (logic.OK, logic.AMBIGUOUS), c["makani"])
            p = next(p for p in points if (" %s " % c["square"]) in p["mgrs"])
            self.assertAlmostEqual(p["lat"], c["lat"], delta=TOL)
            self.assertAlmostEqual(p["lon"], c["lon"], delta=TOL)
            self.assertEqual(p["region"], "hatta" if c["hatta"] else "dubai")
            self.assertEqual(p["makani"], c["makani"])

    def test_spellings(self):
        for c in V["parse"]:
            if "out" in c:
                status, number = logic.check_number(c["in"])
                self.assertEqual(number, c["out"], c["in"])
        for text in ("Makani 30032 95320", "30032-95320", "3003295320", "٣٠٠٣٢ ٩٥٣٢٠", " 30032  95320 "):
            self.assertEqual(logic.check_number(text), (logic.OK, "30032 95320"), text)

    def test_numbers_stored_as_numbers(self):
        self.assertEqual(logic.check_number(3003295320), (logic.OK, "30032 95320"))
        self.assertEqual(logic.check_number(3003295320.0), (logic.OK, "30032 95320"))
        self.assertEqual(logic.check_number("3003295320.0"), (logic.OK, "30032 95320"))
        hatta = next(c for c in V["decode"] if c["makani"].startswith("0"))
        as_int = int(hatta["makani"].replace(" ", ""))
        self.assertLess(as_int, 10 ** 9)  # the leading zero is gone
        status, number = logic.check_number(as_int)
        self.assertEqual(number, hatta["makani"])
        self.assertEqual(logic.check_number(float(as_int))[1], hatta["makani"])

    def test_what_cannot_be_placed(self):
        for value in (None, "", "   ", "NULL", float("nan")):
            self.assertEqual(logic.number_to_points(value), (logic.EMPTY, []), repr(value))
        for value in ("12345", "abc", "30032 9532", "30032 953201", -5, 1.5, True):
            self.assertEqual(logic.number_to_points(value), (logic.UNREADABLE, []), repr(value))
        for value in V["decode_outside"]:
            self.assertEqual(logic.number_to_points(value), (logic.OUTSIDE, []), value)

    def test_two_readings(self):
        number = V["decode_ambiguous"][0]["makani"]
        status, mainland = logic.number_to_points(number, "mainland")
        self.assertEqual(status, logic.AMBIGUOUS)
        self.assertEqual([p["region"] for p in mainland], ["dubai"])
        status, hatta = logic.number_to_points(number, "hatta")
        self.assertEqual([p["region"] for p in hatta], ["hatta"])
        status, both = logic.number_to_points(number, "both")
        self.assertEqual([p["region"] for p in both], ["dubai", "hatta"])
        self.assertGreater(hatta[0]["lon"] - mainland[0]["lon"], 0.9)  # 100 km apart
        with self.assertRaises(ValueError):
            logic.number_to_points(number, "nearest")


class Points(unittest.TestCase):
    def test_every_vector_encodes(self):
        self.assertGreaterEqual(len(V["encode"]), 300)
        for c in V["encode"]:
            status, row = logic.point_to_number(c["lat"], c["lon"], "grid")
            self.assertEqual(row["makani"], c["makani"], c.get("note"))
            self.assertEqual(row["mgrs"], c["mgrs"])

    def test_round_trip_within_a_metre(self):
        for c in V["decode"][::5]:
            status, row = logic.point_to_number(c["lat"], c["lon"])
            self.assertEqual((status, row["makani"]), (logic.OK, c["makani"]))

    def test_outside_dubai(self):
        abu_dhabi = (24.4539, 54.3773)
        status, row = logic.point_to_number(*abu_dhabi)
        self.assertEqual((status, row["makani"], row["in_dubai"]), (logic.OUTSIDE, None, False))
        status, row = logic.point_to_number(*abu_dhabi, outside="grid")
        self.assertEqual(status, logic.OUTSIDE)
        self.assertRegex(row["makani"], r"^\d{5} \d{5}$")
        self.assertEqual(logic.point_to_number(51.5, -0.12)[0], logic.OUTSIDE_ZONE)
        self.assertEqual(logic.point_to_number(None, 55.3)[0], logic.NO_GEOMETRY)
        self.assertEqual(logic.point_to_number(float("nan"), 55.3)[0], logic.NO_GEOMETRY)
        with self.assertRaises(ValueError):
            logic.point_to_number(25.2, 55.3, outside="guess")


class Window(unittest.TestCase):
    def test_a_number(self):
        found = logic.read_any("30032 95320")
        self.assertEqual((found["kind"], found["status"]), ("number", logic.OK))
        self.assertIn("25.2646384, 55.3121655", found["message"])
        self.assertIn("40R CN 30032 95320", found["message"])

    def test_a_pair_of_coordinates(self):
        found = logic.read_any("25.2646384, 55.3121655")
        self.assertEqual((found["kind"], found["status"]), ("point", logic.OK))
        self.assertEqual(found["points"][0]["makani"], "30032 95320")
        self.assertEqual(found["points"][0]["region"], "dubai")
        outside = logic.read_any("24.4539, 54.3773")
        self.assertEqual((outside["status"], outside["points"]), (logic.OUTSIDE, []))
        self.assertIn("only in the Emirate of Dubai", outside["message"])

    def test_ten_digits_are_a_number_not_coordinates(self):
        self.assertEqual(logic.read_any("30032 95320")["kind"], "number")
        self.assertEqual(logic.read_any("26036 71492")["kind"], "number")

    def test_two_readings_and_nonsense(self):
        both = logic.read_any(V["decode_ambiguous"][0]["makani"])
        self.assertEqual(len(both["points"]), 2)
        self.assertIn("Hatta", both["message"])
        self.assertEqual(logic.read_any("")["kind"], "nothing")
        self.assertIn("ten digits", logic.read_any("hello")["message"])

    def test_links(self):
        for c in V["urls"]:
            self.assertEqual(logic.official_map_url(c["makani"]), c["makani_url"])
        for c in V["taza_url"]:
            self.assertEqual(logic.taza_map_url(c["lat"], c["lon"]), c["out"])


class NoQgisNeeded(unittest.TestCase):
    def test_logic_imports_nothing_from_qgis(self):
        with open(os.path.join(ROOT, "makani_dubai", "logic.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertNotIn("qgis", source.replace("without QGIS", "").replace("a QGIS", "").lower().replace(
            "# spdx", ""))


class Fields(unittest.TestCase):
    def test_unique_name(self):
        self.assertEqual(logic.unique_name(["id", "name"], "makani"), "makani")
        self.assertEqual(logic.unique_name(["id", "Makani"], "makani"), "makani_2")
        self.assertEqual(logic.unique_name(["makani", "makani_2"], "makani"), "makani_3")

    def test_every_status_is_explained(self):
        for status in (logic.OK, logic.AMBIGUOUS, logic.OUTSIDE, logic.OUTSIDE_ZONE, logic.UNREADABLE,
                       logic.EMPTY, logic.NO_GEOMETRY):
            self.assertTrue(logic.STATUS_HELP[status])


if __name__ == "__main__":
    unittest.main()
