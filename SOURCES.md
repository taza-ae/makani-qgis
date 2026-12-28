# Sources

What the plugin rests on.

| What | Source |
|---|---|
| The Makani system, its official search and map | Dubai Municipality, [makani.ae](https://www.makani.ae/) |
| Terms for showing Makani numbers | Dubai Municipality, [Open data for Makani](https://www.dm.gov.ae/open-data/open-data-for-makani/) |
| The conversion code and how it was checked | [taza-ae/makani](https://github.com/taza-ae/makani) (MIT), at the version and commit in [makani.lock.json](makani.lock.json). Its README describes the checks: 1,761 building entrances from Dubai Municipality's public Makani service, each within 1.3 m; the rounding rule; agreement with PROJ |
| Expected coordinates of the test vectors in `tests/vectors.json` | computed with PROJ, EPSG:32640 (WGS 84 / UTM zone 40N), by `tools/make_vectors.py` of the makani repository, not by this code |
| Rules for packages in the QGIS plugin repository | [plugins.qgis.org/docs/publish](https://plugins.qgis.org/docs/publish), read 2026-12-23 |
| Metadata for QGIS 3 and QGIS 4 in one package | QGIS wiki, [Plugin migration to be compatible with Qt5 and Qt6](https://github.com/qgis/QGIS/wiki/Plugin-migration-to-be-compatible-with-Qt5-and-Qt6), read 2026-12-23 |

The plugin reads no data at run time. It holds no register of plates, buildings or addresses.
When you show Makani numbers, name Dubai Municipality, as its open-data terms ask.
