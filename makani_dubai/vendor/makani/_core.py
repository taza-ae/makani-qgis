"""Makani <-> WGS 84 coordinates through MGRS grid zone 40R.

The JavaScript package (js/src/makani.js) implements the same steps line for
line; both are checked against the shared tests/vectors.json.
"""

import math
import re

# ---------------------------------------------------------------------------
# Transverse Mercator (Krueger series to n^3, WGS 84). Error < 1 mm in zone 40.
# ---------------------------------------------------------------------------
_A_AXIS = 6378137.0
_F = 1 / 298.257223563
_N = _F / (2 - _F)
_E = math.sqrt(_F * (2 - _F))
_K0 = 0.9996
_FALSE_EASTING = 500000.0
_ZONE = 40
_LON0 = math.radians(_ZONE * 6 - 183)  # 57 E

_n2, _n3 = _N * _N, _N * _N * _N
_A = _A_AXIS / (1 + _N) * (1 + _n2 / 4 + _n2 * _n2 / 64)
_ALPHA = (
    _N / 2 - 2 * _n2 / 3 + 5 * _n3 / 16,
    13 * _n2 / 48 - 3 * _n3 / 5,
    61 * _n3 / 240,
)
_BETA = (
    _N / 2 - 2 * _n2 / 3 + 37 * _n3 / 96,
    _n2 / 48 + _n3 / 15,
    17 * _n3 / 480,
)
_DELTA = (
    2 * _N - 2 * _n2 / 3 - 2 * _n3,
    7 * _n2 / 3 - 8 * _n3 / 5,
    56 * _n3 / 15,
)


class MakaniError(ValueError):
    """Raised for input that is not a Makani number or lies outside zone 40R."""


def to_utm(lat, lon):
    """WGS 84 degrees -> (easting, northing) in metres, UTM zone 40 north."""
    lat, lon = float(lat), float(lon)
    if not (-80 <= lat <= 84) or not (-180 <= lon <= 180):
        raise MakaniError("latitude or longitude out of range")
    phi = math.radians(lat)
    lam = math.radians(lon) - _LON0
    s = math.sin(phi)
    t = math.sinh(math.atanh(s) - _E * math.atanh(_E * s))
    xi_p = math.atan2(t, math.cos(lam))
    eta_p = math.atanh(math.sin(lam) / math.sqrt(1 + t * t))
    xi, eta = xi_p, eta_p
    for j, a in enumerate(_ALPHA, 1):
        xi += a * math.sin(2 * j * xi_p) * math.cosh(2 * j * eta_p)
        eta += a * math.cos(2 * j * xi_p) * math.sinh(2 * j * eta_p)
    return _FALSE_EASTING + _K0 * _A * eta, _K0 * _A * xi


def from_utm(easting, northing):
    """(easting, northing) in UTM zone 40 north -> (lat, lon) in WGS 84 degrees."""
    xi = float(northing) / (_K0 * _A)
    eta = (float(easting) - _FALSE_EASTING) / (_K0 * _A)
    xi_p, eta_p = xi, eta
    for j, b in enumerate(_BETA, 1):
        xi_p -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
        eta_p -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    phi = chi
    for j, d in enumerate(_DELTA, 1):
        phi += d * math.sin(2 * j * chi)
    lam = math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(phi), math.degrees(lam + _LON0)


# ---------------------------------------------------------------------------
# MGRS 100 km square letters for zone 40 (set 4: columns A-H; even zone rows
# start at F). Dubai uses columns B, C, D and rows N, P.
# ---------------------------------------------------------------------------
_COL_LETTERS = "ABCDEFGH"
_ROW_LETTERS = "ABCDEFGHJKLMNPQRSTUV"
_ROW_OFFSET = 5  # even zone number


def _square(easting, northing):
    col = int(easting // 100000)
    row = int(northing // 100000)
    return _COL_LETTERS[col - 1] + _ROW_LETTERS[(row + _ROW_OFFSET) % 20]


# ---------------------------------------------------------------------------
# Decode region: two coarse polygons (lon, lat) drawn a little outside
# Dubai's mainland and the Hatta enclave. Not a legal boundary; it only has to
# tell apart candidates that are 100 km apart.
# ---------------------------------------------------------------------------
DUBAI_REGION = (
    (54.76, 25.14), (54.84, 24.94), (54.88, 24.90), (55.20, 24.65),
    (55.335, 24.61), (55.53, 24.64), (55.75, 24.75), (55.64, 25.22),
    (55.26, 25.40), (55.20, 25.40), (54.89, 25.26),
)
HATTA_REGION = (
    (56.05, 24.88), (56.07, 24.73), (56.115, 24.725), (56.215, 24.78), (56.22, 24.86),
)


def _inside(poly, lon, lat):
    hit = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def in_dubai(lat, lon):
    """True if the point lies in the coarse Dubai decode region (mainland or Hatta)."""
    return _inside(DUBAI_REGION, lon, lat) or _inside(HATTA_REGION, lon, lat)


def _region(lat, lon):
    if _inside(DUBAI_REGION, lon, lat):
        return "dubai"
    if _inside(HATTA_REGION, lon, lat):
        return "hatta"
    return None


# ---------------------------------------------------------------------------
# Parsing and formatting
# ---------------------------------------------------------------------------
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_SEPARATORS = re.compile(r"[\s \u200f\u200e\-_.,/]+")


def parse_makani(text):
    """Return (easting_digits, northing_digits) as ints, or raise MakaniError.

    Accepts "26036 71492", "2603671492", "26036-71492" and Arabic-Indic digits.
    """
    if isinstance(text, int):
        text = "%010d" % text
    if not isinstance(text, str):
        raise MakaniError("a Makani number is a string of 10 digits")
    s = text.translate(_DIGITS).strip()
    s = re.sub(r"^(makani|مكاني)\s*(no\.?|number|رقم)?\s*:?\s*", "", s, flags=re.I)
    s = _SEPARATORS.sub("", s)
    if not re.fullmatch(r"\d{10}", s):
        raise MakaniError("a Makani number has exactly 10 digits, e.g. 26036 71492")
    return int(s[:5]), int(s[5:])


def format_makani(text):
    """Normalise any accepted spelling to the official "12345 67890" form."""
    e, n = parse_makani(text)
    return "%05d %05d" % (e, n)


def _check_zone(lat, lon):
    if not (54 <= lon < 60 and 24 <= lat < 32):
        raise MakaniError("point is outside grid zone 40R (54-60 E, 24-32 N)")


def _round_metres(lat, lon):
    lat, lon = float(lat), float(lon)
    _check_zone(lat, lon)
    e, n = to_utm(lat, lon)
    # Dubai Municipality rounds to the nearest metre (checked on its own data)
    return int(math.floor(e + 0.5)), int(math.floor(n + 0.5))


def encode(lat, lon):
    """Coordinates -> 10-digit grid code "EEEEE NNNNN", rounded to the metre.

    The result is the Makani-style grid code of that exact point. Only building
    entrances registered by Dubai Municipality are official Makani numbers.
    """
    e, n = _round_metres(lat, lon)
    return "%05d %05d" % (e % 100000, n % 100000)


def to_mgrs(lat_or_makani, lon=None, *, square=None):
    """MGRS string accepted by the official Makani search, e.g. "40R CN 26036 71492".

    to_mgrs(lat, lon) encodes a point; to_mgrs("26036 71492") decodes the number
    first and uses the square of the best candidate (or the given ``square``).
    """
    if lon is not None:
        e, n = _round_metres(lat_or_makani, lon)
        return "40R %s %05d %05d" % (_square(e, n), e % 100000, n % 100000)
    ed, nd = parse_makani(lat_or_makani)
    if square is None:
        square = decode(lat_or_makani)["square"]
    return "40R %s %05d %05d" % (square.upper(), ed, nd)


def _candidate(ed, nd, col, row):
    e = col * 100000 + ed
    n = row * 100000 + nd
    lat, lon = from_utm(e, n)
    return {
        "lat": round(lat, 7),
        "lon": round(lon, 7),
        "square": _square(e, n),
        "mgrs": "40R %s %05d %05d" % (_square(e, n), ed, nd),
        "easting": col * 100000 + ed,
        "northing": row * 100000 + nd,
        "region": _region(lat, lon),
    }


def decode_all(text):
    """Every reading of the number in zone 40R near Dubai, best first.

    Each item: lat, lon (the grid point itself), square, mgrs, easting,
    northing, region ("dubai", "hatta" or None).
    """
    ed, nd = parse_makani(text)
    out = []
    for row in (27, 28):
        for col in (2, 3, 4):
            out.append(_candidate(ed, nd, col, row))
    rank = {"dubai": 0, "hatta": 1, None: 2}
    out.sort(key=lambda c: (rank[c["region"]], c["northing"] // 100000 != 27, c["easting"] // 100000 != 3))
    return out


def decode(text):
    """Makani number -> {"lat", "lon", "square", "mgrs", "region", "ambiguous", "candidates"}.

    Picks the candidate inside Dubai. Hatta (square DN) overlaps the inland
    desert of square CN: such numbers come back with ambiguous=True and both
    readings in "candidates" (mainland first). Raises MakaniError if no reading
    falls in Dubai.
    """
    every = decode_all(text)
    inside = [c for c in every if c["region"] is not None]
    if not inside:
        raise MakaniError("no reading of %s falls inside Dubai" % format_makani(text))
    best = dict(inside[0])
    best["ambiguous"] = len(inside) > 1
    best["candidates"] = inside
    return best


def is_valid_makani(text):
    """True if the text is 10 digits and at least one reading lies inside Dubai."""
    try:
        return any(c["region"] is not None for c in decode_all(text))
    except MakaniError:
        return False


def from_mgrs(text):
    """Parse "40R CN 26036 71492" (spaces optional) -> {"lat", "lon", "makani"}."""
    s = re.sub(r"\s+", "", str(text).translate(_DIGITS)).upper()
    m = re.fullmatch(r"40R([A-H])([A-V])(\d{5})(\d{5})", s)
    if not m:
        raise MakaniError("expected a 1 m MGRS reference in zone 40R, e.g. 40R CN 26036 71492")
    col = _COL_LETTERS.index(m.group(1)) + 1
    row_idx = _ROW_LETTERS.index(m.group(2))
    ed, nd = int(m.group(3)), int(m.group(4))
    # pick the 100 km row band whose letter matches and that lies in latitude band R
    for row in range(26, 36):
        if (row + _ROW_OFFSET) % 20 == row_idx:
            c = _candidate(ed, nd, col, row)
            if 24 <= c["lat"] < 32:
                return {"lat": c["lat"], "lon": c["lon"], "makani": "%05d %05d" % (ed, nd)}
    raise MakaniError("square %s%s is not in latitude band R" % (m.group(1), m.group(2)))


def makani_url(text):
    """Link to the number on the official makani.ae map."""
    return "https://www.makani.ae/q?l=E&m=" + format_makani(text).replace(" ", "%20")


def taza_url(lat_or_makani, lon=None, zoom=16):
    """Link to home sale and rent prices around the point on taza.ae's Dubai map."""
    if lon is None:
        d = decode(lat_or_makani)
        lat, lon = d["lat"], d["lon"]
    else:
        lat = float(lat_or_makani)
    return "https://taza.ae/map/#@%.5f,%.5f,%sz" % (lat, float(lon), zoom)
