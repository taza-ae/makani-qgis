# SPDX-License-Identifier: GPL-2.0-or-later
"""What the plugin does with one value, without QGIS.

Everything here works on plain Python values, so it is tested without a QGIS
install. The Processing algorithms, the dialog and the map tool only move
features and widgets around these functions.

The conversion itself is the `makani` package (MIT), copied under vendor/.
"""
import re

from .vendor import makani

OK = "ok"
AMBIGUOUS = "two readings"
OUTSIDE = "outside Dubai"
OUTSIDE_ZONE = "outside the grid zone"
UNREADABLE = "not a Makani number"
EMPTY = "empty"
NO_GEOMETRY = "no geometry"

# what to do with a number that reads both as mainland Dubai and as Hatta
HATTA_CHOICES = ("mainland", "hatta", "both")
HATTA_LABELS = (
    "Keep the mainland reading",
    "Keep the Hatta reading",
    "Keep both, as two points",
)

OUTSIDE_CHOICES = ("empty", "grid")
OUTSIDE_LABELS = (
    "Leave the number empty (Makani exists only in Dubai)",
    "Write the grid code anyway",
)

STATUS_HELP = {
    OK: "one reading inside Dubai",
    AMBIGUOUS: "the digits read both as mainland Dubai and as Hatta",
    OUTSIDE: "ten digits, but no reading falls inside Dubai",
    OUTSIDE_ZONE: "the point is outside MGRS grid zone 40R",
    UNREADABLE: "not ten digits",
    EMPTY: "no value",
    NO_GEOMETRY: "the feature has no geometry",
}


def clean(value):
    """A cell value as the text of a Makani number, or None for an empty cell.

    Spreadsheets and databases often hold the number as an integer or a float:
    0710642654 arrives as 710642654 or 710642654.0. Both are read back to ten digits.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        if value == int(value) and 0 <= value < 1e10:
            return "%010d" % int(value)
        return repr(value)
    if isinstance(value, int):
        return "%010d" % value if 0 <= value < 10 ** 10 else str(value)
    text = str(value).strip()
    if not text or text.upper() == "NULL":
        return None
    if re.fullmatch(r"\d{1,10}\.0+", text):  # "2603671492.0" from a spreadsheet export
        text = "%010d" % int(text.split(".")[0])
    return text


def _row(number, reading):
    return {
        "makani": number,
        "lat": reading["lat"],
        "lon": reading["lon"],
        "mgrs": reading["mgrs"],
        "region": reading["region"],
    }


def number_to_points(value, hatta="mainland"):
    """One Makani number -> (status, points).

    points is a list of {"makani", "lat", "lon", "mgrs", "region"} in WGS 84:
    empty when the value cannot be placed, two items only when the number has
    two readings and hatta="both".
    """
    if hatta not in HATTA_CHOICES:
        raise ValueError("hatta must be one of %s" % ", ".join(HATTA_CHOICES))
    text = clean(value)
    if text is None:
        return EMPTY, []
    try:
        number = makani.format_makani(text)
    except makani.MakaniError:
        return UNREADABLE, []
    try:
        best = makani.decode(number)
    except makani.MakaniError:
        return OUTSIDE, []
    if not best["ambiguous"]:
        return OK, [_row(number, best)]
    readings = best["candidates"]
    if hatta == "both":
        return AMBIGUOUS, [_row(number, r) for r in readings]
    want = "hatta" if hatta == "hatta" else "dubai"
    chosen = next((r for r in readings if r["region"] == want), readings[0])
    return AMBIGUOUS, [_row(number, chosen)]


def check_number(value):
    """(status, normalised number or None) without making a point."""
    status, points = number_to_points(value, "mainland")
    return status, (points[0]["makani"] if points else None)


def point_to_number(lat, lon, outside="empty"):
    """A WGS 84 point -> (status, {"makani", "mgrs", "in_dubai"}).

    Inside Dubai the status is "ok". Elsewhere in grid zone 40R the status is
    "outside Dubai" and the number is None, unless outside="grid" asks for the
    ten-digit grid code anyway. Outside the zone there is nothing to write.
    """
    if outside not in OUTSIDE_CHOICES:
        raise ValueError("outside must be one of %s" % ", ".join(OUTSIDE_CHOICES))
    empty = {"makani": None, "mgrs": None, "in_dubai": False}
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return NO_GEOMETRY, empty
    if lat != lat or lon != lon:
        return NO_GEOMETRY, empty
    try:
        number = makani.encode(lat, lon)
        mgrs = makani.to_mgrs(lat, lon)
    except makani.MakaniError:
        return OUTSIDE_ZONE, empty
    if makani.in_dubai(lat, lon):
        return OK, {"makani": number, "mgrs": mgrs, "in_dubai": True}
    if outside == "grid":
        return OUTSIDE, {"makani": number, "mgrs": mgrs, "in_dubai": False}
    return OUTSIDE, {"makani": None, "mgrs": mgrs, "in_dubai": False}


_PAIR = re.compile(r"^\s*(-?\d{1,3}(?:\.\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:\.\d+)?)\s*$")


def read_any(text):
    """What a person typed in the dialog: a Makani number or "latitude, longitude".

    Returns {"kind": "number" | "point" | "nothing", "status", "points", "message"}.
    """
    text = (text or "").strip()
    if not text:
        return {"kind": "nothing", "status": EMPTY, "points": [], "message": ""}
    pair = _PAIR.match(text)
    if pair and "." in text:
        lat, lon = float(pair.group(1)), float(pair.group(2))
        status, row = point_to_number(lat, lon)
        if status == OK:
            point = {"makani": row["makani"], "lat": lat, "lon": lon, "mgrs": row["mgrs"],
                     "region": "dubai" if makani._core._region(lat, lon) == "dubai" else "hatta"}
            return {"kind": "point", "status": OK, "points": [point],
                    "message": "Makani %s  ·  MGRS %s" % (row["makani"], row["mgrs"])}
        return {"kind": "point", "status": status, "points": [],
                "message": "%.5f, %.5f is %s. Makani numbers exist only in the Emirate of Dubai." % (lat, lon, status)}
    status, points = number_to_points(text, "both")
    if not points:
        hint = {UNREADABLE: "A Makani number has ten digits, for example 30032 95320.",
                OUTSIDE: "Ten digits, but no reading of them falls inside Dubai."}.get(status, "")
        return {"kind": "number", "status": status, "points": [], "message": hint}
    lines = ["%s  ·  %.7f, %.7f  ·  MGRS %s%s" % (p["makani"], p["lat"], p["lon"], p["mgrs"],
                                                   "  ·  Hatta" if p["region"] == "hatta" else "")
             for p in points]
    if status == AMBIGUOUS:
        lines.append("These digits read both as mainland Dubai and as Hatta. The first is the mainland one.")
    return {"kind": "number", "status": status, "points": points, "message": "\n".join(lines)}


def unique_name(existing, name):
    """`name`, or name_2, name_3 ... if a field of that name is already there (case ignored)."""
    taken = {str(n).lower() for n in existing}
    if name.lower() not in taken:
        return name
    i = 2
    while "%s_%d" % (name.lower(), i) in taken:
        i += 1
    return "%s_%d" % (name, i)


def official_map_url(number):
    return makani.makani_url(number)


def taza_map_url(lat, lon):
    return makani.taza_url(lat, lon)
