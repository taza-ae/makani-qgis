"""UAE address helpers: emirates (EN/AR, ISO 3166-2), PO Box, postcode field, templates.

The JavaScript twin lives in js/src/address.js; both pass tests/vectors.json.
"""

import re
import unicodedata

from ._core import MakaniError, format_makani

#: The seven emirates with ISO 3166-2 codes, English and Arabic names.
EMIRATES = (
    {"code": "AE-AZ", "en": "Abu Dhabi", "ar": "أبوظبي"},
    {"code": "AE-DU", "en": "Dubai", "ar": "دبي"},
    {"code": "AE-SH", "en": "Sharjah", "ar": "الشارقة"},
    {"code": "AE-AJ", "en": "Ajman", "ar": "عجمان"},
    {"code": "AE-UQ", "en": "Umm Al Quwain", "ar": "أم القيوين"},
    {"code": "AE-RK", "en": "Ras Al Khaimah", "ar": "رأس الخيمة"},
    {"code": "AE-FU", "en": "Fujairah", "ar": "الفجيرة"},
)

COUNTRY = {"code": "AE", "en": "United Arab Emirates", "ar": "الإمارات العربية المتحدة"}

_ALIASES = {
    "AE-AZ": ("az", "ad", "auh", "abudhabi", "abuzaby", "abuzabi", "ابوظبي"),
    "AE-DU": ("du", "dxb", "dubai", "dubayy", "دبي"),
    "AE-SH": ("sh", "shj", "sharjah", "sharijah", "ashshariqah", "الشارقه", "شارقه"),
    "AE-AJ": ("aj", "ajm", "ajman", "عجمان"),
    "AE-UQ": ("uq", "uaq", "ummalquwain", "ummalqaiwain", "ummalqaywayn", "ummalquwwain", "امالقيوين"),
    "AE-RK": ("rk", "rak", "rasalkhaimah", "rasalkhaymah", "raskhaimah", "راسالخيمه"),
    "AE-FU": ("fu", "fuj", "fujairah", "fujeirah", "alfujairah", "الفجيره", "فجيره"),
}


_MARKS = re.compile("[\u0300-\u036f\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")


def _key(text):
    s = unicodedata.normalize("NFKD", str(text)).lower()
    s = _MARKS.sub("", s)  # Latin accents and Arabic vowel marks
    s = s.replace("ـ", "")  # tatweel
    s = re.sub("[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"^(the\s+)?emirate\s+of\s+|^ae-|^امار[هة]\s*", "", s.strip())
    s = re.sub(r"\s*(emirate|امار[هة])$", "", s)
    return re.sub(r"[\s\-'’`.]+", "", s)


_LOOKUP = {}
for _e in EMIRATES:
    for _a in _ALIASES[_e["code"]] + (_e["en"], _e["ar"], _e["code"]):
        _LOOKUP[_key(_a)] = _e


def emirate(text):
    """Find an emirate by ISO code, English or Arabic name or common short form.

    >>> emirate("RAK")["code"]
    'AE-RK'
    """
    e = _LOOKUP.get(_key(text))
    return dict(e) if e else None


# --------------------------------------------------------------------------
# P.O. Box
# --------------------------------------------------------------------------
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_PO_PREFIX = re.compile(
    r"^\s*(p\.?\s*o\.?\s*b(ox)?\.?|post\s*office\s*box|po\s*box|box|ص\s*\.?\s*ب\.?|صندوق\s*بريد)\s*(no\.?|number|#|:)?\s*",
    re.I,
)


def parse_po_box(text):
    """Return the box number as a string of digits, or None if it is not a PO Box.

    Accepts "P.O. Box 12345", "PO BOX 12345", "ص.ب 12345", "12345" and
    Arabic-Indic digits. This is a format check (1-6 digits) only: it does not
    tell whether Emirates Post has issued the box.
    """
    if text is None:
        return None
    s = str(text).translate(_DIGITS)
    s = _PO_PREFIX.sub("", s).strip()
    s = re.sub(r"[\s,]+(dubai|abu dhabi|sharjah|ajman|uae|u\.a\.e\.?|united arab emirates).*$", "", s, flags=re.I)
    if not re.fullmatch(r"\d{1,6}", s) or int(s) == 0:
        return None
    return str(int(s))


def is_valid_po_box(text):
    """True if the text is a well-formed UAE PO Box (1-6 digits, not zero)."""
    return parse_po_box(text) is not None


def format_po_box(text, lang="en"):
    """"P.O. Box 12345" or "ص.ب 12345"."""
    n = parse_po_box(text)
    if n is None:
        raise ValueError("not a PO Box number: %r" % (text,))
    return ("ص.ب " if lang == "ar" else "P.O. Box ") + n


# --------------------------------------------------------------------------
# Postcode field
# --------------------------------------------------------------------------
#: The UAE has no postal codes. Google's address metadata for AE has no postcode
#: field and requires only the street address and the emirate.
HAS_POSTAL_CODES = False

POSTAL_CODE_GUIDANCE = (
    "The UAE has no postal codes. Hide the postcode field for AE or make it optional "
    "and send it empty. Ask for the emirate, area, street and building instead, and "
    "optionally a Makani number and a P.O. Box. If a third-party form will not accept "
    "an empty postcode, '00000' is the usual stand-in; it is a convention, not an "
    "official code."
)


def postal_code_value(required=False):
    """What to send in a postcode field for a UAE address: "" or, if forced, "00000"."""
    return "00000" if required else ""


# --------------------------------------------------------------------------
# Address template
# --------------------------------------------------------------------------
_LABELS = {"en": {"makani": "Makani"}, "ar": {"makani": "مكاني"}}


def format_address(fields, lang="en", country=True):
    """Format a UAE address as a list of lines, top to bottom.

    fields: name, organisation, unit, building, street, area, makani, po_box (or poBox),
    emirate (any form emirate() accepts). Empty fields are skipped. The order
    follows the AE template in Google's address metadata (name, organisation,
    street address, emirate) with area, Makani and P.O. Box placed before the
    emirate.
    """
    f = {("po_box" if k == "poBox" else k): (str(v).strip() if v is not None else "") for k, v in dict(fields).items()}
    lab = _LABELS["ar" if lang == "ar" else "en"]
    lines = []
    for k in ("name", "organisation"):
        if f.get(k):
            lines.append(f[k])
    unit_building = ", ".join(x for x in (f.get("unit"), f.get("building")) if x)
    if unit_building:
        lines.append(unit_building)
    for k in ("street", "area"):
        if f.get(k):
            lines.append(f[k])
    if f.get("makani"):
        try:
            lines.append("%s %s" % (lab["makani"], format_makani(f["makani"])))
        except MakaniError:
            raise ValueError("makani: not a 10-digit Makani number: %r" % f["makani"])
    if f.get("po_box"):
        lines.append(format_po_box(f["po_box"], lang))
    if f.get("emirate"):
        e = emirate(f["emirate"])
        lines.append((e["ar"] if lang == "ar" else e["en"]) if e else f["emirate"])
    if country:
        lines.append(COUNTRY["ar"] if lang == "ar" else COUNTRY["en"])
    return lines
