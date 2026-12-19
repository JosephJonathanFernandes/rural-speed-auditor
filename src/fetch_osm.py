"""Fetch highway + settlement geometry from OpenStreetMap Overpass API, with local cache."""
from __future__ import annotations

import json
from pathlib import Path

import requests

from . import __version__

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# NH-55 Dhenkanal -> Angul rural stretch, Odisha (south, west, north, east)
DEFAULT_BBOX = (20.58, 85.02, 20.92, 85.68)
DEFAULT_CACHE = Path("data/sample_corridor.json")

# Offline corridor presets. `ref` is the OSM ref filter; `upstream_kmh` is the
# assumed operating speed for trunk/primary tags on that corridor.
CORRIDORS = {
    "nh55_dhenkanal_angul": {
        "label": "NH-55 Dhenkanal-Angul (upgraded, divided)",
        "bbox": DEFAULT_BBOX,
        "cache": Path("data/sample_corridor.json"),
        "ref": "NH 55",
        "upstream_kmh": 80,
        "elevation_cache": Path("data/elevation_nh55.json"),
    },
    "rural_sh_nayagarh": {
        "label": "SH-65 Nayagarh (undivided 2-lane rural SH)",
        "bbox": (20.33, 85.02, 20.54, 85.60),
        "cache": Path("data/corridor_rural_sh.json"),
        "ref": "SH 65",
        "upstream_kmh": 70,
        "elevation_cache": Path("data/elevation_rural_sh.json"),
    },
    "ghat_nh26_koraput": {
        "label": "NH-26 Koraput-Jeypore Ghat (hilly 2-lane)",
        "bbox": (18.72, 82.58, 19.02, 83.10),
        "cache": Path("data/corridor_ghat_koraput.json"),
        "ref": "NH 26",
        "upstream_kmh": 60,
        "elevation_cache": Path("data/elevation_ghat_nh26.json"),
    },
}


def expand_bbox(bbox, margin=0.05):
    s, w, n, e = bbox
    return (max(-90.0, s - margin), max(-180.0, w - margin),
            min(90.0, n + margin), min(180.0, e + margin))


def build_query(bbox=DEFAULT_BBOX):
    s, w, n, e = bbox
    es, ew, en, ee = expand_bbox(bbox)
    bb = f"{s},{w},{n},{e}"
    ebb = f"{es},{ew},{en},{ee}"
    return f"""
[out:json][timeout:120];
(
  way["highway"~"trunk|primary|secondary"]({bb});
  node["place"~"village|hamlet|town"]({ebb});
  way["place"~"village|hamlet|town"]({ebb});
  way["landuse"="residential"]({ebb});
  node["amenity"~"school|college"]({ebb});
  way["amenity"~"school|college"]({ebb});
);
out geom qt;
""".strip()


def fetch_overpass(bbox=DEFAULT_BBOX, timeout=120, session=None):
    """POST query to Overpass; returns parsed JSON dict."""
    query = build_query(bbox)
    post = (session or requests).post
    headers = {"User-Agent": f"rural-speed-auditor/{__version__} (Road Safety Hackathon 2027 PoC)",
               "Accept": "application/json"}
    resp = post(OVERPASS_URL, data={"data": query}, timeout=timeout, headers=headers)
    resp.raise_for_status()
    return resp.json()


def save_cache(data, cache_path=DEFAULT_CACHE):
    cache_path = Path(cache_path)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    with cache_path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh)
    return cache_path


def load_cache(cache_path=DEFAULT_CACHE):
    with Path(cache_path).open(encoding="utf-8") as fh:
        return json.load(fh)


def get_corridor_data(bbox=DEFAULT_BBOX, offline=False, cache_path=DEFAULT_CACHE, timeout=120):
    """Offline-first: load cache. Online: fetch, cache, return. Falls back to cache on fetch failure."""
    cache_path = Path(cache_path)
    if offline:
        if not cache_path.exists():
            raise FileNotFoundError(
                f"--offline requested but cache missing: {cache_path}. "
                "Run once online (without --offline) to populate it.")
        return load_cache(cache_path)
    try:
        data = fetch_overpass(bbox, timeout=timeout)
        save_cache(data, cache_path)
        return data
    except Exception:
        if cache_path.exists():
            print(f"WARNING: Overpass fetch failed; falling back to cache {cache_path}")
            return load_cache(cache_path)
        raise


def normalize_ref(ref):
    """'NH 55' / 'NH55' / 'NH-55' -> 'NH55'."""
    return "".join(ch for ch in (ref or "") if ch.isalnum()).upper()


def refs_match(tags, target_ref):
    """True if any ';'-separated ref/ref:name value matches target after normalization."""
    if not target_ref:
        return True
    target = normalize_ref(target_ref)
    for key in ("ref", "ref:name", "nat_ref"):
        for part in str(tags.get(key, "")).split(";"):
            if normalize_ref(part) == target:
                return True
    return False


def way_length_m(way, haversine_fn):
    c = way.get("coords", [])
    return sum(haversine_fn(a[0], a[1], b[0], b[1]) for a, b in zip(c, c[1:]))


def filter_ways(ways, ref="NH 55", all_roads=False, haversine_fn=None):
    """Corridor filter + junction/toll/bridge-approach exclusion.

    Returns (kept_ways, stats) where stats counts every excluded segment by reason.
    Bridge approaches: bridge=yes segments under 300 m (short approach spans where
    tight radii are expected); long mainline bridges are kept.
    """
    if haversine_fn is None:
        from .geometry_physics import haversine_m as haversine_fn  # local, avoids cycle at import
    stats = {"input_ways": len(ways), "kept_ways": 0, "excluded_ref_mismatch": 0,
             "excluded_link": 0, "excluded_roundabout": 0, "excluded_toll_or_bridge_approach": 0}
    kept = []
    for w in ways:
        tags = w.get("tags", {}) or {}
        hw = str(tags.get("highway", ""))
        if hw.endswith("_link"):
            stats["excluded_link"] += 1
            continue
        if tags.get("junction") in ("roundabout", "circular") or hw == "roundabout":
            stats["excluded_roundabout"] += 1
            continue
        is_toll = ("toll" in tags or tags.get("amenity") == "toll_booth"
                   or tags.get("junction") == "toll_plaza" or hw == "toll_gantry")
        is_bridge_approach = (str(tags.get("bridge", "")).lower() in ("yes", "true", "1")
                              and way_length_m(w, haversine_fn) < 300.0)
        if is_toll or is_bridge_approach:
            stats["excluded_toll_or_bridge_approach"] += 1
            continue
        if not all_roads and ref and not refs_match(tags, ref):
            stats["excluded_ref_mismatch"] += 1
            continue
        kept.append(w)
    stats["kept_ways"] = len(kept)
    return kept, stats


def junction_points(ways, min_degree=3):
    """Coords of OSM nodes shared by >= min_degree distinct highway ways.

    Node coords are recovered by zipping each way's `nodes` ids with its geometry.
    Used for the junction-review flag (sites within 40 m of such a node).
    """
    degree = {}
    coord_of = {}
    for w in ways:
        nodes = w.get("nodes") or []
        coords = w.get("coords") or []
        for nid, c in zip(nodes, coords):
            degree.setdefault(nid, set()).add(w.get("id"))
            coord_of[nid] = c
    return [coord_of[nid] for nid, ws in degree.items()
            if len(ws) >= min_degree and nid in coord_of]


def _centroid(coords):
    if not coords:
        return None
    return (sum(c[0] for c in coords) / len(coords),
            sum(c[1] for c in coords) / len(coords))


def parse_elements(data):
    """Split raw Overpass JSON into (highway_ways, settlements).

    highway_ways: [{id, tags, coords:[(lat,lon),...]}]
    settlements:  [{id, kind, name, lat, lon, tags}]
    """
    ways, settlements = [], []
    for el in data.get("elements", []):
        tags = el.get("tags", {}) or {}
        geom = [(g["lat"], g["lon"]) for g in el.get("geometry", [])]
        if el.get("type") == "way" and "highway" in tags:
            if len(geom) >= 2:
                ways.append({"id": el.get("id"), "tags": tags, "coords": geom,
                             "nodes": list(el.get("nodes", []))})
            continue
        centre = None
        if el.get("type") == "node" and "lat" in el:
            centre = (el["lat"], el["lon"])
        elif geom:
            centre = _centroid(geom)
        if centre is None:
            continue
        kind = None
        if tags.get("place") in ("village", "hamlet", "town"):
            kind = tags["place"]
        elif tags.get("landuse") == "residential":
            kind = "residential"
        elif tags.get("amenity") in ("school", "college"):
            kind = tags["amenity"]
        if kind:
            settlements.append({"id": el.get("id"), "kind": kind,
                                "name": tags.get("name", ""), "lat": centre[0],
                                "lon": centre[1], "tags": tags})
    return ways, settlements
