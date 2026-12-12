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
| `weekly_compilation.py` | repo (copy to PC) | weekly 10 to 15 minute "A Week at the Bird Bath" video from the best clips, with music |
| `snapshot.py` | repo | morning-report line from `hq/backyard-wild.json` |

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

## Weekly long video (`weekly_compilation.py`)

Every Sunday after 4pm it scores the past week's bird clips (`Need to upload`, `Uploaded`, `Compilation only`) by how much moves
at the bath, cuts the busiest 20 s from each, and joins the best into a 10 to 15 minute video in time order, with a day-and-time
caption on each visit, the Backyard Wild tracks underneath, a thumbnail, and a description with one chapter per day.
A quiet week is topped up with the best clips not used in an earlier weekly video. It never moves clips or touches the Shorts uploader.
Output: `C:\BackyardWild\compilations`. Uploads stay off until `UPLOAD_ON = True`; then it uploads scheduled for Sunday 7pm,
using the uploader's saved YouTube sign-in (read only).

### Preview first (uploads nothing)
```
cd C:\BackyardWild
curl -o setup_compilation.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/backyard-wild-weekly/scripts/backyard-wild/setup_compilation.py
py -3.12 setup_compilation.py
```

### Switching weekly uploads on
```
cd C:\BackyardWild
py -3.12 weekly_compilation.py --switch-on
```
It sets `UPLOAD_ON = True`, adds `start-weekly-video.bat` to the Startup folder and starts the hourly check in a minimised window.
`--switch-off` undoes both.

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
