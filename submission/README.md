# Hackathon Submission Handoff (`submission/`)

> **Note:** This folder is listed in `.gitignore` so large PDFs, screenshots, and hackathon portal drafts stay local and keep the public GitHub repo clean.

## Quick Guide for Team WizCoders (Joseph & Johann)

| File | What to do with it |
|---|---|
| `idea_submission.md` | **Copy-paste directly** into the 8 fields on the Road Safety Hackathon 2027 portal. Every number is verified from offline runs. |
| `pitch_deck.pdf` | **Upload as the pitch deck** (9 pages, 16:9, zero overflow). Edit `pitch_deck.html` only if you want to tweak wording, then re-export via Edge/Chrome Print-to-PDF. |
| `demo_script.md` | **Read aloud** while recording the demo video (252 words ≈ 1:48 at 140 wpm, strictly under 2 minutes). |
| `run_demo.ps1` | **Run in PowerShell** (`.\submission\run_demo.ps1`) during your screen recording — it runs `pytest`, runs the full offline 3-corridor audit, and opens the maps & PWD brief automatically in one clean take. |
| `assets/spotcheck_contact_sheet.html` | Open in your browser to visually review all 15 ground-truth sites (NH-55 + SH-65) in 60 seconds. |
| `assets/nh26_satellite_check.html` | Open in your browser to visually verify the top 5 NH-26 Koraput Ghat sites at zoom 17 before adding them to `data/ground_truth_spotcheck.csv`. |

## 3-Step Submission Checklist
1. **Review:** Open `pitch_deck.pdf` (9 pages) and `assets/nh26_satellite_check.html` to confirm everything looks sharp.
2. **Record (< 2 min):** Start screen recorder → run `.\submission\run_demo.ps1` → narrate `demo_script.md`.
3. **Submit on Portal:** Paste the 8 sections from `idea_submission.md`, attach `pitch_deck.pdf`, link the demo video + `https://github.com/JosephJonathanFernandes/rural-speed-auditor`.
