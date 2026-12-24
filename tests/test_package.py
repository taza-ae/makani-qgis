"""The package against the rules of the QGIS plugin repository, as read on plugins.qgis.org."""
import configparser
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "makani_dubai")


def tool(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "tools", name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def metadata():
    meta = configparser.ConfigParser()
    meta.read(os.path.join(PLUGIN, "metadata.txt"), encoding="utf-8")
    return meta["general"]


class Metadata(unittest.TestCase):
    def test_required_fields(self):
        m = metadata()
        for key in ("name", "qgisMinimumVersion", "description", "about", "version", "author", "email",
                    "repository", "tracker", "homepage"):
            self.assertTrue(m.get(key, "").strip(), key)
        for key in ("repository", "tracker", "homepage"):
            self.assertRegex(m[key], r"^https://github\.com/taza-ae/makani-qgis")

    def test_name_and_folder_do_not_say_plugin(self):
        self.assertNotIn("plugin", metadata()["name"].lower())
        self.assertNotIn("plugin", os.path.basename(PLUGIN).lower())

    def test_runs_on_qgis_3_and_4(self):
        m = metadata()
        self.assertEqual(m["qgisMinimumVersion"], "3.28")
        self.assertEqual(m["qgisMaximumVersion"], "4.99")  # without it QGIS 4 does not load the plugin

    def test_description_says_where_it_works(self):
        m = metadata()
        self.assertIn("Dubai", m["description"])
        self.assertIn("only", m["description"])
        self.assertIn("No external dependencies", m["about"])
        self.assertIn("https://taza.ae", m["about"])
        self.assertIn("Not affiliated with Dubai Municipality", m["about"])

    def test_version_is_the_same_everywhere(self):
        with open(os.path.join(PLUGIN, "__init__.py"), encoding="utf-8") as f:
            in_code = re.search(r'__version__ = "([^"]+)"', f.read()).group(1)
        self.assertEqual(metadata()["version"], in_code)
        self.assertRegex(in_code, r"^\d+\.\d+\.\d+$")
        self.assertTrue(metadata()["changelog"].strip().startswith(in_code))

    def test_icon_and_provider_flag(self):
        m = metadata()
        self.assertTrue(os.path.isfile(os.path.join(PLUGIN, m["icon"])))
        self.assertEqual(m["hasProcessingProvider"], "yes")
        self.assertEqual(m["category"], "Vector")


class Licence(unittest.TestCase):
    def test_gpl_for_the_plugin_and_mit_for_the_copied_package(self):
        with open(os.path.join(PLUGIN, "LICENSE"), encoding="utf-8") as f:
            gpl = f.read()
        self.assertIn("GNU GENERAL PUBLIC LICENSE", gpl)
        self.assertIn("Version 2, June 1991", gpl)
        with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as f:
            self.assertEqual(f.read(), gpl)
        with open(os.path.join(PLUGIN, "vendor", "makani", "LICENSE"), encoding="utf-8") as f:
            self.assertIn("MIT License", f.read())

    def test_every_plugin_file_names_its_licence(self):
        for folder, dirs, names in os.walk(PLUGIN):
            if "vendor" in folder.split(os.sep):
                continue
            for name in names:
                if name.endswith(".py"):
                    with open(os.path.join(folder, name), encoding="utf-8") as f:
                        self.assertIn("SPDX-License-Identifier: GPL-2.0-or-later", f.readline(), name)


class CopiedPackage(unittest.TestCase):
    def test_copy_matches_the_lock(self):
        with open(os.path.join(ROOT, "makani.lock.json"), encoding="utf-8") as f:
            lock = json.load(f)
        self.assertRegex(lock["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(len(lock["files"]), 5)
        for path, want in lock["files"].items():
            with open(os.path.join(ROOT, path), "rb") as f:
                self.assertEqual(hashlib.sha256(f.read()).hexdigest(), want, path)

    def test_no_imports_outside_the_standard_library(self):
        allowed = {"math", "re", "os", "json", "contextlib", "unicodedata", "qgis", "processing"}
        for folder, dirs, names in os.walk(PLUGIN):
            for name in names:
                if not name.endswith(".py"):
                    continue
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    for line in f:
                        found = re.match(r"\s*(?:from|import)\s+([A-Za-z_][\w]*)", line)
                        if found and not line.lstrip().startswith(("from .", "from ..")):
                            self.assertIn(found.group(1), allowed, "%s: %s" % (name, line.strip()))


class Zip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tool("build_zip")
        cls.folder = tempfile.mkdtemp()
        cls.path = cls.build.build(os.path.join(cls.folder, "makani_dubai.zip"))
        with zipfile.ZipFile(cls.path) as z:
            cls.names = z.namelist()

    def test_one_top_folder_named_as_the_plugin(self):
        self.assertEqual({n.split("/")[0] for n in self.names}, {"makani_dubai"})

    def test_what_the_repository_asks_for_is_inside(self):
        for name in ("metadata.txt", "__init__.py", "LICENSE", "README.md", "icons/makani.svg",
                     "vendor/makani/LICENSE"):
            self.assertIn("makani_dubai/" + name, self.names)

    def test_nothing_hidden_generated_or_binary(self):
        for name in self.names:
            self.assertNotRegex(name, r"(^|/)\.|__pycache__|__MACOSX|\.pyc$|\.so$|\.dll$|\.dylib$|\.exe$|/ui_.*\.py$")
            self.assertRegex(name, r"\.(py|txt|md|svg)$|/LICENSE$", name)

    def test_no_invisible_direction_marks_in_the_code(self):
        """The registry blocks a package whose Python holds them, even inside a pattern."""
        with zipfile.ZipFile(self.path) as z:
            for name in self.names:
                if name.endswith(".py"):
                    self.assertNotRegex(z.read(name).decode("utf-8"),
                                        "[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]", name)

    def test_a_number_pasted_with_direction_marks_is_read(self):
        sys.path.insert(0, ROOT)
        try:
            from makani_dubai.vendor.makani import parse_makani
        finally:
            sys.path.remove(ROOT)
        self.assertEqual(parse_makani("\u200f30032\u200e 95320\u200f"), parse_makani("3003295320"))

    def test_size_and_same_bytes_every_time(self):
        self.assertLess(os.path.getsize(self.path), 200 * 1024)
        again = self.build.build(os.path.join(self.folder, "again.zip"))
        with open(self.path, "rb") as a, open(again, "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_zip_holds_the_repository_files_unchanged(self):
        with zipfile.ZipFile(self.path) as z:
            for name in self.names:
                with open(os.path.join(ROOT, name), "rb") as f:
                    self.assertEqual(z.read(name), f.read(), name)


if __name__ == "__main__":
    unittest.main()
