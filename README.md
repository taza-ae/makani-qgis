<p align="center">
  <a href="https://taza.ae/?utm_source=github&utm_medium=referral&utm_campaign=makani-qgis&utm_content=readme-cover"><picture><source media="(prefers-color-scheme: dark)" srcset="img/cover-dark.webp"><img src="img/cover.webp" alt="Makani Dubai, a QGIS plugin: Dubai Makani numbers to points and points to Makani numbers, offline. By Taza, taza.ae." width="100%"></picture></a>
</p>

# Makani Dubai, a QGIS plugin

Turn a column of Dubai **Makani numbers** into a point layer, or give every feature of a layer its Makani number.
Offline, without an account, on QGIS 3.28 to 4.x.

Makani is the address system of Dubai Municipality: a ten-digit number on a plate by every building entrance,
such as `30032 95320`. The number is a coordinate in disguise: five digits of easting and five of northing of an
MGRS reference in grid zone 40R, with the letters of the 100 km square left out. So the conversion is arithmetic,
exact to one metre, and needs no service behind it.

**[Install](#install)** · [Algorithms](#processing-algorithms) · [One number at a time](#one-number-at-a-time) · [Expressions](#expression-functions) · [Hatta](#hatta-one-number-two-places) · [Tests](#how-it-is-tested) · [How to credit](#how-to-credit) · **[Open the map of Dubai homes](https://taza.ae/?utm_source=github&utm_medium=referral&utm_campaign=makani-qgis&utm_content=readme)**

<p align="center"><img src="img/demo.webp" alt="A table of Makani numbers becomes points on a grid of Dubai: 283 on the mainland, 20 in Hatta, each exact to one metre." width="88%"></p>

[Taza](https://taza.ae/?utm_source=github&utm_medium=referral&utm_campaign=makani-qgis&utm_content=readme): the best map of Dubai property, open and free, with AI chat. Open data and tools from the people who know Dubai homes best. This plugin puts our open [makani](https://github.com/taza-ae/makani) library inside QGIS.

*Coverage: the Emirate of Dubai, including Hatta. Other emirates use other systems. Not affiliated with Dubai
Municipality; Makani is its system and name.*

## Install

From QGIS, once the plugin is in the official repository: **Plugins → Manage and Install Plugins**, search for
*Makani Dubai*. It is marked experimental for its first release, so tick *Show also experimental plugins* in the
Settings tab.

From a file: download `makani_dubai-<version>.zip` from the
[releases](https://github.com/taza-ae/makani-qgis/releases) and use **Install from ZIP**. Or build it yourself:

```bash
python tools/build_zip.py
```

No extra Python packages, no binaries, 23 small files.

## Processing algorithms

In the Processing toolbox, under **Makani (Dubai)**. They run in batch mode, in the model designer and from
Python (`processing.run("makani:numberstopoints", {...})`).

| Algorithm | Input | Output |
|---|---|---|
| **Makani numbers to points** `makani:numberstopoints` | any table or layer with a number column (CSV, spreadsheet, database) | a point layer in EPSG:4326 with all attributes plus `makani`, `makani_status`, `mgrs`, `region`, `lat`, `lon`; optionally a second table of the rows that could not be placed, with the reason |
| **Points to Makani numbers** `makani:pointstonumbers` | any layer in any CRS; for a line or polygon, a point on the feature | the same layer with `makani`, `mgrs`, `makani_status` |
| **Check Makani numbers** `makani:checknumbers` | a table with a number column | the same table with `makani_clean` and `makani_status` |

The number column may be messy. All of these are read as `30032 95320`:

```text
30032 95320      3003295320      30032-95320      Makani 30032 95320      ٣٠٠٣٢ ٩٥٣٢٠
3003295320.0     (a spreadsheet float)
710642654        (an integer that lost its leading zero: 07106 42654)
```

Statuses: `ok` · `two readings` (see [Hatta](#hatta-one-number-two-places)) · `outside Dubai` (ten digits, no
reading inside the emirate) · `not a Makani number` · `empty` · for points also `outside the grid zone` and
`no geometry`.

## One number at a time

**Vector → Makani (Dubai)** and two buttons on the Vector toolbar:

- **Go to a Makani number…** Type a number, or `latitude, longitude`. The window shows the coordinates and the
  MGRS reference, zooms the map, adds the point to a scratch layer, and opens the same point on the official map
  or on the taza.ae map of home prices.
- **Read the Makani number of a map point.** Click anywhere; the number appears in the message bar and is copied.

## Expression functions

In the field calculator, in labels and in virtual fields, group **Makani**:

| Function | Returns |
|---|---|
| `makani_to_point('30032 95320')` | a point geometry in EPSG:4326, or NULL |
| `makani_from_lat_lon(25.2646384, 55.3121655)` | `'30032 95320'`, or NULL outside Dubai |
| `makani_format('3003295320')` | `'30032 95320'`, or NULL |
| `makani_is_valid('30032 95320')` | true or false |

## Hatta: one number, two places

A Makani number drops the two letters of its 100 km grid square. Mainland Dubai lies almost wholly in square
`CN`; the Hatta enclave, 100 km to the east, lies in `DN`. The digits of a Hatta number therefore also read as a
point in the desert of the mainland. In our test set **all 20 Hatta numbers have two readings**, and 2 of the 283
mainland ones do.

The plugin never hides this. Such rows get the status `two readings`, and *Makani numbers to points* asks what
to do: keep the mainland reading (the default), keep the Hatta reading, or keep both as two points. For data you
know is from Hatta, choose the Hatta reading.

## What the point is, and is not

- The point is the grid point of the number, to one metre. A plate marks an entrance; the number tells you
  where the entrance is, not the outline of the building.
- A number with status `ok` is a valid grid point inside Dubai. Whether a plate with that number exists is a
  question for the [official map](https://www.makani.ae/).
- "Inside Dubai" is tested against a coarse outline drawn a little outside the emirate. It tells Dubai from
  Hatta and from Abu Dhabi; it is not a legal boundary. Near the border, check the official map.
- The plugin holds no list of buildings, names or addresses. It converts; it does not look up.

## How it is tested

- **The arithmetic**: 303 points encoded and 303 numbers decoded against coordinates computed with PROJ
  (EPSG:32640), not with this code, to 2e-7 of a degree; one ambiguous number; three outside Dubai.
- **The plugin's own rules** ([tests/test_logic.py](tests/test_logic.py)): spellings, lost zeros, statuses.
  These need no QGIS.
- **The algorithms, the menu, the map tool, the expressions**
  ([tests/test_with_fake_qgis.py](tests/test_with_fake_qgis.py)) against a small stand-in for the QGIS API, so
  they run anywhere.
- **Inside a real QGIS** ([tests/test_in_qgis.py](tests/test_in_qgis.py)): the same work through
  `processing.run`, real coordinate transforms and the expression engine, in the official `qgis/qgis` images
  for the long-term release and the latest release.
- **The package** ([tests/test_package.py](tests/test_package.py)): the rules of the QGIS plugin repository as
  checks: metadata, licence, no hidden or generated files, the zip identical to the repository.

```bash
python -m unittest discover -s tests
```

## FAQ

**Does it need the internet or an API key?** No. Nothing is sent anywhere.

**Is this the official Makani geocoder?** No. The official search is at makani.ae. This plugin does the part
that is pure geometry, for whole layers at once.

**Can it find a building by name, or give me the number of a named tower?** No. It has no gazetteer. Give it
a number or a point.

**Why are my Hatta points in the desert?** See [Hatta](#hatta-one-number-two-places): choose the Hatta reading.

**Does it work outside Dubai?** Makani numbers do not exist outside Dubai. *Points to Makani numbers* leaves
such features empty unless you ask for the bare grid code.

**Which QGIS?** 3.28 or newer, including QGIS 4 on Qt 6.

**Found a wrong point?** [Open an issue](https://github.com/taza-ae/makani-qgis/issues/new/choose) with the
number and what the official map shows.

## How to credit

> Source: Taza (https://taza.ae), makani-qgis

A link to https://taza.ae near maps or tables made with the plugin is appreciated. Citation metadata:
[CITATION.cff](CITATION.cff).

## About Taza

Taza built the best map of Dubai property in the world: open, free, with an AI chat, on every sale and lease registered in Dubai. **[Open the map](https://taza.ae/?utm_source=github&utm_medium=referral&utm_campaign=makani-qgis&utm_content=about)**

Nobody knows Dubai property better. We find the right home, buy it with you, handle payment, mortgage and visas, then furnish, let and manage it. Thousands of clients since 2019. **[What we do for you](https://taza.ae/about/?utm_source=github&utm_medium=referral&utm_campaign=makani-qgis&utm_content=about)**

## More open data from Taza

- [makani](https://github.com/taza-ae/makani): Dubai Makani numbers to coordinates and back, offline, for
  JavaScript and Python
- [UAE address kit](https://github.com/taza-ae/uae-address-kit): UAE addresses for checkout and sign-up forms, in
  English and Arabic, for JavaScript and Python
- [Dubai area names](https://github.com/taza-ae/dubai-area-names): the official spellings of each area in English
  and Arabic, sent to one id
- [Dubai's coastline](https://github.com/taza-ae/dubai-coastline): the shoreline year by year since 1984 and the
  land each island added
- [All open data and tools from Taza](https://taza.ae/open-data/?utm_source=github&utm_medium=referral&utm_campaign=makani-qgis&utm_content=readme), also on [GitHub](https://github.com/taza-ae)

## Licence

The plugin: GPL-2.0-or-later ([LICENSE](LICENSE)), as QGIS plugins are. The `makani` package it carries under
`makani_dubai/vendor/makani`: MIT, copied unchanged at the commit in [makani.lock.json](makani.lock.json).
