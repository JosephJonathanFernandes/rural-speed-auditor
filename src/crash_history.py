"""Optional crash-history weighting from an iRAD/eDAR export.

CSV columns (case-insensitive): lat|latitude, lon|longitude|lng, year, severity.
Lines starting with '#' are comments. Only fatal and grievous crashes count.

The uplift is deliberately simple and auditable by hand: +5 risk points per fatal or
grievous crash within 250 m of a site, capped at +20 (risk score still capped at 100).
It nudges the physics ranking towards recorded harm; it does not replace it.
"""
from __future__ import annotations

import csv
from pathlib import Path

from .geometry_physics import haversine_m

CRASH_RADIUS_M = 250.0
UPLIFT_PER_CRASH = 5.0
MAX_UPLIFT = 20.0
COUNTED_SEVERITIES = ("fatal", "grievous")


class CrashHistory:
    """Loaded crash records plus load diagnostics for the limitations report."""

    def __init__(self, crashes, source="", skipped_rows=0, ignored_severity=0):
        self.crashes = list(crashes)
        self.source = str(source)
        self.skipped_rows = skipped_rows
        self.ignored_severity = ignored_severity

    def count_near(self, lat, lon, radius_m=CRASH_RADIUS_M):
        return sum(1 for c in self.crashes
                   if haversine_m(lat, lon, c["lat"], c["lon"]) <= radius_m)


def crash_uplift(count):
    return min(UPLIFT_PER_CRASH * count, MAX_UPLIFT)


def load_crash_csv(path):
    """Parse a crash CSV. Malformed rows are skipped and counted, never fatal.
    Raises ValueError if the file lacks the required columns."""
    p = Path(path)
    with p.open(newline="", encoding="utf-8-sig") as fh:
        lines = [ln for ln in fh if not ln.lstrip().startswith("#")]
    reader = csv.DictReader(lines)
    fields = {f.strip().lower(): f for f in (reader.fieldnames or [])}
    lat_f = fields.get("lat") or fields.get("latitude")
    lon_f = fields.get("lon") or fields.get("longitude") or fields.get("lng")
    sev_f = fields.get("severity")
    year_f = fields.get("year")
    if not (lat_f and lon_f and sev_f and year_f):
        raise ValueError(f"{p}: crash CSV needs lat, lon, year, severity columns "
                         f"(found {reader.fieldnames})")
    crashes, skipped, ignored = [], 0, 0
    for row in reader:
        try:
            lat, lon = float(row[lat_f]), float(row[lon_f])
            year = int(str(row[year_f]).strip())
            if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                raise ValueError("coordinates out of range")
        except (TypeError, ValueError):
            skipped += 1
            continue
        severity = (row[sev_f] or "").strip().lower()
        if not severity.startswith(COUNTED_SEVERITIES):
            ignored += 1
            continue
        crashes.append({"lat": lat, "lon": lon, "year": year, "severity": severity})
    return CrashHistory(crashes, source=p, skipped_rows=skipped, ignored_severity=ignored)
