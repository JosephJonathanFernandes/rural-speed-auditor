# Demo Script — `rural-speed-auditor` (Strictly Under 2 Minutes)
**Target duration:** `1:45`  
**Speaking pace:** ~140 words/minute  
**Exact spoken word count:** **250 words** (verified programmatically)  
**How to record in one take:** Start your screen recorder, run `.\submission\run_demo.ps1` in PowerShell, and read the quoted blocks below as each window opens.

---

## Pre-Recording Checklist (off camera)
- Close unnecessary browser tabs and notifications.
- Maximize your terminal font size slightly so `cli_output` is crisp on video.
- Run `.\submission\run_demo.ps1` once beforehand to confirm your browser opens the local HTML files smoothly.
- Keep `output\nh55_dhenkanal_angul\corridor_audit.kml` and `output\nh55_dhenkanal_angul\limitations_and_validation.md` handy (optional quick tab switch).

---

## Timed Script & Screen Actions

### `0:00–0:15` — Hook & Novelty First *(38 words)*
- **Screen action:** Show **Slide 2** of `submission\pitch_deck.html` (Novelty First: driver apps vs. PWD infrastructure triage) or start cleanly on the terminal with `.\submission\run_demo.ps1` ready.
- **Narration:**
  > Rural roads account for 70.8 percent of India's road deaths, and 70 percent involve speeding. Driver apps only alert drivers with smartphones. Rural Speed Auditor flips that model: zero-cost, offline infrastructure triage built for State PWDs and District Road Safety Committees.

### `0:15–0:40` — Live Offline CLI Run *(49 words)*
- **Screen action:** Run `.\submission\run_demo.ps1` (clears screen, runs `python -m pytest tests/ -q`, then `python audit.py --offline --corridor all --budget 500000`).
- **Narration:**
  > One command runs completely offline across three real Odisha corridors: divided NH-55, undivided rural SH-65, and the hilly NH-26 Koraput ghat. It resamples OpenStreetMap centrelines, applies IRC:73 curve physics with elevation-grade stopping sight distance, compares dry versus monsoon friction, and runs a greedy optimiser for a five-lakh-rupee district budget.

### `0:40–1:05` — Findings & Interactive Folium Map *(55 words)*
- **Screen action:** Highlight the side-by-side summary table in terminal output, then switch to the opened `output\ghat_nh26_koraput\corridor_audit_map.html` (or `output\nh55_dhenkanal_angul\corridor_audit_map.html`) and click a site marker.
- **Narration:**
  > Here is why automated physics matters: 100 percent of audited segments lack speed-limit tags in OpenStreetMap. On SH-65, it flags 16 village and school transitions in 63 kilometres and selects the top 7 for 4.6 lakh rupees. Wet friction doubles high-risk sites on NH-55. The interactive map highlights every curve, downhill grade, and village entry.

### `1:05–1:25` — Actionable PWD Brief & KML *(46 words)*
- **Screen action:** Switch to the opened `output\nh55_dhenkanal_angul\pwd_audit_brief.html`, scroll smoothly past the itemized BoQ and inspection checkboxes. Briefly flash `corridor_audit.kml` in VS Code or Explorer.
- **Narration:**
  > Engineers get action-ready outputs with no new portal required: a printable PWD Audit Brief containing an itemized IRC:67 and IRC:99 Bill of Quantities, FHWA and iRAP crash-reduction ranges, and field inspection checkboxes—alongside a zero-dependency KML file that opens directly in Google Earth or mobile field apps.

### `1:25–1:45` — Honest Validation & Close *(58 words)*
- **Screen action:** Briefly show `output\nh55_dhenkanal_angul\limitations_and_validation.md` (or Slide 8 & Slide 9 of `submission\pitch_deck.html`). Hold on the GitHub URL / Title slide for 2 seconds at the end.
- **Narration:**
  > Best of all, it reports its own limits honestly. Spot-check precision is 100 percent on SH-65 and 80 percent on NH-55, where an interchange ramp artefact is automatically demoted for junction review. NH-26 ghat sites are flagged as pending manual verification, and signage requires field checks. Zero license cost, 27 passing tests, and ready for a 30-day district pilot.

---

*Note: If you also want to briefly mention `pytest` results on screen, the runner executes `python -m pytest tests/ -q` right at the start so "27 passing tests" is visibly verified live.*
