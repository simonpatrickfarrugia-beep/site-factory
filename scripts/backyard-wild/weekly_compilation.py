"""
Backyard Wild - weekly long video: "A Week at the Bird Bath"
=============================================================
Runs on the ThinkStation, next to upload_clips.py in C:\\BackyardWild.
It doesn't touch the Shorts uploader or move any clip.

Once a week it:
  1. looks at the bird clips the sorter kept (Need to upload, Uploaded, Compilation only)
  2. scores every clip from the past 7 days by how much is moving at the bath,
     and cuts the busiest 20 seconds out of each one
  3. puts the best of them in time order into a 10 to 15 minute video, with a
     small day-and-time caption on each visit and a soft fade between them
  4. lays Backyard Wild's own ambient tracks (C:\\BackyardWild\\music) under the whole video
  5. makes a thumbnail, a title, a description with chapters (one per day) and tags
  6. uploads it to YouTube, scheduled for Sunday 7pm, but only once UPLOAD_ON is True

If the week was quiet, it tops up with the best clips that haven't been in an earlier
weekly video, so each video still runs at least MIN_MINUTES. Chapters always show the
real day each visit was filmed.

Commands (in a Command Prompt, in C:\\BackyardWild):
    py -3.12 weekly_compilation.py              make this week's video now and open it (never uploads)
    py -3.12 weekly_compilation.py --switch-on  turn on weekly uploads and start it with the computer
    py -3.12 weekly_compilation.py --watch      what runs in the background: checks once an hour
    py -3.12 weekly_compilation.py --switch-off stop weekly uploads (videos are still made)

Everything it makes goes in C:\\BackyardWild\\compilations.
"""

import datetime as dt
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ----------------------------------------------------------------------------
# Settings - safe to change
# ----------------------------------------------------------------------------
UPLOAD_ON = False                         # True = --watch uploads each week's video to YouTube
BASE = Path(os.environ.get("BW_BASE", r"C:\BackyardWild"))
CLIP_FOLDERS = ["Need to upload", "Uploaded", "Compilation only"]   # inside BASE\untagged; bird clips only
MUSIC_DIR = BASE / "music"
OUT_DIR = BASE / "compilations"

TARGET_MINUTES = 12                       # aim for this long
MAX_MINUTES = 15
MIN_MINUTES = 8                           # 8+ minutes lets YouTube place ads part way through
SEGMENT_SECONDS = 20                      # longest piece taken from one clip
MIN_SEGMENT_SECONDS = 8
TOP_UP_DAYS = 60                          # how far back to look for unused clips in a quiet week

MAKE_DAY = 6                              # 6 = Sunday (Monday is 0)
MAKE_AFTER_HOUR = 16                      # make it after 4pm on that day
PUBLISH_HOUR = 19                         # goes public at 7pm that day
CATCH_UP_DAYS = 3                         # PC was off on Sunday? still make it up to 3 days later

MUSIC_LEVEL_UNDER_BIRDS_DB = -12          # if the camera has sound, the music sits this far under it
TARGET_LUFS = -16
FONT = Path(r"C:\Windows\Fonts\segoeuib.ttf")      # caption font (falls back to Arial)
# ----------------------------------------------------------------------------

STATE = OUT_DIR / "state.json"
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".flv", ".ts"}
AUDIO_EXT = {".mp3", ".wav", ".m4a"}
TITLE_NAME = "A Week at the Bird Bath"


def say(msg):
    print(f"{dt.datetime.now():%H:%M:%S}  {msg}", flush=True)


# ---------------------------------------------------------------- ffmpeg helpers
def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        found = shutil.which("ffmpeg")
        if not found:
            sys.exit("ffmpeg not found. Run:  py -3.12 -m pip install imageio-ffmpeg")
        return found


def run(args, **kw):
    return subprocess.run([ffmpeg_exe(), "-hide_banner", *map(str, args)],
                          capture_output=True, text=True, errors="replace", **kw)


def probe(path):
    """(seconds, has_audio, width, height) from ffmpeg's own report."""
    info = run(["-i", path]).stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", info)
    secs = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    v = re.search(r"Stream #\S+.*: Video: .*?(\d{2,5})x(\d{2,5})", info)
    w, h = (int(v.group(1)), int(v.group(2))) if v else (0, 0)
    return secs, bool(re.search(r"Stream #\S+.*: Audio:", info)), w, h


def motion_per_second(path):
    """How much changes between frames, second by second (2 looks a second, small and grey)."""
    res = run(["-i", path, "-an", "-vf",
               "fps=2,scale=160:-2,format=gray,tblend=all_mode=difference,signalstats,"
               "metadata=print:key=lavfi.signalstats.YAVG",
               "-f", "null", "-"])
    per = {}
    t = None
    for line in res.stderr.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            t = float(m.group(1))
            continue
        m = re.search(r"lavfi\.signalstats\.YAVG=([\d.]+)", line)
        if m and t is not None:
            sec = int(t)
            # cap single spikes (light changes, camera adjusting) so they can't win on their own
            per[sec] = per.get(sec, 0.0) + min(float(m.group(1)), 12.0)
    if not per:
        return []
    return [per.get(s, 0.0) for s in range(max(per) + 1)]


def best_window(series, length):
    """(start, score) of the busiest `length`-second stretch."""
    if not series:
        return 0, 0.0
    length = max(1, min(length, len(series)))
    best_s, best = 0, -1.0
    for s in range(0, len(series) - length + 1):
        total = sum(series[s:s + length])
        if total > best:
            best_s, best = s, total
    return best_s, best / length


def font_arg():
    for f in (FONT, Path(r"C:\Windows\Fonts\arialbd.ttf"), Path(r"C:\Windows\Fonts\arial.ttf"),
              Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if f.exists():
            return "fontfile='" + str(f).replace("\\", "/").replace(":", r"\:") + "':"
    return ""


def esc(text):
    return text.replace("\\", "\\\\").replace("'", "\u2019").replace(":", r"\:").replace("%", r"\%")


# ---------------------------------------------------------------- clips
def clip_time(p):
    """When the clip was filmed: from the file name if it has a date in it, else the file's own time."""
    m = re.search(r"(20\d\d)[-_]?(\d\d)[-_]?(\d\d)[ _T-]?(\d\d)[-_.]?(\d\d)[-_.]?(\d\d)", p.name)
    if m:
        try:
            return dt.datetime(*map(int, m.groups()))
        except ValueError:
            pass
    return dt.datetime.fromtimestamp(p.stat().st_mtime)


def find_clips():
    clips = []
    for name in CLIP_FOLDERS:
        folder = BASE / "untagged" / name
        if folder.is_dir():
            for p in folder.rglob("*"):
                if p.suffix.lower() in VIDEO_EXT and p.is_file():
                    clips.append((clip_time(p), p))
    clips.sort()
    return clips


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"episodes": [], "used": []}


def save_state(state):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")


def choose(clips, week_start, week_end, used):
    """Score clips and pick the best ones for one video. Returns [(time, path, start, dur, score)]."""
    def score_list(items):
        out = []
        for when, p in items:
            try:
                secs, *_ = probe(p)
                if secs < MIN_SEGMENT_SECONDS:
                    continue
                start, score = best_window(motion_per_second(p), SEGMENT_SECONDS)
                dur = min(SEGMENT_SECONDS, secs - start)
                if dur >= MIN_SEGMENT_SECONDS and score > 0:
                    out.append((when, p, float(start), float(dur), score))
            except Exception as e:
                say(f"  skipped {p.name} ({e})")
        return out

    this_week = [(w, p) for w, p in clips if week_start <= w < week_end]
    say(f"{len(this_week)} bird clips from this week, scoring them")
    picked = pick_best(score_list(this_week), TARGET_MINUTES * 60)
    total = sum(c[3] for c in picked)
    if total < MIN_MINUTES * 60:
        older = [(w, p) for w, p in clips
                 if week_start - dt.timedelta(days=TOP_UP_DAYS) <= w < week_start and p.name not in used]
        if older:
            say(f"quiet week ({total / 60:.1f} min), scoring {len(older)} older unused clips to top up")
            extra = pick_best(score_list(older), max(MIN_MINUTES * 60, TARGET_MINUTES * 60) - total)
            picked += extra
    picked.sort(key=lambda c: c[0])
    return picked


def pick_best(scored, seconds):
    """Best clips first, but no more than a third of the video from one day, so the week stays varied."""
    scored = sorted(scored, key=lambda c: c[4], reverse=True)
    days = {c[0].date() for c in scored}
    cap = seconds / 3 if len(days) >= 3 else seconds
    out, per_day, total = [], {}, 0.0
    for c in scored:
        if total >= seconds:
            break
        if total + c[3] > MAX_MINUTES * 60:
            continue
        d = c[0].date()
        if per_day.get(d, 0) + c[3] > cap:
            continue
        out.append(c)
        per_day[d] = per_day.get(d, 0) + c[3]
        total += c[3]
    if total < seconds:                  # not enough variety: fill from what's left, best first
        for c in scored:
            if c in out:
                continue
            if total >= seconds:
                break
            if total + c[3] > MAX_MINUTES * 60:
                continue
            out.append(c)
            total += c[3]
    return out


# ---------------------------------------------------------------- building the video
def nice_time(t):
    return f"{t:%a} {t.day} {t:%b} \u00b7 {t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"


def render_segment(i, item, work):
    when, path, start, dur, _ = item
    _, has_audio, w, h = probe(path)
    caption = esc(nice_time(when))
    fade = min(0.5, dur / 4)
    vf = (f"scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,"
          f"setsar=1,fps=30,format=yuv420p,"
          f"drawtext={font_arg()}text='{caption}':fontcolor=white@0.92:fontsize=34:"
          f"box=1:boxcolor=black@0.35:boxborderw=14:x=48:y=h-th-56,"
          f"fade=t=in:d={fade:.2f},fade=t=out:st={dur - fade:.2f}:d={fade:.2f}")
    out = work / f"seg{i:03d}.mp4"
    args = ["-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", path]
    if has_audio:
        af = f"aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d={fade:.2f},afade=t=out:st={dur - fade:.2f}:d={fade:.2f}"
        args += ["-vf", vf, "-af", af, "-map", "0:v:0", "-map", "0:a:0"]
    else:
        args += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=48000:cl=stereo",
                 "-vf", vf, "-map", "0:v:0", "-map", "1:a:0"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
             "-ar", "48000", "-shortest", out]
    res = run(args)
    if res.returncode != 0 or not out.exists():
        raise RuntimeError(res.stderr.strip().splitlines()[-1] if res.stderr.strip() else "ffmpeg failed")
    return out, has_audio


def music_bed(seconds, work, rng):
    tracks = sorted(p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in AUDIO_EXT)
    if not tracks:
        say(f"no music tracks in {MUSIC_DIR}, so the video has no music")
        return None
    order, total, xfade = [], 0.0, 4.0
    pool = []
    while total < seconds + 5:
        if not pool:
            pool = tracks[:]
            rng.shuffle(pool)
        t = pool.pop()
        secs, *_ = probe(t)
        if secs <= xfade * 2:
            continue
        order.append(t)
        total += secs - (xfade if len(order) > 1 else 0)
        if len(order) > 60:
            break
    inputs = []
    for t in order:
        inputs += ["-i", t]
    if len(order) == 1:
        graph = "[0:a]aresample=48000,aformat=channel_layouts=stereo[m0]"
        last = "m0"
    else:
        parts = [f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]" for i in range(len(order))]
        last = "a0"
        for i in range(1, len(order)):
            parts.append(f"[{last}][a{i}]acrossfade=d={xfade}[x{i}]")
            last = f"x{i}"
        graph = ";".join(parts)
    graph += f";[{last}]atrim=duration={seconds:.2f},afade=t=in:d=2,afade=t=out:st={max(0, seconds - 5):.2f}:d=5[out]"
    out = work / "music.wav"
    res = run(["-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]", out])
    if res.returncode != 0:
        say(f"music not added ({res.stderr.strip()[-200:]})")
        return None
    say("music: " + ", ".join(t.stem for t in order))
    return out


def build_video(picked, out_path, rng):
    work = Path(tempfile.mkdtemp(prefix="bw-week-"))
    try:
        segs, any_audio, kept = [], False, []
        for i, item in enumerate(picked):
            try:
                seg, has_audio = render_segment(i, item, work)
                segs.append(seg)
                kept.append(item)
                any_audio |= has_audio
                say(f"  {i + 1}/{len(picked)}  {item[1].name}")
            except Exception as e:
                say(f"  skipped {item[1].name} ({e})")
        if not segs:
            raise RuntimeError("no clips could be cut")
        listing = work / "list.txt"
        listing.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
        joined = work / "joined.mp4"
        res = run(["-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", joined])
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip()[-300:])
        seconds = probe(joined)[0]
        bed = music_bed(seconds, work, rng)
        if bed:
            if any_audio:
                graph = (f"[1:a]volume={MUSIC_LEVEL_UNDER_BIRDS_DB}dB[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,"
                         f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11[a]")
            else:
                graph = f"[1:a]loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11[a]"
            args = ["-y", "-v", "error", "-i", joined, "-i", bed, "-filter_complex", graph,
                    "-map", "0:v:0", "-map", "[a]"]
        else:
            args = ["-y", "-v", "error", "-i", joined, "-map", "0:v:0", "-map", "0:a:0"]
        tmp = out_path.with_name(out_path.stem + ".tmp.mp4")
        res = run([*args, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                   "-movflags", "+faststart", tmp])
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip()[-300:])
        tmp.replace(out_path)
        return kept, bool(bed)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def make_thumbnail(item, path):
    when, clip, start, dur, _ = item
    title = esc("A WEEK AT THE BIRD BATH")
    sub = esc("Melbourne backyard birds")
    f = font_arg()
    vf = (f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,eq=saturation=1.15:contrast=1.05,"
          f"drawbox=x=0:y=ih-190:w=iw:h=190:color=black@0.45:t=fill,"
          f"drawtext={f}text='{title}':fontcolor=white:fontsize=72:x=50:y=h-170,"
          f"drawtext={f}text='{sub}':fontcolor=white@0.9:fontsize=42:x=54:y=h-82")
    res = run(["-y", "-v", "error", "-ss", f"{start + dur / 2:.2f}", "-i", clip, "-frames:v", "1",
               "-vf", vf, "-q:v", "3", path])
    return path if res.returncode == 0 and path.exists() else None


def stamp(seconds):
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def write_text(kept, number, has_music):
    first, last = kept[0][0], kept[-1][0]
    span = (f"{first.day} {first:%b}" if first.date() == last.date()
            else f"{first.day} {first:%b} and {last.day} {last:%b} {last.year}")
    title = f"{TITLE_NAME} #{number} | Calm Melbourne Backyard Birds" + (" with Relaxing Music" if has_music else "")
    chapters, t, seen = [], 0.0, None
    for when, _, _, dur, _ in kept:
        if when.date() != seen:
            seen = when.date()
            chapters.append(f"{stamp(t)} {when:%A} {when.day} {when:%B}")
        t += dur
    lines = [
        f"The best visits to our bird bath in a small Melbourne side garden, filmed between {span}.",
        "Every visit was caught automatically by our motion camera. Nothing is staged.",
    ]
    if has_music:
        lines.append("Music: original, made for Backyard Wild.")
    lines.append("")
    if len(chapters) >= 3:
        lines += ["Chapters", *chapters, ""]
    lines += [
        "Watch the bird bath live, and new Shorts twice a day: https://www.youtube.com/@BackyardWildAU",
        "",
        "#birds #birdbath #australianbirds #melbourne #relaxing",
    ]
    tags = ["bird bath", "backyard birds", "australian birds", "melbourne birds", "bird watching",
            "relaxing birds", "bird bath camera", "birds for cats", "nature relaxation", "Backyard Wild"]
    return title[:100], "\n".join(lines), tags


# ---------------------------------------------------------------- weeks
def episode_day(now):
    """The Sunday this week's video belongs to (the last one whose make time has passed), or None."""
    d = now.date() - dt.timedelta(days=(now.weekday() - MAKE_DAY) % 7)
    make_at = dt.datetime.combine(d, dt.time(MAKE_AFTER_HOUR))
    if make_at > now:
        d -= dt.timedelta(days=7)
        make_at -= dt.timedelta(days=7)
    return d, make_at


def coming_sunday(now):
    return now.date() + dt.timedelta(days=(MAKE_DAY - now.weekday()) % 7)


def make_episode(now, state, rng, sunday=None):
    sunday = sunday or episode_day(now)[0]
    week_end = min(now, dt.datetime.combine(sunday + dt.timedelta(days=1), dt.time(0)))
    week_start = week_end - dt.timedelta(days=7)
    key = sunday.isoformat()
    number = len([e for e in state["episodes"] if e["week"] != key and e.get("videoId")]) + 1
    old = next((e for e in state["episodes"] if e["week"] == key), None)
    if old:                                  # remaking this week: its clips are free again
        state["used"] = sorted(set(state["used"]) - set(old["clips"]))
    say(f"making {TITLE_NAME} #{number} (week ending {sunday:%a} {sunday.day} {sunday:%b})")
    picked = choose(find_clips(), week_start, week_end, set(state["used"]))
    total = sum(c[3] for c in picked)
    if total < 3 * 60:
        say(f"only {total / 60:.1f} minutes of bird visits found, so no video this week")
        return None
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    video = OUT_DIR / f"Week at the Bird Bath {number} ({sunday.isoformat()}).mp4"
    kept, has_music = build_video(picked, video, rng)
    thumb = make_thumbnail(max(kept, key=lambda c: c[4]), video.with_suffix(".jpg"))
    title, desc, tags = write_text(kept, number, has_music)
    video.with_suffix(".txt").write_text(f"{title}\n\n{desc}\n\nTags: {', '.join(tags)}\n", encoding="utf-8")
    ep = {"week": key, "number": number, "file": video.name, "thumb": thumb.name if thumb else None,
          "minutes": round(probe(video)[0] / 60, 1), "title": title, "description": desc, "tags": tags,
          "clips": [c[1].name for c in kept], "made": dt.datetime.now().isoformat(timespec="seconds"),
          "videoId": None}
    state["episodes"] = [e for e in state["episodes"] if e["week"] != key] + [ep]
    state["used"] = sorted(set(state["used"]) | set(ep["clips"]))
    save_state(state)
    say(f"made {video.name}: {ep['minutes']} minutes, {len(kept)} visits")
    return ep


# ---------------------------------------------------------------- YouTube
def youtube():
    """Uses the YouTube sign-in the Shorts uploader already saved in C:\\BackyardWild (read only)."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    import pickle
    found = []
    for p in list(BASE.glob("*.json")) + list(BASE.glob("*.pickle")) + list(BASE.glob("*/*.json")):
        try:
            if p.suffix == ".pickle":
                creds = pickle.loads(p.read_bytes())
                if getattr(creds, "refresh_token", None):
                    found.append((p, creds))
            else:
                info = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(info, dict) and info.get("refresh_token"):
                    found.append((p, Credentials.from_authorized_user_info(info)))
        except Exception:
            continue
    if not found:
        raise RuntimeError("couldn't find the uploader's saved YouTube sign-in in C:\\BackyardWild")
    path, creds = sorted(found, key=lambda f: f[0].stat().st_mtime, reverse=True)[0]
    if not creds.valid:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def publish_time(sunday):
    at = dt.datetime.combine(sunday, dt.time(PUBLISH_HOUR)).astimezone()
    soonest = dt.datetime.now().astimezone() + dt.timedelta(minutes=20)
    return max(at, soonest)


def upload(ep, state):
    from googleapiclient.http import MediaFileUpload
    yt = youtube()
    video = OUT_DIR / ep["file"]
    when = publish_time(dt.date.fromisoformat(ep["week"]))
    body = {
        "snippet": {"title": ep["title"], "description": ep["description"], "tags": ep["tags"],
                    "categoryId": "15", "defaultLanguage": "en"},
        "status": {"privacyStatus": "private", "publishAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "selfDeclaredMadeForKids": False, "embeddable": True},
    }
    say(f"uploading {video.name}, set to go public {when:%a %d %b %I:%M %p}")
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=16 * 1024 * 1024, resumable=True))
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            say(f"  {int(status.progress() * 100)}%")
    vid = resp["id"]
    ep["videoId"] = vid
    ep["publishAt"] = when.isoformat(timespec="minutes")
    save_state(state)
    say(f"uploaded: https://youtu.be/{vid}")
    if ep.get("thumb"):
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(OUT_DIR / ep["thumb"]))).execute()
            say("thumbnail set")
        except Exception as e:
            say(f"thumbnail not set, YouTube's own frame is used ({str(e)[:120]})")
    return vid


# ---------------------------------------------------------------- switching on and off
def set_upload_flag(value):
    me = Path(__file__)
    text = me.read_text(encoding="utf-8")
    new, n = re.subn(r"^UPLOAD_ON = (True|False) ", f"UPLOAD_ON = {value} ", text, count=1, flags=re.M)
    if not n:
        sys.exit("Couldn't change UPLOAD_ON in this file. Nothing was changed.")
    me.write_text(new, encoding="utf-8")


def startup_bat():
    return Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup" / "start-weekly-video.bat"


def switch_on():
    set_upload_flag(True)
    bat = startup_bat()
    bat.write_text(f'@echo off\r\ntitle Backyard Wild weekly video\r\ncd /d "{BASE}"\r\n'
                   f'py -3.12 weekly_compilation.py --watch\r\n', encoding="utf-8")
    say("weekly uploads on, and it now starts with the computer")
    subprocess.Popen(["cmd", "/c", "start", "/min", "", str(bat)], cwd=str(BASE))
    say("started in a new window (minimised). You can close this one.")


def switch_off():
    set_upload_flag(False)
    startup_bat().unlink(missing_ok=True)
    say("weekly uploads off. Close the 'Backyard Wild weekly video' window to stop it now.")


def watch():
    global UPLOAD_ON
    say(f"weekly video watcher started (uploads {'on' if UPLOAD_ON else 'off'})")
    while True:
        try:
            now = dt.datetime.now()
            sunday, make_at = episode_day(now)
            state = load_state()
            ep = next((e for e in state["episodes"] if e["week"] == sunday.isoformat()), None)
            fresh = now - make_at <= dt.timedelta(days=CATCH_UP_DAYS)
            stale = ep and not ep.get("videoId") and ep["made"] < make_at.isoformat()
            if (ep is None or stale) and fresh:       # not made yet, or only a preview made before Sunday 4pm
                ep = make_episode(now, state, random.Random(), sunday)
            if ep and fresh and not ep.get("videoId"):
                UPLOAD_ON = "UPLOAD_ON = True " in Path(__file__).read_text(encoding="utf-8")
                if UPLOAD_ON:
                    upload(ep, state)
        except Exception as e:
            say(f"problem: {e}. Trying again in an hour.")
        time.sleep(3600)


def make_now():
    state = load_state()
    now = dt.datetime.now()
    ep = make_episode(now, state, random.Random(), coming_sunday(now))
    if not ep:
        return
    print(f"\nTitle: {ep['title']}\n\n{ep['description']}\n")
    print(f"Saved in {OUT_DIR}. Nothing was uploaded.")
    try:
        os.startfile(str(OUT_DIR / ep["file"]))
    except Exception:
        pass


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--watch":
        watch()
    elif arg == "--switch-on":
        switch_on()
    elif arg == "--switch-off":
        switch_off()
    elif arg in ("", "--make"):
        make_now()
    else:
        sys.exit(__doc__)
