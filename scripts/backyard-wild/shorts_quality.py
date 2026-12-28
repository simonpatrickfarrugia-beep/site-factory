"""Backyard Wild Shorts quality step: open on the bird, pick a good thumbnail, fix clumsy titles.

Runs on the ThinkStation, next to upload_clips.py in C:\\BackyardWild. Does nothing to the uploader until
QUALITY_ON is True (setup_quality.py --switch-on sets it and adds the hook).

For every new Short the uploader makes, it:
  1. finds where the bird action starts and cuts the dead lead-in, so the first second shows the bird
     (the Shorts feed decides in that second whether people keep watching). Never leaves less than MIN_SECONDS.
  2. saves the best frame (most going on, bird biggest) as <short>.jpg, a little brighter and more colourful,
     ready to use as the thumbnail
  3. gives the clip a liveliness score and writes it to quality_log.csv, so the weekly review can learn
     which scores get watched
And for the titles the uploader writes, it fixes wording like "Can You Name All Two?" -> "Can You Name Both?".

set_thumbnails() (run by setup_quality.py --thumbnails, and hourly once switched on) sets those .jpg files
as the YouTube thumbnail for Shorts that are still scheduled, where YouTube allows custom thumbnails.

Try it on one Short (changes nothing, writes '<name> improved.mp4' and '<name> improved.jpg' next to it):
    py -3.12 shorts_quality.py "C:\\BackyardWild\\shorts\\<any Short>.mp4"
"""

import csv
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

QUALITY_ON = False                        # True = upload_clips.py runs this on every new Short
BASE = Path(os.environ.get("BW_BASE", r"C:\BackyardWild"))
LOG = BASE / "quality_log.csv"
STYLE_URL = "https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/main/data/backyard-wild/shorts-style.json"
MIN_SECONDS = 8                           # never cut a Short shorter than this
LEAD_IN = 0.4                             # keep this much before the action starts
ACTION_SHARE = 0.45                       # action starts at the first moment with 45% of the clip's peak movement
TRIM_IF_LATER_THAN = 1.2                  # only cut when the action starts later than this many seconds


def say(msg=""):
    print(msg, flush=True)


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        found = shutil.which("ffmpeg")
        if not found:
            raise RuntimeError("ffmpeg not found. Run:  py -3.12 -m pip install imageio-ffmpeg")
        return found


def run(args):
    return subprocess.run([ffmpeg_exe(), "-hide_banner", *map(str, args)], capture_output=True, text=True, errors="replace")


def duration(path):
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", run(["-i", path]).stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def motion(path, fps=4):
    """[(time, movement)] a few times a second: how much the picture changes, small and grey."""
    res = run(["-i", path, "-an", "-vf",
               f"fps={fps},scale=180:-2,format=gray,tblend=all_mode=difference,signalstats,"
               "metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"])
    out, t = [], None
    for line in res.stderr.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
            continue
        m = re.search(r"lavfi\.signalstats\.YAVG=([\d.]+)", line)
        if m and t is not None:
            out.append((t, min(float(m.group(1)), 15.0)))  # cap light flicker / camera adjusting
    return out


def analyse(path):
    series = motion(path)
    secs = duration(path)
    if not series:
        return {"seconds": secs, "start": 0.0, "best": min(1.0, secs / 2), "score": 0.0}
    vals = [v for _, v in series]
    peak = max(vals)
    start = next((t for t, v in series if v >= peak * ACTION_SHARE), 0.0)
    # best thumbnail moment: busiest half-second, then 0.25 s later (the bird has landed, less blur)
    best_i = max(range(len(vals)), key=lambda i: vals[i] + (vals[i + 1] if i + 1 < len(vals) else 0))
    best = min(series[best_i][0] + 0.25, max(secs - 0.1, 0))
    busy = sorted(vals, reverse=True)[:max(1, len(vals) // 3)]
    score = round(sum(busy) / len(busy), 2)  # liveliness: average of the busiest third
    return {"seconds": round(secs, 2), "start": round(start, 2), "best": round(best, 2), "score": score}


def save_thumb(src, at, dst):
    res = run(["-y", "-ss", f"{at:.2f}", "-i", src, "-frames:v", "1",
               "-vf", "eq=brightness=0.03:contrast=1.06:saturation=1.18,unsharp=5:5:0.6", "-q:v", "2", dst])
    return Path(dst).exists() and res.returncode == 0


def trim(src, start, dst):
    res = run(["-y", "-ss", f"{start:.2f}", "-i", src, "-map", "0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
               "-af", "afade=t=in:d=0.3", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", dst])
    return Path(dst).exists() and res.returncode == 0 and duration(dst) > 1


def improve(path, out_video=None, out_thumb=None):
    """Returns (video path, thumbnail path or None, info). Writes over the Short only when out_video is None."""
    path = Path(path)
    info = analyse(path)
    target = Path(out_video) if out_video else path
    cut = info["start"] - LEAD_IN
    if info["start"] > TRIM_IF_LATER_THAN and info["seconds"] - cut >= MIN_SECONDS:
        tmp = path.with_name(path.stem + ".trim.mp4")
        if trim(path, cut, tmp):
            os.replace(tmp, target)
            info["cut"] = round(cut, 2)
            info["best"] = max(round(info["best"] - cut, 2), 0)
        elif tmp.exists():
            tmp.unlink()
    elif out_video:
        shutil.copy2(path, target)
    thumb = Path(out_thumb) if out_thumb else target.with_suffix(".jpg")
    if not save_thumb(target, info["best"], thumb):
        thumb = None
    return target, thumb, info


def log(path, info):
    new = not LOG.exists()
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["made", "file", "seconds", "cut", "score"])
        w.writerow([dt.datetime.now().isoformat(timespec="seconds"), Path(path).name, info["seconds"],
                    info.get("cut", 0), info["score"]])


def maybe_improve(path):
    """What upload_clips.py calls after making a Short. Does nothing until QUALITY_ON is True."""
    if not QUALITY_ON:
        return path
    try:
        out, thumb, info = improve(path)
        log(out, info)
        say(f"   quality: opens at {info.get('cut', 0)}s cut, liveliness {info['score']}, thumbnail {'saved' if thumb else 'not saved'}")
        return type(path)(out) if isinstance(path, str) else out
    except Exception as e:
        say(f"   (quality step skipped: {e})")
        return path


# ---------------------------------------------------------------- titles and descriptions
FIXES = [
    (r"\bCan You Name All Two\?", "Can You Name Both?"),
    (r"\bAll Two\b", "Both"),
]


def style():
    """Learned settings from the weekly review (data/backyard-wild/shorts-style.json), cached for a day."""
    cache = BASE / "shorts-style.json"
    try:
        if not cache.exists() or (dt.datetime.now().timestamp() - cache.stat().st_mtime) > 86400:
            import urllib.request
            cache.write_bytes(urllib.request.urlopen(STYLE_URL, timeout=15).read())
        return json.loads(cache.read_text(encoding="utf-8"))
    except Exception:
        return {}


def fix_text(text):
    if not isinstance(text, str):
        return text
    for pat, rep in FIXES + [(f["find"], f["replace"]) for f in style().get("titleFixes", []) if "find" in f]:
        text = re.sub(pat, rep, text)
    return text


def fix_any(out):
    if not QUALITY_ON:
        return out
    if isinstance(out, str):
        return fix_text(out)
    if isinstance(out, (tuple, list)):
        return type(out)(fix_text(x) for x in out)
    if isinstance(out, dict):
        return {k: fix_text(v) if k in ("title", "description") else v for k, v in out.items()}
    return out


# ---------------------------------------------------------------- thumbnails on YouTube
def remember(video_id, path):
    """Keeps which Short file became which YouTube video (best_of.py uses it)."""
    p = BASE / "shorts_map.json"
    m = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    m[video_id] = str(path)
    p.write_text(json.dumps(m, indent=1), encoding="utf-8")


def set_thumbnails(dry=False):
    """Sets <short>.jpg as the thumbnail of Shorts still scheduled on YouTube. Matches each one to the Short file
    made within 20 minutes before it was uploaded. Skips any that already have a custom thumbnail."""
    sys.path.insert(0, str(BASE))
    import weekly_review as wr
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    yt = build("youtube", "v3", credentials=wr.creds(), cache_discovery=False)
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=25).execute()["items"]
    ids = [i["contentDetails"]["videoId"] for i in items]
    vids = yt.videos().list(part="snippet,status", id=",".join(ids)).execute()["items"]
    thumbs = [p for p in BASE.rglob("*.jpg") if p.with_suffix(".mp4").exists() and "improved" not in p.stem]
    done_p = BASE / "thumbs_done.txt"
    done = set(done_p.read_text().split()) if done_p.exists() else set()
    n = 0
    for v in vids:
        if v["status"].get("privacyStatus") != "private" or not v["status"].get("publishAt") or v["id"] in done:
            continue
        up = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00")).timestamp()
        near = [p for p in thumbs if 0 <= up - p.with_suffix(".mp4").stat().st_mtime <= 1200]
        if len(near) != 1:
            continue
        say(f"   {v['snippet']['title']}: thumbnail {near[0].name}")
        if dry:
            continue
        remember(v["id"], near[0].with_suffix(".mp4"))
        try:
            yt.thumbnails().set(videoId=v["id"], media_body=MediaFileUpload(str(near[0]))).execute()
            done.add(v["id"])
            n += 1
        except Exception as e:
            say(f"   YouTube didn't take it ({str(e)[:120]}). Custom thumbnails need a phone-verified channel.")
            break
    done_p.write_text("\n".join(sorted(done)))
    return n


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    out, thumb, info = improve(src, src.with_name(src.stem + " improved.mp4"), src.with_name(src.stem + " improved.jpg"))
    say(f"Action starts at {info['start']}s; {'cut ' + str(info['cut']) + 's off the start' if 'cut' in info else 'nothing cut'}.")
    say(f"Liveliness {info['score']}. Thumbnail: {thumb or 'not made'}. Video: {out}")
