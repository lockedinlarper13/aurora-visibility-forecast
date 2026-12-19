# Raw inputs (referenced, not included)

All raw inputs come from one acquisition snapshot of public sources. `manifest.csv` lists every file with its source URL,
byte range (for GFS GRIB2 messages), SHA-256, publisher checksum where available, download time, HTTP Last-Modified and
ETag. The snapshot archive itself (8,925,066,752 bytes, SHA-256
`caa794e7f5b8b89242fe3bec070f68bd68065c151fdff4f053f07b4b2d2f3d50`) is private and is not deposited; every file in it can
be fetched again from the URLs in `manifest.csv` and checked against the listed SHA-256 values.

| Source | Citation and access | Licence / terms | In this package |
|---|---|---|---|
| Aurorasaurus web observations 2014–2025 (cleaned and transformed CSVs) | MacDonald, E., New Mexico Consortium, Brandt Edson, L., & Natsheh, F. (2026). *Aurorasaurus web observations (2014–2025)* (v1.0 - paper) [Dataset]. Zenodo. https://doi.org/10.5281/zenodo.16783265 | CC0 1.0 (record metadata, `aurorasaurus_zenodo_record_16783265.json`) | Not included. Only derived, aggregated cell-window values (1°, 0.5° or 2° cells × 30-minute windows; counts and a binary outcome) appear in the derived tables. The two pinned CSV hashes are in `manifest.csv` and in the frozen `common.py`. |
| Kp index (nowcast and definitive) | Matzka, J., Bronkalla, O., Tornow, K., Elger, K., & Stolle, C. (2021). *Geomagnetic Kp index* (Version 1.0) [Dataset]. GFZ Data Services. https://doi.org/10.5880/Kp.0001 | CC BY 4.0 | Not included as files; Kp values appear inside the feature tables. |
| OMNI high-resolution 1-minute data (solar wind, AE, SYM-H) | King, J. H., & Papitashvili, N. E., NASA/GSFC Space Physics Data Facility, OMNIWeb / CDAWeb | NASA open data; acknowledge OMNIWeb | Not included as files; derived values appear inside the feature tables. |
| AE index | World Data Center for Geomagnetism, Kyoto, Matsuoka, A., Imajo, S., & Kotani, T. (2017). *AE index* [Dataset]. https://doi.org/10.17593/15031-54800 | WDC Kyoto rules: scientific, non-commercial use; acknowledge and cite the DOI | As above. |
| SYM-H index | Iyemori (1990); WDC for Geomagnetism, Kyoto (ASY/SYM, https://doi.org/10.14989/267216) | As AE | As above. |
| GFS 0.25° forecasts (total cloud cover) | NOAA Global Forecast System on the Registry of Open Data on AWS (https://registry.opendata.aws/noaa-gfs-bdp-pds/); NCEP GFS 0.25° historical archive, NSF NCAR, https://doi.org/10.5065/D65D8PWK | U.S. Government public domain | About 7 GB of byte ranges referenced by `manifest.csv`; 63 MB of admission-audit samples included in `pipeline/AUR-047b/b1-exec/data/`. |

Geometry used Skyfield with the JPL DE440s ephemeris and aacgmv2 2.7.1 with its bundled coefficients (versions in
`pipeline/AUR-053/ENVIRONMENT.txt`).
