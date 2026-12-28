# Backyard Wild scripts

The Backyard Wild pipeline runs on the ThinkStation from `C:\BackyardWild`. Only some of its scripts live in this repo.

| Script | Where it lives | What it does |
|---|---|---|
| `clipper.py` | repo + PC | saves OBS replay-buffer clips when something moves at the bath |
| `bird_sorter.py` | PC only | sorts clips into Need to upload / no bird |
| `upload_clips.py --watch` | PC only | makes vertical Shorts, schedules 2 a day (07:00, 17:30) 3 days ahead, runs `bw_status.py` every 2 h |
| `bw_status.py` | PC only | pushes counts to `hq/backyard-wild.json` |
| `build_loop.py`, `stream_loop.py` | PC only | 24/7 highlights loop (stopped by Simon on 1 Dec 2026) |
| `make_music.py` | PC only | original ambient tracks in `C:\BackyardWild\music` |
| `shorts_sound.py` | repo (copy to PC) | lays one of those tracks under each Short |
| `snapshot.py` | repo | morning-report line from `hq/backyard-wild.json` |
| `weekly_review.py` | repo (copy to PC) | Monday review of every Short's views (read only), sent to `hq/backyard-wild-review.json` |
| `shorts_quality.py` | repo (copy to PC) | cuts the empty start so a Short opens on the bird, saves the best frame as its thumbnail, fixes clumsy titles |
| `best_of.py` | repo (copy to PC) | first week of each month: last month's 5 most-watched Shorts cut into one new ~50 s best-of Short with music, scheduled next day at noon |
| `setup_quality.py` | repo | preview (default), `--switch-on` / `--switch-off` for all of the above |

## Background music on Shorts (`shorts_sound.py`)

Uses Backyard Wild's own tracks, so it costs nothing and can't get a copyright claim on YouTube, TikTok or Instagram.
Random track and start point per Short, 0.6 s fade in, 1.5 s fade out, loudness evened to -16 LUFS.
If the clip has camera sound, the birds stay on top and the music sits about 12 dB under them.

### Listen first
Copy `shorts_sound.py` into `C:\BackyardWild`, then in a Command Prompt:
```
cd C:\BackyardWild
py -3.12 shorts_sound.py "C:\BackyardWild\shorts\<any Short>.mp4"
```
It writes `<name> with music.mp4` next to it and changes nothing else.

### Switching it on
Easiest: in a Command Prompt on the ThinkStation run
```
cd C:\BackyardWild
curl -o setup_music.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/main/scripts/backyard-wild/setup_music.py
py -3.12 setup_music.py
```
It does the steps below, keeps a backup of `upload_clips.py`, plays a sample and restarts the uploader. By hand instead:
1. In `shorts_sound.py`, set `MUSIC_ON = True`.
2. In `upload_clips.py`, in `make_short`, change the last line `return dst` to:
   ```python
   import shorts_sound
   return shorts_sound.maybe_add_music(dst)
   ```
3. In `build_text`, change the line `Caught automatically by our motion camera in a small side garden. No added music.` to
   `Caught automatically by our motion camera in a small side garden. Music: original, made for Backyard Wild.`
4. Close the uploader window and start `start-uploader.bat` again (or restart the PC). Only Shorts made after this get music;
   ones already scheduled on YouTube stay as they are.

## Known issue: good clips retired while the PC is off
`upload_clips.py` moves any unpicked clip older than 7 days (by file date) to `Compilation only`. When the PC is off for a week,
the whole waiting pile ages out at the next start, as happened on 9 Dec 2026 (57 waiting on 1 Dec, 0 after).
Quick fix: move the clips from `untagged\Compilation only` back to `untagged\Need to upload`; the next hourly run picks the best.
Lasting fix, in `run_once`, keep the best two weeks of clips whatever their age, by changing the final loop to:
```python
    if not test:
        keep = 2 * len(PUBLISH_TIMES) * 7          # two weeks of slots
        for _, clip, _, age_days in waiting[keep:]:
            if age_days > WAIT_DAYS_BEFORE_COMPILATION_ONLY:
                move(clip, COMPILATION_ONLY)
```

## Weekly review and better Shorts (`setup_quality.py`, off until Simon says yes)
`py -3.12 setup_quality.py` downloads `weekly_review.py` and `shorts_quality.py`, makes a read-only review of the channel
(stays on the PC) and improved copies of the 3 newest Shorts in `C:\BackyardWild\quality-preview`. It changes nothing else.
`--switch-on` hooks `shorts_quality` into `make_short` (and the title/description functions) the same way the music step is
hooked, turns on the Monday 8am review (sent to Site Factory with the key `bw_status.py` uses), sets thumbnails for scheduled
Shorts, switches the monthly best-of Short on (`best_of.py`, run from the review's hourly loop), and restarts the uploader. Claude's weekly worker (`.claude/skills/backyard-wild-review`) then reads the review and
writes what to favour into `data/backyard-wild/shorts-style.json`, which `shorts_quality.py` reads once a day.
