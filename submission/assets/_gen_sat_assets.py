import csv
import html
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
ASSETS = BASE / "submission" / "assets"
SAT_HTML_DIR = ASSETS / "_sat_html"
SAT_HTML_DIR.mkdir(parents=True, exist_ok=True)

SITES = [
    {
        "id": "nh55_rsh001",
        "title": "NH-55 · RSH-001 (Open-Road Curve)",
        "lat": 20.600579,
        "lon": 85.642314,
        "zoom": 17,
        "color": "#ea580c",
        "badge": "MEDIUM · RISK 62.7",
        "metrics": "R = 86.6 m  |  Vup 80 → Vsafe 49.2 km/h  |  ΔV = 30.8 km/h",
        "note": "Divided NH-55 curving south of Shyama Charanpur · Ground-truth: confirmed_hazard",
    },
    {
        "id": "sh65_rsh001",
        "title": "SH-65 · RSH-001 (Maniabandha Curve)",
        "lat": 20.437478,
        "lon": 85.433189,
        "zoom": 17,
        "color": "#d97706",
        "badge": "MEDIUM · RISK 55.2",
        "metrics": "R = 80.9 m  |  Vup 70 → Vsafe 47.5 km/h  |  ΔV = 22.5 km/h",
        "note": "Undivided 2-lane SH-65 through Maniabandha · Ground-truth: confirmed_hazard",
    },
    {
        "id": "nh26_rsh001",
        "title": "NH-26 Ghat · RSH-001 (Downhill Curve)",
        "lat": 18.844566,
        "lon": 82.601175,
        "zoom": 17,
        "color": "#dc2626",
        "badge": "HIGH · RISK 80.0",
        "metrics": "R = 45.9 m  |  Vup 60 → Vsafe 35.8 km/h  |  ΔV = 24.2 km/h  |  Grade −7.43%",
        "note": "Hilly Koraput–Jeypore ghat · Pending field/satellite spot-check in GT CSV",
    },
]

SAT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body, #map {{ width: 1280px; height: 720px; overflow: hidden; font-family: "Segoe UI", Arial, sans-serif; }}
  .hud {{
    position: absolute; top: 18px; left: 18px; z-index: 1000;
    background: rgba(15, 23, 42, 0.90); color: #f8fafc;
    border-left: 5px solid {color}; border-radius: 8px;
    padding: 12px 16px; max-width: 560px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.45);
  }}
  .badge {{
    display: inline-block; font-size: 11px; font-weight: 800; letter-spacing: 0.08em;
    color: #fff; background: {color}; padding: 2px 8px; border-radius: 4px; margin-bottom: 6px;
  }}
  .hud h1 {{ font-size: 20px; font-weight: 800; margin-bottom: 4px; }}
  .hud .metrics {{ font-size: 14px; font-weight: 600; color: #5eead4; margin-bottom: 4px; }}
  .hud .coords {{ font-size: 12px; color: #cbd5e1; }}
  .hud .note {{ font-size: 11.5px; color: #94a3b8; margin-top: 4px; }}
  .pin-label {{
    background: rgba(15,23,42,0.88); color: #ffffff; border: 2px solid {color};
    border-radius: 6px; padding: 4px 8px; font-size: 12px; font-weight: 700; white-space: nowrap;
  }}
  .leaflet-control-attribution {{ font-size: 11px !important; background: rgba(255,255,255,0.88) !important; }}
</style>
</head>
<body>
<div id="map"></div>
<div class="hud">
  <div class="badge">{badge}</div>
  <h1>{title}</h1>
  <div class="metrics">{metrics}</div>
  <div class="coords">Coordinates: {lat:.6f}, {lon:.6f} &nbsp;·&nbsp; Zoom {zoom} &nbsp;·&nbsp; rural-speed-auditor</div>
  <div class="note">{note}</div>
</div>
<script>
  const map = L.map('map', {{ zoomControl: false, attributionControl: true }}).setView([{lat}, {lon}], {zoom});
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
    maxZoom: 19,
    attribution: 'Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community | Analysis: rural-speed-auditor'
  }}).addTo(map);
  L.circle([{lat}, {lon}], {{
    color: '{color}', weight: 3, fillColor: '{color}', fillOpacity: 0.16, radius: 55
  }}).addTo(map);
  L.circleMarker([{lat}, {lon}], {{
    color: '#ffffff', weight: 2.5, fillColor: '{color}', fillOpacity: 1, radius: 8
  }}).addTo(map);
</script>
</body>
</html>
"""

for s in SITES:
    out_html = SAT_HTML_DIR / f"sat_{s['id']}.html"
    out_html.write_text(SAT_TEMPLATE.format(**s), encoding="utf-8")
    print(f"Wrote {out_html}")

# Build spotcheck_contact_sheet.html from data/ground_truth_spotcheck.csv
MOSAIC_MAP = {
    ("nh55_dhenkanal_angul", "RSH-001"): "nh55_rsh001_openroad_mosaic.png",
    ("nh55_dhenkanal_angul", "RSH-002"): "gt_nh55_rsh002.png",
    ("nh55_dhenkanal_angul", "RSH-003"): "gt_nh55_rsh003.png",
    ("nh55_dhenkanal_angul", "RSH-004"): "gt_nh55_rsh004.png",
    ("nh55_dhenkanal_angul", "RSH-005"): "gt_nh55_rsh005_junction.png",
    ("rural_sh_nayagarh", "RSH-003"): "sh65_rsh003_gopalpur_mosaic.png",
    ("rural_sh_nayagarh", "RSH-004"): "sh65_rsh004_kuranja_mosaic.png",
    ("rural_sh_nayagarh", "RSH-005"): "sh65_rsh005_siaria_mosaic.png",
    ("rural_sh_nayagarh", "RSH-006"): "gt_sh65_rsh006_bagdharia.png",
    ("rural_sh_nayagarh", "RSH-007"): "gt_sh65_rsh007.png",
    ("rural_sh_nayagarh", "RSH-008"): "gt_sh65_rsh008_kamaladeipur.png",
    ("rural_sh_nayagarh", "RSH-009"): "gt_sh65_rsh009.png",
    ("rural_sh_nayagarh", "RSH-010"): "gt_sh65_rsh010.png",
}

gt_csv = BASE / "data" / "ground_truth_spotcheck.csv"
rows = list(csv.DictReader(gt_csv.open(encoding="utf-8")))

cards_html = []
map_inits = []
for idx, r in enumerate(rows):
    key = (r["corridor"], r["site_id"])
    label = r["label"]
    cls = "ok" if label == "confirmed_hazard" else "art"
    mosaic = MOSAIC_MAP.get(key)
    lat = float(r["lat"])
    lon = float(r["lon"])
    gmaps = f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}"
    if mosaic and (BASE / "docs" / "spotcheck" / mosaic).exists():
        img_block = f'<img src="../../docs/spotcheck/{html.escape(mosaic)}" alt="{html.escape(r["site_id"])}" loading="lazy">'
        src_note = f"Local mosaic: docs/spotcheck/{html.escape(mosaic)}"
    else:
        div_id = f"lmap_{idx}"
        img_block = f'<div id="{div_id}" class="lmap"></div>'
        src_note = "Live Esri World Imagery (zoom 17)"
        map_inits.append({"id": div_id, "lat": lat, "lon": lon})
    cards_html.append(f"""
    <article class="card {cls}">
      <div class="media">{img_block}</div>
      <div class="body">
        <div class="top">
          <strong>{html.escape(r['corridor'])} · {html.escape(r['site_id'])}</strong>
          <span class="pill {cls}">{html.escape(label)}</span>
        </div>
        <div class="meta">{lat:.6f}, {lon:.6f} &nbsp;·&nbsp; Evidence: {html.escape(r['evidence'])} &nbsp;·&nbsp; <a href="{gmaps}" target="_blank">Google Maps</a></div>
        <p class="notes">{html.escape(r['notes'])}</p>
        <div class="src">{src_note}</div>
      </div>
    </article>""")

contact_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Spot-Check Contact Sheet — rural-speed-auditor</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: "Segoe UI", Arial, sans-serif; background: #0f172a; color: #f8fafc; padding: 24px 28px; }}
  header {{ display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 1px solid #334155; padding-bottom: 14px; margin-bottom: 18px; }}
  header h1 {{ font-size: 24px; font-weight: 800; }}
  header p {{ font-size: 13px; color: #94a3b8; margin-top: 4px; }}
  .stats {{ display: flex; gap: 12px; font-size: 12.5px; }}
  .stat {{ background: #1e293b; border: 1px solid #334155; border-radius: 8px; padding: 8px 12px; }}
  .stat strong {{ color: #5eead4; }}
  .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }}
  .card.art {{ border-color: #f59e0b; }}
  .media {{ height: 220px; background: #0b1220; overflow: hidden; }}
  .media img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  .lmap {{ width: 100%; height: 100%; }}
  .body {{ padding: 12px 14px; font-size: 12.5px; flex: 1; display: flex; flex-direction: column; gap: 6px; }}
  .top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .pill {{ font-size: 10.5px; font-weight: 800; text-transform: uppercase; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }}
  .pill.ok {{ background: #166534; color: #dcfce7; }}
  .pill.art {{ background: #92400e; color: #fef3c7; }}
  .meta {{ font-size: 11.5px; color: #cbd5e1; }}
  .meta a {{ color: #5eead4; text-decoration: none; }}
  .notes {{ color: #e2e8f0; line-height: 1.4; font-size: 12px; }}
  .src {{ margin-top: auto; font-size: 10.5px; color: #64748b; padding-top: 4px; border-top: 1px solid #334155; }}
  .note-banner {{ margin-top: 18px; padding: 12px 16px; background: rgba(245,158,11,0.12); border: 1px solid #f59e0b; border-radius: 8px; font-size: 12.5px; color: #fde68a; }}
  footer {{ margin-top: 16px; font-size: 11.5px; color: #94a3b8; text-align: center; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Ground-Truth Spot-Check Contact Sheet</h1>
    <p>All {len(rows)} rows from <code>data/ground_truth_spotcheck.csv</code> — 60-second visual sign-off</p>
  </div>
  <div class="stats">
    <div class="stat">NH-55: <strong>4/5 (80%)</strong></div>
    <div class="stat">SH-65: <strong>10/10 (100%)</strong></div>
    <div class="stat">NH-26 Ghat: <strong style="color:#fcd34d;">0 matched (pending)</strong></div>
  </div>
</header>
<section class="grid">
  {''.join(cards_html)}
</section>
<div class="note-banner">
  <strong>Note:</strong> <code>ghat_nh26_koraput</code> has 0 rows in <code>data/ground_truth_spotcheck.csv</code> yet (see <code>sat_nh26_rsh001.png</code> for the top ghat curve). Signage (<code>already_signed</code>) cannot be verified from satellite imagery alone — requires Street View / field inspection.
</div>
<footer>Imagery credits: Esri World Imagery (Esri, Maxar, Earthstar Geographics) &amp; annotated local mosaics in <code>docs/spotcheck/</code> · © OpenStreetMap contributors (ODbL)</footer>
<script>
  const maps = {json.dumps(map_inits)};
  maps.forEach(m => {{
    const map = L.map(m.id, {{ zoomControl: false, attributionControl: false }}).setView([m.lat, m.lon], 17);
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{ maxZoom: 19 }}).addTo(map);
    L.circleMarker([m.lat, m.lon], {{ color: '#fff', weight: 2, fillColor: '#14b8a6', fillOpacity: 0.95, radius: 7 }}).addTo(map);
  }});
</script>
</body>
</html>
"""

out_contact = ASSETS / "spotcheck_contact_sheet.html"
out_contact.write_text(contact_html, encoding="utf-8")
print(f"Wrote {out_contact} ({len(rows)} cards, {len(map_inits)} live Esri embeds)")
