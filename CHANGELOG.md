# Changes

## 0.1.2

- The invisible writing-direction marks inside the number pattern are now written as visible escapes.
  Numbers pasted from Arabic text are read exactly as before.
- Every QGIS enum is reached through its class, the spelling QGIS 4 needs.
- Also checked inside QGIS 3.28, the oldest supported version.

## 0.1.1

- Fixed: an expression that used one of the four makani functions could crash QGIS. The functions were
  registered but not kept, so QGIS was left pointing at freed objects. Use this version, not 0.1.0.
- Checked inside QGIS itself, on the long-term and the latest release.

## 0.1.0

First version, marked experimental.

- Processing algorithms: Makani numbers to points, Points to Makani numbers, Check Makani numbers.
- Vector menu: the Makani window and the map tool that reads the number under a click.
- Expression functions: makani_to_point, makani_from_lat_lon, makani_format, makani_is_valid.
- QGIS 3.28 to 4.x (Qt 5 and Qt 6).
- Carries makani 1.0.0.
