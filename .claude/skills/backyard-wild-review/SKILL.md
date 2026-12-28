---
name: backyard-wild-review
description: Weekly Backyard Wild Shorts review. Reads the ThinkStation's review of the channel, works out what the most-watched Shorts have in common (picture, opening, title, description, time of day) and writes what to favour into data/backyard-wild/shorts-style.json. Monday mornings, after the PC sends its review.
---

Follow `CLAUDE.md`. Repo changes allowed here: `data/backyard-wild/shorts-style.json`, `hq/reports/backyard-wild-review.md` and the run log only.
Never upload, change or delete anything on YouTube, and never change the PC's scripts.

## Inputs
- `hq/backyard-wild-review.json`: written each Monday by `C:\BackyardWild\weekly_review.py`. Per video: views, likes,
  views per day over the first week (`viewsPerDay`), age, publish time, title `pattern`, thumbnail brightness/colour/busy
  (0-100), and when the sign-in allows it `avgViewPercent` / `avgViewSeconds`. `top` / `bottom` = best and weakest quarter
  of Shorts at least 3 days old. If it's missing or `asOf` is more than 8 days old, say the PC hasn't sent a review, log the run as `fail` and stop.
- `hq/backyard-wild-review/<id>.jpg`: thumbnails of the top 3 and bottom 3. Look at each one.
- Last week's `data/backyard-wild/shorts-style.json` and `hq/reports/backyard-wild-review.md`.

## What to work out
1. The best 3 and weakest 3 by `viewsPerDay`, with their title, views and (if there) how much people watched.
2. Pictures: in the top vs bottom thumbnails, is the bird big, sharp and in frame? Light? Camera angle? Use the numbers
   in `topVsBottom` as well as your eyes. Only claim a pattern seen in at least 3 Shorts on each side.
3. Copy: which title patterns do best (`titlePatterns`, only patterns with 3 or more Shorts), whether questions beat
   statements, and anything that reads as a mistake (add a `titleFixes` entry for it).
4. Timing: `partOfDay` and the 7am vs 5:30pm slots.
5. Watch time, if present: what the Shorts watched past 80% have in common.

## Write
- `data/backyard-wild/shorts-style.json`: keep `_note`, set `updated`, keep the newest 6 `learnings` (one plain sentence each,
  dated, with the Shorts it rests on), add `titleFixes` only for clear wording mistakes. Set `favour.minLiveliness` only when
  `quality_log` scores show a clear cut-off (leave null otherwise).
- `hq/reports/backyard-wild-review.md`: the week in 5 lines for Simon, numbers first.
- Last step: `python3 scripts/hq/log_run.py backyard-wild-review ok "<one-line summary>"` (use `fail` and say why if the PC sent no review or a step failed).
- Commit `Backyard Wild weekly review [skip ci]` (include `hq/runs.json`), push. Final message: 3 lines for Simon (best Short and why, weakest and why,
  one change made or suggested). Changes that would change what's posted beyond `titleFixes` go in as a suggestion, not a change.
