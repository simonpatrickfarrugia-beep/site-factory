"""Backyard Wild monthly best-of Short.

Runs on the ThinkStation, next to upload_clips.py in C:\\BackyardWild (weekly_review.py --watch calls it).
In the first week of each month it takes last month's 5 most-watched Shorts, cuts the busiest 10 seconds of each,
joins them into one new vertical Short (about 50 seconds) with one of your own music tracks under it, and schedules it
for the next day at noon. Because it's a new edit of the best moments, not a repost, YouTube treats it as new content.

    py -3.12 best_of.py            make last month's best-of now and open it (never uploads)
    py -3.12 best_of.py --upload   make it and schedule it (only when BESTOF_ON is True)
"""

import datetime as dt
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BESTOF_ON = False                          # True = weekly_review.py --watch uploads one each month
BASE = Path(os.environ.get("BW_BASE", r"C:\BackyardWild"))
OUT_DIR = BASE / "best-of"
MAP = BASE / "shorts_map.json"             # YouTube id -> Short file, written by shorts_quality.set_thumbnails()
PIECES = 5
PIECE_SECONDS = 10
PUBLISH_HOUR = 12                          # noon Melbourne, between the 7:00 and 17:30 Shorts
MEL = dt.timezone(dt.timedelta(hours=11))

sys.path.insert(0, str(BASE))


def say(msg=""):
    print(msg, flush=True)


def last_month(today=None):
    today = today or dt.datetime.now(MEL).date()
    first = today.replace(day=1)
    end = first - dt.timedelta(days=1)
    return end.replace(day=1), end


def local_shorts():
    return [p for p in BASE.rglob("*.mp4")
            if not ({"compilations", "best-of", "quality-preview", "reviews"} & set(p.parts))
            and "improved" not in p.stem and ".trim" not in p.name and p.stat().st_size > 100_000]


def find_file(vid, seconds, files, mapping, used):
    """The Short file for a YouTube id: from the map, or else the only file of the same length."""
    if vid in mapping and Path(mapping[vid]).exists():
        return Path(mapping[vid])
    import shorts_quality as q
    same = [p for p in files if p not in used and abs(q.duration(p) - seconds) < 0.6]
    return same[0] if len(same) == 1 else None


def pick(month_start, month_end):
    import weekly_review as wr
    review, _ = wr.make_review()
    inside = [v for v in review["videos"] if v["short"] and
              month_start <= dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00")).astimezone(MEL).date() <= month_end]
    inside.sort(key=lambda v: v["viewsPerDay"], reverse=True)
    mapping = json.loads(MAP.read_text(encoding="utf-8")) if MAP.exists() else {}
    files, picked, used = local_shorts(), [], set()
    for v in inside:
        f = find_file(v["id"], v["seconds"], files, mapping, used)
        if f:
            picked.append((v, f))
            used.add(f)
        if len(picked) == PIECES:
            break
    return picked


def build(picked, out_path, rng):
    import shorts_quality as q
    import shorts_sound
    work = Path(tempfile.mkdtemp(prefix="bw-bestof-"))
    parts = []
    for i, (v, f) in enumerate(picked):
        series = q.motion(f)
        vals = [x for _, x in series]
        n = max(1, int(PIECE_SECONDS * 4))
        start = 0.0
        if len(vals) > n:
            best = max(range(len(vals) - n + 1), key=lambda s: sum(vals[s:s + n]))
            start = series[best][0]
        part = work / f"{i}.mp4"
        q.run(["-y", "-ss", f"{start:.2f}", "-t", str(PIECE_SECONDS), "-i", f, "-an",
               "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,"
                      "fade=t=in:d=0.25,fade=t=out:st=" + f"{PIECE_SECONDS - 0.25}:d=0.25",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", part])
        if part.exists():
            parts.append(part)
    if len(parts) < 3:
        raise RuntimeError(f"only {len(parts)} pieces could be made")
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    silent = work / "joined.mp4"
    q.run(["-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    shorts_sound.add_music(silent, out_path, rng=rng)
    if not Path(out_path).exists():
        raise RuntimeError("couldn't add the music")
    thumb = Path(out_path).with_suffix(".jpg")
    info = q.analyse(out_path)
    q.save_thumb(out_path, info["best"], thumb)
    return thumb


def text(month_start, picked):
    name = month_start.strftime("%B")
    title = f"The Best Bird Bath Visits of {name} | Backyard Wild #Shorts"
    lines = [f"Our most-watched moments at the bird bath in {name} {month_start.year}, all in one Short.", "",
             "From these Shorts:"]
    lines += [f"{i + 1}. {v['title']}: https://youtu.be/{v['id']}" for i, (v, _) in enumerate(picked)]
    lines += ["", "Caught automatically by our motion camera in a small side garden in Melbourne.",
              "Music: original, made for Backyard Wild.",
              "Watch the bird bath live, and new Shorts twice a day: https://www.youtube.com/@BackyardWildAU",
              "", "#birds #birdbath #backyardbirds #melbourne #australianbirds"]
    return title, "\n".join(lines)


def upload(video, thumb, title, desc, when):
    import weekly_review as wr
    from googleapiclient.discovery import build as gbuild
    from googleapiclient.http import MediaFileUpload
    yt = gbuild("youtube", "v3", credentials=wr.creds(), cache_discovery=False)
    body = {"snippet": {"title": title[:100], "description": desc, "categoryId": "15",
                        "tags": ["birds", "bird bath", "backyard birds", "Melbourne", "Australian birds", "best of"]},
            "status": {"privacyStatus": "private", "publishAt": when.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
                       "selfDeclaredMadeForKids": False}}
    r = yt.videos().insert(part="snippet,status", body=body,
                           media_body=MediaFileUpload(str(video), chunksize=16 * 1024 * 1024, resumable=True)).execute()
    try:
        yt.thumbnails().set(videoId=r["id"], media_body=MediaFileUpload(str(thumb))).execute()
    except Exception:
        pass
    return r["id"]


def make(do_upload=False, today=None):
    ms, me = last_month(today)
    say(f"Best-of for {ms:%B %Y}")
    picked = pick(ms, me)
    if len(picked) < 3:
        say(f"   only {len(picked)} of last month's top Shorts found on this PC, so no best-of this month")
        return None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"best-of-{ms:%Y-%m}.mp4"
    thumb = build(picked, out, random.Random(ms.toordinal()))
    title, desc = text(ms, picked)
    (OUT_DIR / f"best-of-{ms:%Y-%m}.txt").write_text(title + "\n\n" + desc, encoding="utf-8")
    say(f"   made {out.name} from: " + ", ".join(v["title"] for v, _ in picked))
    if do_upload and BESTOF_ON:
        when = dt.datetime.now(MEL).replace(hour=PUBLISH_HOUR, minute=0, second=0, microsecond=0) + dt.timedelta(days=1)
        vid = upload(out, thumb, title, desc, when)
        say(f"   scheduled for {when:%a %d %b %I:%M %p}: https://youtu.be/{vid}")
    return out


if __name__ == "__main__":
    out = make(do_upload="--upload" in sys.argv)
    if out and os.name == "nt":
        os.startfile(out)  # noqa
