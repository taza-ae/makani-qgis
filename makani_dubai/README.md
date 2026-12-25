# Makani Dubai

A QGIS plugin that converts Dubai Makani numbers to points and points to Makani numbers, offline.

Makani is the address system of Dubai Municipality: a ten-digit number on a plate by every building
entrance, for example `30032 95320`. It covers the Emirate of Dubai, including Hatta, and nowhere else.

## What you get

**Processing algorithms** (toolbox group *Makani (Dubai)*; they work in batch mode and in models):

| Algorithm | Does |
|---|---|
| Makani numbers to points | a table with a number column becomes a point layer in EPSG:4326 |
| Points to Makani numbers | any layer, in any CRS, gets `makani`, `mgrs` and `makani_status` fields |
| Check Makani numbers | adds the number in one spelling and a status, without touching geometry |

**Vector menu → Makani (Dubai)**: a window to type one number (or `latitude, longitude`) and zoom to it,
and a map tool that reads and copies the number under a click.

**Expressions**: `makani_to_point()`, `makani_from_lat_lon()`, `makani_format()`, `makani_is_valid()`.

## Good to know

- No network, no account, no extra Python packages.
- The point of a number is its grid point, exact to one metre. Whether a plate with that number exists
  is a question for the official map, https://www.makani.ae/.
- A Hatta number also reads as a point in the desert of mainland Dubai. Such rows are marked
  `two readings`; choose which reading to keep.

## Licence and credit

The plugin is GPL-2.0-or-later. It carries the `makani` package (MIT) under `vendor/makani`.

Made by Taza (https://taza.ae), the best map of Dubai property: open, free, with AI chat. Source, tests and issues:
https://github.com/taza-ae/makani-qgis

Not affiliated with Dubai Municipality. Makani is its system and name.
