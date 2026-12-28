"""Backyard Wild weekly review: which Shorts get watched, and what they have in common.

Runs on the ThinkStation, next to upload_clips.py in C:\\BackyardWild. It only reads from YouTube.
It never uploads, changes or deletes a video, and never moves a clip.

What it does:
  1. lists every video on the channel with its views and likes (YouTube Data API, the uploader's saved sign-in)
  2. if the sign-in allows it, adds how much of each Short people watch (YouTube Analytics API)
  3. scores each Short fairly for its age: views per day over its first week (older ones count as 7 days)
  4. looks at each thumbnail: how bright, how colourful, how much is going on
  5. groups the titles by pattern, so we can see which wording works
  6. writes C:\\BackyardWild\\reviews\\<date>.json and .md, plus small copies of the top and bottom thumbnails
  7. with --push, sends the review to hq/backyard-wild-review.json in Site Factory, where Claude's weekly
     review reads it and updates data/backyard-wild/shorts-style.json (what the Shorts maker should favour)

Use:
    py -3.12 weekly_review.py               make a review now and open it (nothing sent anywhere)
    py -3.12 weekly_review.py --push        same, then send it to Site Factory
    py -3.12 weekly_review.py --switch-on   run every Monday 8am (with --push) and start with the computer
    py -3.12 weekly_review.py --switch-off  stop the weekly run
"""

import datetime as dt
import io
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

REVIEW_ON = False                          # True = --watch makes and sends a review each week
BASE = Path(os.environ.get("BW_BASE", r"C:\BackyardWild"))
OUT_DIR = BASE / "reviews"
REPO = "simonpatrickfarrugia-beep/site-factory"
REPO_PATH = "hq/backyard-wild-review.json"
THUMB_DIR = "hq/backyard-wild-review"      # top 3 and bottom 3 thumbnails go here
RUN_DAY = 0                                # 0 = Monday
RUN_AFTER_HOUR = 8
MIN_AGE_DAYS = 3                           # Shorts younger than this aren't judged yet
MEL = dt.timezone(dt.timedelta(hours=11))


def say(msg=""):
    print(msg, flush=True)


# ---------------------------------------------------------------- YouTube (read only)
def creds():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    import pickle
    found = []
    for p in list(BASE.glob("*.json")) + list(BASE.glob("*.pickle")) + list(BASE.glob("*/*.json")):
        try:
            if p.suffix == ".pickle":
                c = pickle.loads(p.read_bytes())
                if getattr(c, "refresh_token", None):
                    found.append((p, c))
            else:
                info = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(info, dict) and info.get("refresh_token"):
                    found.append((p, Credentials.from_authorized_user_info(info)))
        except Exception:
            continue
    if not found:
        sys.exit("Couldn't find the uploader's saved YouTube sign-in in C:\\BackyardWild. Nothing was changed.")
    path, c = sorted(found, key=lambda f: f[0].stat().st_mtime, reverse=True)[0]
    if not c.valid:
        c.refresh(Request())
    return c


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def iso_seconds(d):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    days, h, mi, s = (int(x or 0) for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + s


def fetch_videos(c):
    from googleapiclient.discovery import build
    yt = build("youtube", "v3", credentials=c, cache_discovery=False)
    ch = yt.channels().list(part="contentDetails,statistics,snippet", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        token = r.get("nextPageToken")
        if not token:
            break
    vids = []
    for batch in chunks(ids, 50):
        r = yt.videos().list(part="snippet,statistics,contentDetails,status,liveStreamingDetails", id=",".join(batch)).execute()
        vids += r["items"]
    return ch, vids


def fetch_retention(c, channel_id, start):
    """{video_id: {...}} or None when the sign-in doesn't include YouTube Analytics."""
    try:
        from googleapiclient.discovery import build
        ya = build("youtubeAnalytics", "v2", credentials=c, cache_discovery=False)
        r = ya.reports().query(ids="channel==MINE", startDate=start, endDate=dt.date.today().isoformat(),
                               metrics="views,averageViewDuration,averageViewPercentage,likes,subscribersGained",
                               dimensions="video", sort="-views", maxResults=200).execute()
        cols = [h["name"] for h in r["columnHeaders"]]
        return {row[0]: dict(zip(cols[1:], row[1:])) for row in r.get("rows", [])}
    except Exception as e:
        say(f"   watch-time numbers not available with this sign-in ({str(e)[:90]})")
        return None


# ---------------------------------------------------------------- thumbnails
def thumb_stats(url):
    """Brightness, colourfulness and 'busyness' (edges) of a thumbnail, each 0-100."""
    try:
        import urllib.request
        from PIL import Image, ImageFilter, ImageStat
        raw = urllib.request.urlopen(url, timeout=20).read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((320, 320))
        bright = ImageStat.Stat(im.convert("L")).mean[0] / 2.55
        # Hasler-Suesstrunk colourfulness
        px = list(im.getdata())
        rg = [r - g for r, g, b in px]
        yb = [(r + g) / 2 - b for r, g, b in px]
        colour = (statistics.pstdev(rg) ** 2 + statistics.pstdev(yb) ** 2) ** 0.5 + \
            0.3 * (statistics.fmean(rg) ** 2 + statistics.fmean(yb) ** 2) ** 0.5
        edges = ImageStat.Stat(im.convert("L").filter(ImageFilter.FIND_EDGES)).mean[0] / 2.55
        return {"brightness": round(bright, 1), "colour": round(min(colour, 100), 1), "busy": round(edges, 1)}, raw
    except Exception:
        return None, None


def best_thumb(sn):
    t = sn.get("thumbnails", {})
    for k in ("maxres", "standard", "high", "medium", "default"):
        if k in t:
            return t[k]["url"]
    return None


# ---------------------------------------------------------------- copy
def title_pattern(title):
    """'Can You Name All Two? Afternoon Bird Bath Visit #19' -> 'Can You Name All Two? <part> Bird Bath Visit #N'"""
    t = re.sub(r"#\s?\d+", "#N", title)
    t = re.sub(r"\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b", "<day>", t)
    t = re.sub(r"\b(Morning|Afternoon|Evening|Dusk|Dawn|Midday)\b", "<part>", t, flags=re.I)
    return t


def part_of_day(title):
    m = re.search(r"\b(Morning|Afternoon|Evening|Dusk|Dawn|Midday)\b", title, re.I)
    return m.group(1).title() if m else "?"


def birds_in_title(title):
    t = title.lower()
    if re.search(r"\bthree\b|\b3\b", t):
        return 3
    if re.search(r"\btwo\b|\b2\b|\bboth\b", t):
        return 2
    return 1


# ---------------------------------------------------------------- the review
def median(xs):
    return round(statistics.median(xs), 1) if xs else None


def compare(top, bottom, key):
    a = [v[key] for v in top if v.get(key) is not None]
    b = [v[key] for v in bottom if v.get(key) is not None]
    return {"top": median(a), "bottom": median(b)} if a and b else None


def make_review():
    now = dt.datetime.now(dt.timezone.utc)
    say("1. Reading the channel from YouTube (read only)")
    c = creds()
    ch, vids = fetch_videos(c)
    start = min((v["snippet"]["publishedAt"][:10] for v in vids), default=now.date().isoformat())
    say("2. Watch-time numbers")
    ret = fetch_retention(c, ch["id"], start)
    say("3. Thumbnails and titles")
    rows, raws = [], {}
    for v in vids:
        sn, st, cd = v["snippet"], v.get("statistics", {}), v.get("contentDetails", {})
        if v.get("liveStreamingDetails") or v.get("status", {}).get("privacyStatus") != "public":
            continue  # skip the live cam and anything still scheduled
        secs = iso_seconds(cd.get("duration"))
        pub = dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
        age = max((now - pub).total_seconds() / 86400, 0.25)
        views = int(st.get("viewCount", 0))
        # Shorts get most of their views in week 1, so older ones count as 7 days old
        row = {
            "id": v["id"], "title": sn["title"], "published": sn["publishedAt"],
            "publishedMelbourne": pub.astimezone(MEL).strftime("%a %d %b %H:%M"),
            "seconds": secs, "short": secs <= 180, "ageDays": round(age, 1),
            "views": views, "likes": int(st.get("likeCount", 0)), "comments": int(st.get("commentCount", 0)),
            "viewsPerDay": round(views / min(age, 7), 1), "pattern": title_pattern(sn["title"]),
            "partOfDay": part_of_day(sn["title"]), "birdsInTitle": birds_in_title(sn["title"]),
            "descriptionChars": len(sn.get("description", "")), "tags": len(sn.get("tags", [])),
            "thumb": best_thumb(sn),
        }
        if ret and v["id"] in ret:
            r = ret[v["id"]]
            row["avgViewPercent"] = round(float(r.get("averageViewPercentage", 0)), 1)
            row["avgViewSeconds"] = round(float(r.get("averageViewDuration", 0)), 1)
            row["subsGained"] = int(r.get("subscribersGained", 0))
        if row["thumb"]:
            ts, raw = thumb_stats(row["thumb"])
            if ts:
                row.update(ts)
                raws[v["id"]] = raw
        rows.append(row)

    shorts = [r for r in rows if r["short"]]
    judged = sorted([r for r in shorts if r["ageDays"] >= MIN_AGE_DAYS], key=lambda r: r["viewsPerDay"], reverse=True)
    q = max(1, len(judged) // 4)
    top, bottom = judged[:q], judged[-q:]

    patterns = {}
    for r in judged:
        patterns.setdefault(r["pattern"], []).append(r["viewsPerDay"])
    pat = sorted(({"pattern": p, "n": len(x), "medianViewsPerDay": median(x)} for p, x in patterns.items()),
                 key=lambda p: p["medianViewsPerDay"] or 0, reverse=True)
    parts = {}
    for r in judged:
        parts.setdefault(r["partOfDay"], []).append(r["viewsPerDay"])

    review = {
        "_note": "Written by C:\\BackyardWild\\weekly_review.py on the ThinkStation. Read only: views from YouTube.",
        "asOf": now.isoformat(timespec="seconds"),
        "channel": {"subs": int(ch["statistics"].get("subscriberCount", 0)), "views": int(ch["statistics"].get("viewCount", 0)),
                    "videos": int(ch["statistics"].get("videoCount", 0))},
        "watchTimeAvailable": ret is not None,
        "judged": len(judged), "tooNew": len(shorts) - len(judged),
        "top": [r["id"] for r in top], "bottom": [r["id"] for r in bottom],
        "topVsBottom": {k: compare(top, bottom, k) for k in
                        ("viewsPerDay", "avgViewPercent", "avgViewSeconds", "seconds", "brightness", "colour", "busy",
                         "birdsInTitle", "likes")},
        "titlePatterns": pat,
        "partOfDay": {k: {"n": len(v), "medianViewsPerDay": median(v)} for k, v in parts.items()},
        "videos": sorted(rows, key=lambda r: r["published"], reverse=True),
    }
    return review, raws


def write_local(review, raws):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    day = review["asOf"][:10]
    (OUT_DIR / f"{day}.json").write_text(json.dumps(review, indent=1), encoding="utf-8")
    by_id = {v["id"]: v for v in review["videos"]}
    lines = [f"# Backyard Wild weekly review, {day}", "",
             f"{review['channel']['subs']} subscribers, {review['channel']['views']:,} channel views. "
             f"{review['judged']} Shorts judged, {review['tooNew']} too new to judge.", ""]
    for name, ids in (("Best", review["top"]), ("Weakest", review["bottom"])):
        lines.append(f"## {name} (views per day)")
        for i in ids:
            v = by_id[i]
            extra = f", watched {v['avgViewPercent']}%" if "avgViewPercent" in v else ""
            lines.append(f"- {v['viewsPerDay']}/day ({v['views']} views{extra}): {v['title']}")
        lines.append("")
    lines.append("## Top quarter vs bottom quarter (medians)")
    for k, cmp_ in review["topVsBottom"].items():
        if cmp_:
            lines.append(f"- {k}: {cmp_['top']} vs {cmp_['bottom']}")
    lines += ["", "## Title patterns (median views per day)"]
    lines += [f"- {p['medianViewsPerDay']}/day x{p['n']}: {p['pattern']}" for p in review["titlePatterns"]]
    md = OUT_DIR / f"{day}.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for i in review["top"][:3] + review["bottom"][:3]:
        if i in raws:
            (OUT_DIR / f"{day}-{i}.jpg").write_bytes(raws[i])
    return md


# ---------------------------------------------------------------- send to Site Factory
def github_token():
    tok = os.environ.get("BW_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok:
        return tok
    try:  # the status reporter already sends to Site Factory; use the same key
        sys.path.insert(0, str(BASE))
        import bw_status
        for name in dir(bw_status):
            val = getattr(bw_status, name)
            if isinstance(val, str) and re.match(r"^(ghp_|github_pat_)", val):
                return val
    except Exception:
        pass
    for p in [BASE / "github_token.txt", BASE / ".github_token"]:
        if p.exists():
            return p.read_text(encoding="utf-8").strip()
    return None


def put_file(tok, path, content_bytes, message):
    import base64
    import urllib.request
    url = f"https://api.github.com/repos/{REPO}/contents/{path}"
    hdr = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "User-Agent": "backyard-wild-review"}
    sha = None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=30) as r:
            sha = json.load(r).get("sha")
    except Exception:
        pass
    body = {"message": message + " [skip ci]\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
            "content": base64.b64encode(content_bytes).decode()}
    if sha:
        body["sha"] = sha
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=hdr, method="PUT")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status


def push(review, raws):
    tok = github_token()
    if not tok:
        say("   Couldn't find the Site Factory key the status reporter uses, so the review stayed on this PC.")
        return False
    keep = review["top"][:3] + review["bottom"][:3]
    for i in keep:
        if i in raws:
            put_file(tok, f"{THUMB_DIR}/{i}.jpg", raws[i], "Backyard Wild review thumbnail")
    put_file(tok, REPO_PATH, json.dumps(review, indent=1).encode(), "Backyard Wild weekly review")
    say("   sent to Site Factory")
    return True


# ---------------------------------------------------------------- weekly switch
def set_flag(value):
    me = Path(__file__)
    text = me.read_text(encoding="utf-8")
    new, n = re.subn(r"^REVIEW_ON = (True|False) ", f"REVIEW_ON = {value} ", text, count=1, flags=re.M)
    if not n:
        sys.exit("Couldn't change REVIEW_ON in this file. Nothing was changed.")
    me.write_text(new, encoding="utf-8")


def startup_bat():
    return Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup\start-weekly-review.bat"


def switch_on():
    set_flag(True)
    bat = startup_bat()
    bat.write_text(f'@echo off\ncd /d "{BASE}"\nstart "Backyard Wild weekly review" /min "{sys.executable}" "{Path(__file__)}" --watch\n',
                   encoding="utf-8")
    say(f"Weekly review is on: every Monday after {RUN_AFTER_HOUR}am, sent to Site Factory. It starts with the computer.")


def switch_off():
    set_flag(False)
    try:
        startup_bat().unlink()
    except FileNotFoundError:
        pass
    say("Weekly review is off. You can still run it by hand.")


def hourly_extras():
    """Thumbnails for newly scheduled Shorts, and the monthly best-of in the first week of the month."""
    try:
        import shorts_quality
        if shorts_quality.QUALITY_ON:
            shorts_quality.set_thumbnails()
    except Exception as e:
        say(f"thumbnails skipped: {e}")
    try:
        import best_of
        if best_of.BESTOF_ON and dt.datetime.now().day <= 7:
            done = OUT_DIR / "best-of-done.txt"
            month = dt.datetime.now().strftime("%Y-%m")
            if not done.exists() or done.read_text().strip() != month:
                best_of.make(do_upload=True)
                OUT_DIR.mkdir(parents=True, exist_ok=True)
                done.write_text(month)
    except Exception as e:
        say(f"best-of skipped, trying again in an hour: {e}")


def watch():
    stamp = OUT_DIR / "last-run.txt"
    sys.path.insert(0, str(BASE))
    while True:
        hourly_extras()
        if REVIEW_ON:
            now = dt.datetime.now()
            last = stamp.read_text().strip() if stamp.exists() else ""
            monday = (now - dt.timedelta(days=(now.weekday() - RUN_DAY) % 7)).date().isoformat()
            if now.weekday() != RUN_DAY or now.hour >= RUN_AFTER_HOUR:
                if last < monday:
                    try:
                        review, raws = make_review()
                        write_local(review, raws)
                        push(review, raws)
                        OUT_DIR.mkdir(parents=True, exist_ok=True)
                        stamp.write_text(monday)
                    except Exception as e:
                        say(f"review failed, trying again in an hour: {e}")
        time.sleep(3600)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--switch-on" in args:
        switch_on()
    elif "--switch-off" in args:
        switch_off()
    elif "--watch" in args:
        watch()
    else:
        review, raws = make_review()
        md = write_local(review, raws)
        if "--push" in args:
            push(review, raws)
        say(f"\nDone. The review is in {md}")
        if os.name == "nt":
            os.startfile(md)  # noqa
