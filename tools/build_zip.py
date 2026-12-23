#!/usr/bin/env python3
"""Build the package for the QGIS plugin repository: dist/makani_dubai-<version>.zip

The zip holds one folder, makani_dubai/, with exactly the files of that folder in
this repository: no hidden files, no caches, nothing generated. Entries are sorted
and carry a fixed date, so the same source always gives the same bytes.
"""
import configparser
import hashlib
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = "makani_dubai"
SKIP_DIRS = {"__pycache__"}
SKIP_ENDINGS = (".pyc", ".pyo", ".orig", ".rej", ".bak", "~")
LIMIT = 25 * 1024 * 1024  # the repository's size limit


def version():
    meta = configparser.ConfigParser()
    meta.read(os.path.join(ROOT, PLUGIN, "metadata.txt"), encoding="utf-8")
    return meta["general"]["version"]


def files():
    out = []
    for folder, dirs, names in os.walk(os.path.join(ROOT, PLUGIN)):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(names):
            if name.startswith(".") or name.endswith(SKIP_ENDINGS):
                continue
            out.append(os.path.relpath(os.path.join(folder, name), ROOT))
    return sorted(out)


def build(target=None):
    target = target or os.path.join(ROOT, "dist", "%s-%s.zip" % (PLUGIN, version()))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in files():
            info = zipfile.ZipInfo(path.replace(os.sep, "/"), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(ROOT, path), "rb") as f:
                z.writestr(info, f.read())
    size = os.path.getsize(target)
    if size > LIMIT:
        sys.exit("the package is %d bytes, over the repository's limit of %d" % (size, LIMIT))
    return target


if __name__ == "__main__":
    path = build()
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print("%s  %d bytes  sha256 %s" % (os.path.relpath(path, ROOT), os.path.getsize(path), digest))
