"""Auditable ground-truth validation against manually spot-checked sites.

Ground truth lives in data/ground_truth_spotcheck.csv with labels:
  confirmed_hazard | already_signed | osm_artifact
Matching is by corridor key + site_id, verified by coordinates (<=250 m).
Precision is reported both ways, honestly:
  - precision_all:      confirmed / all inspected
  - precision_decisive: confirmed / (confirmed + osm_artifact)  (already_signed excluded,
                        since a signed site is a true hazard the model correctly located)
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

from .geometry_physics import haversine_m

DEFAULT_GT_PATH = Path("data/ground_truth_spotcheck.csv")
LABELS = ("confirmed_hazard", "already_signed", "osm_artifact")


def load_ground_truth(path=DEFAULT_GT_PATH):
    p = Path(path)
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf-8-sig") as fh:
        rows = []
        for r in csv.DictReader(fh):
            try:
                rows.append({"corridor": r["corridor"].strip(), "site_id": r["site_id"].strip(),
                             "lat": float(r["lat"]), "lon": float(r["lon"]),
                             "label": r["label"].strip(), "evidence": r.get("evidence", ""),
                             "notes": r.get("notes", "")})
            except (KeyError, TypeError, ValueError):
                continue
    return [r for r in rows if r["label"] in LABELS]


def compute_validation(sites, gt_rows, corridor_key, match_radius_m=250.0):
    """Match GT rows for this corridor to flagged sites; return summary dict."""
    by_id = {s["site_id"]: s for s in sites}
    counts = Counter()
    matched, unmatched_gt, coord_mismatch = [], [], []
    for row in gt_rows:
        if row["corridor"] != corridor_key:
            continue
        site = by_id.get(row["site_id"])
        if site is None:
            unmatched_gt.append(row["site_id"])
            continue
        d = haversine_m(row["lat"], row["lon"], site["lat"], site["lon"])
        if d > match_radius_m:
            coord_mismatch.append(f"{row['site_id']} ({d:.0f} m)")
            continue
        counts[row["label"]] += 1
        matched.append({"site_id": row["site_id"], "label": row["label"],
                        "severity": site.get("severity"), "notes": row["notes"]})
    total = sum(counts.values())
    confirmed = counts.get("confirmed_hazard", 0)
    artifacts = counts.get("osm_artifact", 0)
    signed = counts.get("already_signed", 0)
    decisive = confirmed + artifacts
    return {
        "corridor": corridor_key,
        "inspected": total,
        "confirmed_hazard": confirmed,
        "already_signed": signed,
        "osm_artifact": artifacts,
        "precision_all_pct": round(100.0 * confirmed / total, 1) if total else None,
        "precision_decisive_pct": round(100.0 * confirmed / decisive, 1) if decisive else None,
        "unmatched_gt_site_ids": unmatched_gt,
        "coord_mismatches": coord_mismatch,
        "rows": matched,
    }


def format_validation_lines(summary):
    if not summary or not summary.get("inspected"):
        return [f"Spot-check: no ground-truth rows matched for {summary.get('corridor', '?')} "
                f"(see data/ground_truth_spotcheck.csv)"]
    lines = [
        f"inspected_sites: {summary['inspected']} "
        f"(confirmed_hazard={summary['confirmed_hazard']}, already_signed={summary['already_signed']}, "
        f"osm_artifact={summary['osm_artifact']})",
        f"precision_all (confirmed/inspected): {summary['precision_all_pct']}%",
        f"precision_decisive (confirmed/(confirmed+osm_artifact)): {summary['precision_decisive_pct']}%",
    ]
    if summary["unmatched_gt_site_ids"]:
        lines.append(f"gt_rows_not_in_current_sites: {', '.join(summary['unmatched_gt_site_ids'])}")
    if summary["coord_mismatches"]:
        lines.append(f"gt_coord_mismatches_over_250m: {'; '.join(summary['coord_mismatches'])}")
    for r in summary["rows"]:
        if r["label"] != "confirmed_hazard":
            lines.append(f"  non-confirmed {r['site_id']} [{r['label']}]: {r['notes']}")
    lines.append("Note: signage cannot be verified from satellite imagery alone; "
                 "already_signed requires Street View/field inspection (0 in current GT set).")
    return lines
