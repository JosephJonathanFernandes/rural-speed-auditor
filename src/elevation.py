"""Elevation fetching with local caching (Open-Meteo Elevation API).

Offline mode never hits the network: it reads data/elevation_*.json if present and
otherwise returns [] — callers degrade gracefully to flat grade G = 0.0.
Points format everywhere: [(lat, lon, elev_m), ...]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from . import __version__
from .geometry_physics import DEFAULT_MAX_GRADE, haversine_m

OPEN_METEO_ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
MAX_BATCH = 100


def clean_grades(grades, max_grade=DEFAULT_MAX_GRADE):
    """Grade QC along one profile: 3-point longitudinal median FIRST (removes isolated
    SRTM cliff samples), THEN clamp what remains to +/-max_grade.

    Returns [(grade, clamped)]; `clamped` is True only when the post-median grade
    exceeded the threshold. max_grade=None disables QC (raw grades, never clamped).
    """
    n = len(grades)
    if max_grade is None:
        return [(g, False) for g in grades]
    out = []
    for i in range(n):
        window = sorted((grades[max(0, i - 1)], grades[i], grades[min(n - 1, i + 1)]))
        med = window[1]
        clamped = abs(med) > max_grade
        out.append((max(-max_grade, min(max_grade, med)), clamped))
    return out


def downsample_vertices(ways, spacing_m=200.0):
    """Corridor vertices subsampled to roughly one point per spacing_m along each way."""
    pts = []
    for w in ways:
        coords = w.get("coords", [])
        acc = 0.0
        last = None
        for c in coords:
            if last is None:
                pts.append(c)
                last = c
                continue
            acc += haversine_m(last[0], last[1], c[0], c[1])
            last = c
            if acc >= spacing_m:
                pts.append(c)
                acc = 0.0
        if coords and (not pts or pts[-1] != coords[-1]):
            pts.append(coords[-1])
    # de-duplicate (stitched/parallel ways share vertices), rounded to 5 dp (~1 m)
    seen, out = set(), []
    for lat, lon in pts:
        key = (round(lat, 5), round(lon, 5))
        if key not in seen:
            seen.add(key)
            out.append((round(lat, 5), round(lon, 5)))
    return out


def _key(lat, lon):
    return f"{lat:.5f},{lon:.5f}"


def load_elevation_cache(cache_path):
    p = Path(cache_path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    return [(float(r[0]), float(r[1]), float(r[2])) for r in data.get("points", [])]


def save_elevation_cache(cache_path, points):
    p = Path(cache_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"source": "open-meteo elevation",
                             "points": [[a, b, c] for a, b, c in points]}), encoding="utf-8")
    return p


OPEN_ELEVATION_URL = "https://api.open-elevation.com/api/v1/lookup"


def fetch_elevations(lat_lons, timeout=60, session=None):
    """Batch-fetch elevations (Open-Meteo primary, Open-Elevation fallback).

    Returns {latlon_key: elev_m}. Raises only if every provider fails.
    """
    import time
    import requests  # deferred; cache-only paths never import it
    client = session or requests
    headers = {"User-Agent": f"rural-speed-auditor/{__version__}"}
    # Primary: Open-Meteo, 100-point batches; keep whatever succeeds.
    out = {}
    for i in range(0, len(lat_lons), MAX_BATCH):
        batch = lat_lons[i:i + MAX_BATCH]
        params = {"latitude": ",".join(str(a) for a, _ in batch),
                  "longitude": ",".join(str(b) for _, b in batch)}
        try:
            resp = client.get(OPEN_METEO_ELEVATION_URL, params=params, timeout=timeout,
                              headers=headers)
            resp.raise_for_status()
            for (lat, lon), e in zip(batch, resp.json().get("elevation", [])):
                if e is not None:
                    out[_key(lat, lon)] = float(e)
        except Exception:
            break  # provider-level failure (e.g. 429): fall through to fallback
    if len(out) == len(lat_lons):
        return out
    # Fallback: Open-Elevation, small batches with retry/backoff on 429.
    missing = [(a, b) for a, b in lat_lons if _key(a, b) not in out]
    for i in range(0, len(missing), 20):
        batch = missing[i:i + 20]
        for attempt in range(3):
            try:
                resp = client.post(OPEN_ELEVATION_URL,
                                   json={"locations": [{"latitude": a, "longitude": b}
                                                       for a, b in batch]},
                                   timeout=timeout, headers=headers)
                if resp.status_code == 429 and attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                resp.raise_for_status()
                for r in resp.json().get("results", []):
                    if r.get("elevation") is not None:
                        out[_key(r["latitude"], r["longitude"])] = float(r["elevation"])
                break
            except Exception:
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                break
        time.sleep(0.3)
    if not out:
        raise RuntimeError("no elevation provider returned data")
    return out


def get_elevation_points(ways, cache_path, offline=False, use_cache=True):
    """Elevation samples for corridor vertices.

    Offline / cache-hit: local JSON only. Online: fetch missing points, merge, re-cache.
    Any failure degrades gracefully to whatever is cached ([] -> flat G=0 upstream).
    """
    wanted = downsample_vertices(ways)
    cached = {(round(a, 5), round(b, 5)): c for a, b, c in load_elevation_cache(cache_path)}
    if offline or not use_cache:
        return [(a, b, cached[(a, b)]) for a, b in wanted if (a, b) in cached]
    missing = [(a, b) for a, b in wanted if (a, b) not in cached]
    if missing:
        try:
            got = fetch_elevations(missing)
            for key_str, e in got.items():
                lat_s, lon_s = key_str.split(",")
                cached[(round(float(lat_s), 5), round(float(lon_s), 5))] = e
            save_elevation_cache(
                cache_path,
                sorted((a, b, c) for (a, b), c in cached.items()))
        except Exception as exc:  # graceful degradation: use whatever cache we have
            print(f"WARNING: elevation fetch failed ({exc}); using cached samples only",
                  file=sys.stderr)
    return [(a, b, cached[(a, b)]) for a, b in wanted if (a, b) in cached]


class ElevationLookup:
    """Nearest-sample elevation lookup via a simple lat/lon grid (~500 m cells)."""

    CELL_DEG = 0.005

    def __init__(self, points):
        self.points = list(points or [])
        self.grid = {}
        for lat, lon, elev in self.points:
            key = (int(math.floor(lat / self.CELL_DEG)), int(math.floor(lon / self.CELL_DEG)))
            self.grid.setdefault(key, []).append((lat, lon, elev))

    def __bool__(self):
        return bool(self.points)

    def nearest(self, lat, lon, max_dist_m=750.0):
        if not self.points:
            return None
        ci, cj = int(math.floor(lat / self.CELL_DEG)), int(math.floor(lon / self.CELL_DEG))
        best, best_d = None, max_dist_m
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for (a, b, e) in self.grid.get((ci + di, cj + dj), []):
                    d = haversine_m(lat, lon, a, b)
                    if d < best_d:
                        best, best_d = e, d
        return best
