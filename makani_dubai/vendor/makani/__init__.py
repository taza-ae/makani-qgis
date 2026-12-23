"""Offline Makani number <-> coordinates for Dubai, plus UAE address helpers.

A Makani number is the 5-digit easting and 5-digit northing, in metres, of an
MGRS reference in grid zone 40R (WGS 84), written without the 100 km square
letters: ``40R CN 26036 71492`` is Makani ``26036 71492``.

No network, no dependencies. Source: Taza (https://taza.ae), makani.
"""

from ._core import (
    DUBAI_REGION,
    HATTA_REGION,
    MakaniError,
    decode,
    decode_all,
    encode,
    format_makani,
    from_mgrs,
    in_dubai,
    is_valid_makani,
    makani_url,
    parse_makani,
    to_mgrs,
    to_utm,
    from_utm,
    taza_url,
)
from . import address

__version__ = "1.0.0"

__all__ = [
    "DUBAI_REGION",
    "HATTA_REGION",
    "MakaniError",
    "address",
    "decode",
    "decode_all",
    "encode",
    "format_makani",
    "from_mgrs",
    "from_utm",
    "in_dubai",
    "is_valid_makani",
    "makani_url",
    "parse_makani",
    "taza_url",
    "to_mgrs",
    "to_utm",
]
