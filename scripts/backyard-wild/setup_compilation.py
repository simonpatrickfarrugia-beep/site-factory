"""
Backyard Wild - weekly long video, one-step setup (makes a preview, uploads nothing)
===================================================================================
Run on the ThinkStation:
    cd C:\\BackyardWild
    curl -o setup_compilation.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/backyard-wild-weekly/scripts/backyard-wild/setup_compilation.py
    py -3.12 setup_compilation.py

What it does:
  1. downloads weekly_compilation.py into C:\\BackyardWild (weekly uploads stay off)
  2. checks it can find the bird clips, the music and the uploader's YouTube sign-in
  3. makes this week's long video now (about 10 to 15 minutes of work) and opens it
It doesn't change the Shorts uploader, move any clip or upload anything.
The video, its thumbnail and its title and description go in C:\\BackyardWild\\compilations.

Undo: delete weekly_compilation.py and the compilations folder.
"""

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

BRANCH = "backyard-wild-weekly"
BASE = Path(r"C:\BackyardWild")
RAW = f"https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/{BRANCH}/scripts/backyard-wild/weekly_compilation.py"


def step(msg):
    print(f"\n>> {msg}", flush=True)


def fetch():
    step("Downloading weekly_compilation.py")
    text = urllib.request.urlopen(RAW, timeout=60).read().decode("utf-8")
    if "UPLOAD_ON = False" not in text:
        sys.exit("The download looks wrong, so nothing was changed. Send Claude a screenshot.")
    (BASE / "weekly_compilation.py").write_text(text, encoding="utf-8")
    print("   saved (weekly uploads are off)")


def checks():
    step("Checking what it needs")
    sys.path.insert(0, str(BASE))
    import weekly_compilation as wc
    total = 0
    for name in wc.CLIP_FOLDERS:
        folder = BASE / "untagged" / name
        n = sum(1 for p in folder.rglob("*") if p.suffix.lower() in wc.VIDEO_EXT) if folder.is_dir() else 0
        total += n
        print(f"   {name}: {n} clips")
    if not total:
        print("   No bird clips found, so there's nothing to make a video from yet. Send Claude a screenshot.")
    tracks = [p for p in wc.MUSIC_DIR.glob("*") if p.suffix.lower() in wc.AUDIO_EXT]
    print(f"   music: {len(tracks)} tracks")
    try:
        wc.ffmpeg_exe()
        print("   video tools: ready")
    except SystemExit as e:
        print(f"   video tools: missing ({e})")
        return False
    try:
        import googleapiclient, google.oauth2.credentials  # noqa: F401
        signin = [p.name for p in list(BASE.glob("*.json")) + list(BASE.glob("*.pickle"))
                  if p.suffix == ".pickle" or "refresh_token" in p.read_text(encoding="utf-8", errors="ignore")]
        print("   YouTube sign-in: " + (f"found ({signin[0]})" if signin else "not found (only needed for uploading later)"))
    except ImportError:
        print("   YouTube tools: not found under Python 3.12 (only needed for uploading later)")
    return total > 0


if __name__ == "__main__":
    fetch()
    if checks():
        step("Making this week's video. This takes about 10 to 15 minutes, so leave this window open")
        subprocess.run([sys.executable, str(BASE / "weekly_compilation.py")], cwd=str(BASE))
        print("\nThe video should now be playing. Nothing was uploaded.")
        print("Tell Claude what you think of it.")
    input("\nPress Enter to close.")
