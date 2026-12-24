#!/usr/bin/env python3
"""Copy the makani package into the plugin at the commit pinned in makani.lock.json.

QGIS plugins cannot declare Python dependencies that install themselves, so the
plugin carries its own copy of the three small files of the `makani` package
(MIT, https://github.com/taza-ae/makani). This script is the only way that copy
is made: it is never edited by hand. One change is applied while copying: the
invisible writing-direction marks in the source are written as \\u escapes, the
same characters in a form a reader and a security scanner can see.

    python tools/sync_makani.py            rebuild the copy from the pinned commit
    python tools/sync_makani.py --update   pin the current upstream HEAD first
    python tools/sync_makani.py --check    fail if the copy differs from the pin
    python tools/sync_makani.py --from DIR use a local clone instead of fetching
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(ROOT, "makani.lock.json")
REPO = "https://github.com/taza-ae/makani"
COPY = {
    "python/src/makani/__init__.py": "makani_dubai/vendor/makani/__init__.py",
    "python/src/makani/_core.py": "makani_dubai/vendor/makani/_core.py",
    "python/src/makani/address.py": "makani_dubai/vendor/makani/address.py",
    "LICENSE": "makani_dubai/vendor/makani/LICENSE",
    "tests/vectors.json": "tests/vectors.json",
}


def git(*args, cwd=None):
    return subprocess.run(("git",) + args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def checkout(commit, source):
    """A folder holding the upstream tree at `commit`."""
    tmp = tempfile.mkdtemp(prefix="makani-")
    if source:
        git("clone", "-q", "--no-hardlinks", source, tmp)
    else:
        git("init", "-q", tmp)
        git("remote", "add", "origin", REPO, cwd=tmp)
        git("fetch", "-q", "--depth", "1", "origin", commit, cwd=tmp)
    git("checkout", "-q", commit, cwd=tmp)
    return tmp


DIRECTION_MARKS = [0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A)]


def copy(source, target):
    """Copy a file; in Python sources spell direction marks as \\u escapes."""
    if not source.endswith(".py"):
        shutil.copyfile(source, target)
        return
    with open(source, encoding="utf-8", newline="") as f:
        text = f.read()
    text = text.translate({c: "\\u%04x" % c for c in DIRECTION_MARKS})
    with open(target, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def build(tree, out):
    files = {}
    for src, dst in COPY.items():
        target = os.path.join(out, dst)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        copy(os.path.join(tree, src), target)
        files[dst] = sha(target)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--update", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--from", dest="source")
    args = ap.parse_args()

    with open(LOCK, encoding="utf-8") as f:
        lock = json.load(f)
    if args.update:
        if args.source:
            lock["commit"] = git("rev-parse", "HEAD", cwd=args.source)
        else:
            lock["commit"] = git("ls-remote", REPO, "HEAD").split()[0]
    tree = checkout(lock["commit"], args.source)
    try:
        if args.check:
            out = tempfile.mkdtemp(prefix="makani-check-")
            files = build(tree, out)
            shutil.rmtree(out)
            mine = {dst: sha(os.path.join(ROOT, dst)) for dst in COPY.values()}
            bad = sorted(k for k in files if files[k] != mine[k] or lock["files"].get(k) != mine[k])
            if bad:
                sys.exit("the copy differs from makani@%s: %s" % (lock["commit"][:7], ", ".join(bad)))
            print("the copy matches makani@%s" % lock["commit"][:7])
            return
        lock["files"] = build(tree, ROOT)
        lock["version"] = next(line.split('"')[1] for line in
                               open(os.path.join(tree, "python/src/makani/__init__.py"), encoding="utf-8")
                               if line.startswith("__version__"))
        with open(LOCK, "w", encoding="utf-8") as f:
            json.dump(lock, f, indent=1)
            f.write("\n")
        print("copied makani %s at %s" % (lock["version"], lock["commit"][:7]))
    finally:
        shutil.rmtree(tree, ignore_errors=True)


if __name__ == "__main__":
    main()
