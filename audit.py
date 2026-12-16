#!/usr/bin/env python3
"""rural-speed-auditor CLI — audit rural highway corridors for speed-transition hazards.

Examples:
  python audit.py --offline                                   # NH-55 baseline
  python audit.py --offline --corridor rural_sh_nayagarh      # undivided SH-65
  python audit.py --offline --corridor all --budget 500000    # both + budget optimiser
  python audit.py --offline --scenario wet --ref "NH 55"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.elevation import get_elevation_points
from src.fetch_osm import (CORRIDORS, filter_ways, get_corridor_data, junction_points,
                           parse_elements)
from src.geometry_physics import (DEFAULT_E, DEFAULT_F, WET_F, audit_corridor,
                                  haversine_m, load_elevation_csv, stitch_ways)
from src.intervention_planner import apply_budget, build_sites
from src.map_renderer import write_kml, write_limitations, write_map, write_pwd_brief, write_sheet
from src.validation import compute_validation, format_validation_lines, load_ground_truth


def parse_bbox(text):
    try:
        vals = tuple(float(x.strip()) for x in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad bbox {text!r}; expected s,w,n,e")
    if len(vals) != 4:
        raise argparse.ArgumentTypeError("bbox must have 4 values: south,west,north,east")
    return vals


def n_high(sites):
    return sum(1 for s in sites if s["severity"] == "High")


def run_scenario(ways, settlements, elev, args, friction, junctions, nh_speed):
    profiles, hazards = audit_corridor(
        ways, settlements, elev_points=elev, e=args.superelevation, f=friction,
        nh_kmh=nh_speed, sh_kmh=args.upstream_sh)
    return profiles, hazards, build_sites(hazards, junction_points=junctions)


def run_corridor(key, preset, args, out_dir):
    """Audit one corridor; write all artifacts into out_dir; return summary dict."""
    bbox = args.bbox or preset["bbox"]
    ref = args.ref if args.ref is not None else preset["ref"]
    cache = args.data_file or preset["cache"]
    nh_speed = args.upstream_nh if key == "nh55_dhenkanal_angul" else preset["upstream_kmh"]

    data = get_corridor_data(bbox, offline=args.offline, cache_path=cache)
    all_ways, settlements = parse_elements(data)
    if not all_ways:
        raise RuntimeError(f"{key}: no highway ways found in corridor data")
    ways, filter_stats = filter_ways(all_ways, ref=ref, all_roads=args.all_roads,
                                     haversine_fn=haversine_m)
    junctions = junction_points(ways)
    ways = stitch_ways(ways)
    filter_stats["stitched_segments"] = len(ways)
    filter_stats["ref_filter"] = "ALL ROADS (--all-roads)" if args.all_roads else ref
    filter_stats["junction_nodes_degree_ge3"] = len(junctions)
    if not ways:
        raise RuntimeError(f"{key}: no ways match ref={ref!r} after filtering: {filter_stats}")

    # Elevation: explicit CSV wins; else preset cache (online fetch + cache, offline cache-only)
    if args.elevation_csv:
        elev = load_elevation_csv(args.elevation_csv)
    else:
        elev = get_elevation_points(ways, preset["elevation_cache"], offline=args.offline)
    elev_source = (f"{args.elevation_csv} ({len(elev)} samples)" if args.elevation_csv
                   else f"{preset['elevation_cache']} ({len(elev)} samples; "
                        f"{'offline cache' if args.offline else 'fetched+cache'})")

    if args.scenario in ("dry", "wet"):
        fr = args.friction if args.scenario == "dry" else WET_F
        profiles, hazards, sites = run_scenario(ways, settlements, elev, args, fr, junctions, nh_speed)
        dry_sites = sites if args.scenario == "dry" else None
        wet_sites = sites if args.scenario == "wet" else None
        dry_hazards = hazards if args.scenario == "dry" else []
        wet_hazards = hazards if args.scenario == "wet" else []
    else:  # compare
        profiles, hazards, sites = run_scenario(ways, settlements, elev, args,
                                                args.friction, junctions, nh_speed)
        dry_profiles, dry_hazards, dry_sites = profiles, hazards, sites
        _, wet_hazards, wet_sites = run_scenario(ways, settlements, elev, args,
                                                 WET_F, junctions, nh_speed)

    selected = apply_budget(sites, args.budget)
    selected_cost = sum(s["estimated_cost_inr"] for s in sites if s["within_budget"])

    validation_lines = None
    if getattr(args, "validate", True):
        val = compute_validation(sites, load_ground_truth(), key)
        validation_lines = format_validation_lines(val)

    total_km = round(sum(haversine_m(a[0], a[1], b[0], b[1])
                         for w in ways for a, b in zip(w["coords"], w["coords"][1:])) / 1000.0, 1)
    total_cost = sum(s["estimated_cost_inr"] for s in sites)
    d_sites = dry_sites if dry_sites is not None else sites
    w_sites = wet_sites if wet_sites is not None else sites
    d_high, w_high = n_high(d_sites), n_high(w_sites)
    d_cost = sum(s["estimated_cost_inr"] for s in d_sites)
    w_cost = sum(s["estimated_cost_inr"] for s in w_sites)
    scenario_summary = {
        "corridor": f"{key} — {preset['label']}",
        "scenario_mode": args.scenario,
        "dry_flagged_points": len(dry_hazards),
        "wet_flagged_points": len(wet_hazards),
        "dry_high_risk_sites": d_high,
        "wet_high_risk_sites": w_high,
        "additional_sites_in_wet": f"{len(w_sites) - len(d_sites):+d} sites ({w_high - d_high:+d} high-risk)",
        "dry_total_audit_sites": len(d_sites),
        "wet_total_audit_sites": len(w_sites),
        "dry_estimated_budget_inr": f"{d_cost:,}",
        "wet_estimated_budget_inr": f"{w_cost:,}",
        "primary_sheet_night_visibility_risk_sites": sum(1 for s in sites if s.get("night_visibility_flag")),
        "junction_review_sites": sum(1 for s in sites if s.get("needs_junction_review")),
        "downhill_curve_sites": sum(1 for s in sites if s.get("downhill_curve_flag")),
        "budget_inr": f"{args.budget:,}" if args.budget else "not set",
        "sites_within_budget": f"{len(selected)} (INR {selected_cost:,})" if args.budget else "n/a",
        "elevation_source": elev_source,
    }
    map_summary = {"total_km": total_km, "dry_high": d_high, "wet_high": w_high,
                   "total_cost_inr": total_cost, "budget_inr": args.budget,
                   "segments": len(ways),
                   "within_budget_n": len(selected) if args.budget else "-"}
    corridor_name = preset["label"] if not args.all_roads else f"All roads ({preset['label']})"

    csv_path, json_path = write_sheet(sites, out_dir)
    map_path = write_map(ways, profiles, sites, out_dir, settlements=settlements,
                         summary=map_summary, corridor_name=corridor_name)
    lim_path = write_limitations(ways, settlements, sites, profiles, out_dir,
                                 elevation_points=elev, filter_stats=filter_stats,
                                 scenario_summary=scenario_summary,
                                 validation_lines=validation_lines)
    kml_path = write_kml(sites, out_dir, corridor_name=corridor_name)
    brief_path = write_pwd_brief(sites, out_dir, corridor_name=corridor_name,
                                 summary=map_summary, validation_lines=validation_lines)

    print(f"\n=== {key}: {preset['label']} ===")
    print(f"Corridor: {len(ways)} stitched segments ({total_km} km) | "
          f"{len(settlements)} settlements/schools | {len(profiles)} profile points | "
          f"{len(elev)} elevation samples")
    print(f"Flagged points: {len(hazards)} -> Audit sites: {len(sites)} | "
          f"Indicative total: INR {total_cost:,} | Map: {map_path.stat().st_size/1e6:.2f} MB")
    print("Dry vs Wet/Night summary:")
    print(f"  {'Scenario':<8} {'Sites':>6} {'High':>5} {'Budget (INR)':>14}")
    for label, ss in (("Dry", d_sites), ("Wet", w_sites)):
        print(f"  {label:<8} {len(ss):>6} {n_high(ss):>5} "
              f"{sum(s['estimated_cost_inr'] for s in ss):>14,}")
    print(f"  Wet delta: {len(w_sites) - len(d_sites):+d} sites, {w_high - d_high:+d} high-risk, "
          f"{len(wet_hazards) - len(dry_hazards):+d} flagged points | "
          f"Junction-review: {scenario_summary['junction_review_sites']} | "
          f"Downhill-curve: {scenario_summary['downhill_curve_sites']}")
    if args.budget:
        print(f"  Budget INR {args.budget:,}: {len(selected)} sites selected "
              f"(INR {selected_cost:,}) — {', '.join(selected) if selected else 'none'}")
    print("Top sites (primary sheet):")
    for s in sites[:10]:
        print(f"  {s['site_id']} [{s['severity']}] risk={s['risk_score']} "
              f"dV={s['delta_v_kmh']} km/h R={s['min_radius_m']} m "
              f"{'JUNCTION-REVIEW ' if s.get('needs_junction_review') else ''}"
              f"INR {s['estimated_cost_inr']:,}  {s['google_maps_link']}")
    if validation_lines:
        print("Spot-Check Precision & Failure Breakdown:")
        for line in validation_lines:
            print(f"  {line}")
    print(f"Wrote:\n  {csv_path}\n  {json_path}\n  {map_path}\n  {lim_path}\n  {kml_path}\n  {brief_path}")
    return {"key": key, "label": preset["label"], "total_km": total_km,
            "dry_sites": len(d_sites), "wet_sites": len(w_sites),
            "dry_high": d_high, "wet_high": w_high,
            "dry_cost": d_cost, "wet_cost": w_cost, "sites": sites, "out_dir": str(out_dir)}


def print_comparison(results):
    print("\n=== Side-by-side corridor comparison ===")
    print(f"  {'Corridor':<44} {'km':>7} {'DryHi':>6} {'WetHi':>6} {'DrySites':>9} {'BudgetDry':>13}")
    for r in results:
        print(f"  {r['label'][:43]:<44} {r['total_km']:>7} {r['dry_high']:>6} {r['wet_high']:>6} "
              f"{r['dry_sites']:>9} {r['dry_cost']:>13,}")


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corridor", choices=["nh55_dhenkanal_angul", "rural_sh_nayagarh",
                                           "ghat_nh26_koraput", "all"],
                    default="nh55_dhenkanal_angul",
                    help="offline corridor preset (default NH-55); 'all' runs every corridor")
    ap.add_argument("--validate", action=argparse.BooleanOptionalAction, default=True,
                    help="include ground-truth spot-check validation (default on; --no-validate to skip)")
    ap.add_argument("--bbox", type=parse_bbox, default=None, help="override preset bbox (s,w,n,e)")
    ap.add_argument("--offline", action="store_true", help="use cached corridor + elevation data only")
    ap.add_argument("--data-file", default=None, help="override preset Overpass cache path")
    ap.add_argument("--output-dir", default="output", help="output directory")
    ap.add_argument("--ref", default=None, help='override preset OSM ref filter, e.g. "NH 55"')
    ap.add_argument("--all-roads", action="store_true", help="audit every road in bbox (ignores --ref)")
    ap.add_argument("--scenario", choices=["dry", "wet", "compare"], default="compare",
                    help="dry (f=0.15), wet/monsoon (f=0.10), or compare both (default)")
    ap.add_argument("--budget", type=int, default=None,
                    help="district budget cap in INR; greedy risk-reduction selection tags within_budget")
    ap.add_argument("--upstream-nh", type=int, default=80, help="assumed NH operating speed km/h")
    ap.add_argument("--upstream-sh", type=int, default=70, help="assumed SH operating speed km/h")
    ap.add_argument("--superelevation", type=float, default=DEFAULT_E, help="e (default 0.07)")
    ap.add_argument("--friction", type=float, default=DEFAULT_F,
                    help="dry lateral friction f (default 0.15); wet mode uses 0.10")
    ap.add_argument("--elevation-csv", default=None,
                    help="optional CSV lat,lon,elev_m (overrides elevation cache/fetch)")
    args = ap.parse_args(argv)

    keys = list(CORRIDORS) if args.corridor == "all" else [args.corridor]
    results = []
    for key in keys:
        out_dir = Path(args.output_dir)
        if args.corridor == "all":
            out_dir = out_dir / key
        try:
            results.append(run_corridor(key, CORRIDORS[key], args, out_dir))
        except Exception as exc:
            print(f"ERROR running corridor {key}: {exc}", file=sys.stderr)
            if args.corridor != "all":
                return 2
    if len(results) > 1:
        print_comparison(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
