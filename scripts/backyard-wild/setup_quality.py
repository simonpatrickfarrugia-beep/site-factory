"""Backyard Wild: better Shorts and a weekly review (setup).

Run on the ThinkStation:
    cd C:\\BackyardWild
    curl -o setup_quality.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/main/scripts/backyard-wild/setup_quality.py
    py -3.12 setup_quality.py

Without options it only shows you: it downloads the scripts, makes a review of the channel (read only, stays
on this PC) and makes 'improved' copies of the 3 newest Shorts with their new thumbnails, then opens them.
Nothing is uploaded, no Short on YouTube changes, and the uploader isn't touched.

    py -3.12 setup_quality.py --switch-on    (only once Simon has said yes)
adds the quality step to upload_clips.py (copy kept as upload_clips.before-quality.py), switches it on,
switches the Monday review and the monthly best-of Short on, sets thumbnails for Shorts already scheduled, and restarts the uploader.
Undo: py -3.12 setup_quality.py --switch-off
"""

import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

BRANCH = "main"
RAW = f"https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/{BRANCH}/scripts/backyard-wild/"
BASE = Path(os.environ.get("BW_BASE", r"C:\BackyardWild"))
UPLOADER = BASE / "upload_clips.py"
BACKUP = BASE / "upload_clips.before-quality.py"
MARK = "# --- Backyard Wild quality step (setup_quality.py) ---"
FILES = ["shorts_quality.py", "weekly_review.py", "best_of.py"]

WRAPPER = f'''
{MARK}
def _bw_quality(make):
    def wrapped(*args, **kwargs):
        out = make(*args, **kwargs)
        try:
            import shorts_quality
            return shorts_quality.maybe_improve(out)
        except Exception as e:
            print(f"(quality step skipped: {{e}})")
            return out
    return wrapped


def _bw_fix_text(fn):
    def wrapped(*args, **kwargs):
        out = fn(*args, **kwargs)
        try:
            import shorts_quality
            return shorts_quality.fix_any(out)
        except Exception:
            return out
    return wrapped


make_short = _bw_quality(make_short)
{{TEXT_HOOKS}}
# --- end of quality step ---
'''


def step(msg):
    print(f"\n== {msg}", flush=True)


def fetch():
    step("Downloading the scripts")
    for name in FILES:
        (BASE / name).write_bytes(urllib.request.urlopen(RAW + name, timeout=30).read())
        print(f"   {name}")


def text_functions(src):
    """The uploader's functions that write titles or descriptions."""
    names = re.findall(r"^def (\w*(?:title|text|description|caption)\w*)\(", src, flags=re.M | re.I)
    return [n for n in names if not n.startswith("_bw")]


def newest_shorts(n=3):
    found = [p for p in BASE.rglob("*.mp4")
             if "improved" not in p.stem and "compilations" not in p.parts and p.stat().st_size > 100_000]
    return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)[:n]


def preview():
    sys.path.insert(0, str(BASE))
    import shorts_quality as q
    import weekly_review as wr
    step("Making a review of the channel (read only, stays on this PC)")
    try:
        review, raws = wr.make_review()
        md = wr.write_local(review, raws)
        print(f"   saved: {md}")
    except SystemExit as e:
        print(f"   {e}")
    except Exception as e:
        print(f"   couldn't make the review: {e}")
    step("Making improved copies of the 3 newest Shorts")
    out_dir = BASE / "quality-preview"
    out_dir.mkdir(exist_ok=True)
    for p in newest_shorts():
        v, t, info = q.improve(p, out_dir / f"{p.stem} improved.mp4", out_dir / f"{p.stem} improved.jpg")
        cut = f"cut {info['cut']}s of empty start" if "cut" in info else "already starts on the bird"
        print(f"   {p.name}: {cut}, liveliness {info['score']}")
    src = UPLOADER.read_text(encoding="utf-8") if UPLOADER.exists() else ""
    hooks = text_functions(src)
    print(f"\n   Title wording fixes would go on: {', '.join(hooks) or 'no title function found'}")
    if os.name == "nt":
        os.startfile(out_dir)  # noqa


def set_flag(path, name, value):
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(rf"^{name} = (True|False) ", f"{name} = {value} ", text, count=1, flags=re.M)
    if n:
        path.write_text(new, encoding="utf-8")
    return bool(n)


def add_hook():
    src = UPLOADER.read_text(encoding="utf-8")
    if MARK in src:
        print("   quality step already in upload_clips.py")
        return True
    if not re.search(r"^def make_short\(", src, flags=re.M):
        print("   Couldn't find make_short in upload_clips.py, so it was left as it is. Send Claude a screenshot.")
        return False
    hooks = "\n".join(f"{n} = _bw_fix_text({n})" for n in text_functions(src))
    block = WRAPPER.replace("{TEXT_HOOKS}", hooks).lstrip("\n")
    m = re.search(r"^if __name__ == [\"']__main__[\"']\s*:", src, flags=re.M)
    new = src[:m.start()] + block + "\n\n" + src[m.start():] if m else src.rstrip("\n") + "\n\n" + block
    if not BACKUP.exists():
        shutil.copy2(UPLOADER, BACKUP)
    UPLOADER.write_text(new, encoding="utf-8")
    compile(new, str(UPLOADER), "exec")
    print("   added to upload_clips.py (copy kept as upload_clips.before-quality.py)")
    return True


def restart_uploader():
    try:
        sys.path.insert(0, str(BASE))
        import setup_music
        setup_music.restart_uploader()
    except Exception:
        print("   Restart the computer and the uploader picks up the change.")


def switch_on():
    step("Switching the quality step and the Monday review on")
    if not add_hook():
        return
    set_flag(BASE / "shorts_quality.py", "QUALITY_ON", True)
    set_flag(BASE / "best_of.py", "BESTOF_ON", True)
    subprocess.run([sys.executable, str(BASE / "weekly_review.py"), "--switch-on"], cwd=str(BASE))
    subprocess.Popen(["cmd", "/c", "start", "", "/min", sys.executable, str(BASE / "weekly_review.py"), "--watch"], cwd=str(BASE))
    sys.path.insert(0, str(BASE))
    import shorts_quality as q
    q.QUALITY_ON = True
    step("Setting thumbnails for Shorts already scheduled")
    try:
        print(f"   {q.set_thumbnails()} set")
    except Exception as e:
        print(f"   skipped: {e}")
    restart_uploader()


def switch_off():
    step("Switching it off")
    set_flag(BASE / "shorts_quality.py", "QUALITY_ON", False)
    set_flag(BASE / "best_of.py", "BESTOF_ON", False)
    subprocess.run([sys.executable, str(BASE / "weekly_review.py"), "--switch-off"], cwd=str(BASE))
    if BACKUP.exists():
        shutil.copy2(BACKUP, UPLOADER)
        print("   upload_clips.py put back as it was")
    restart_uploader()


if __name__ == "__main__":
    if "--switch-off" in sys.argv:
        switch_off()
    else:
        fetch()
        switch_on() if "--switch-on" in sys.argv else preview()
    input("\nAll done. Press Enter to close.")
