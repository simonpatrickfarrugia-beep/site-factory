"""
Backyard Wild - switch on background music for Shorts (one-time setup)
=====================================================================
Run on the ThinkStation:
    cd C:\\BackyardWild
    curl -o setup_music.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/main/scripts/backyard-wild/setup_music.py
    py -3.12 setup_music.py

What it does:
  1. downloads shorts_sound.py into C:\\BackyardWild and switches it on
  2. keeps a copy of upload_clips.py as upload_clips.before-music.py, then adds the music step to it
  3. makes one sample Short with music and opens it, so you can hear it
  4. restarts the Shorts uploader so new Shorts get music

Undo: copy upload_clips.before-music.py back over upload_clips.py and restart the uploader.
"""

import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = Path(r"C:\BackyardWild")
RAW = "https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/main/scripts/backyard-wild/shorts_sound.py"
UPLOADER = BASE / "upload_clips.py"
BACKUP = BASE / "upload_clips.before-music.py"
HOOK = "    import shorts_sound\n    return shorts_sound.maybe_add_music(dst)\n"


def step(msg):
    print(f"\n>> {msg}", flush=True)


def fetch_sound_module():
    step("Downloading shorts_sound.py")
    text = urllib.request.urlopen(RAW, timeout=60).read().decode("utf-8")
    text, n = re.subn(r"^MUSIC_ON = False", "MUSIC_ON = True ", text, count=1, flags=re.M)
    if not n:
        sys.exit("Couldn't switch the music on in shorts_sound.py. Nothing else was changed.")
    (BASE / "shorts_sound.py").write_text(text, encoding="utf-8")
    print("   saved and switched on")


def patch_uploader(path=UPLOADER, backup=BACKUP):
    step("Adding the music step to upload_clips.py")
    if not path.exists():
        sys.exit(f"Can't find {path}. Nothing was changed there.")
    src = path.read_text(encoding="utf-8")
    if "shorts_sound" in src:
        print("   already has the music step")
        return True
    m = re.search(r"^def make_short\(.*?(?=^def |\Z)", src, flags=re.S | re.M)
    if not m or "    return dst\n" not in m.group(0):
        print("   couldn't find where make_short ends, so upload_clips.py was left as it is.")
        print("   Send Claude a screenshot of the make_short part of upload_clips.py.")
        return False
    body = m.group(0)
    i = body.rindex("    return dst\n")
    new_body = body[:i] + HOOK + body[i + len("    return dst\n"):]
    new = src[:m.start()] + new_body + src[m.end():]
    new = new.replace("small side garden. No added music.", "small side garden. Music: original, made for Backyard Wild.")
    if not backup.exists():
        shutil.copy2(path, backup)
        print(f"   copy of the old version kept as {backup.name}")
    path.write_text(new, encoding="utf-8")
    print("   done")
    return True


def sample():
    step("Making a sample Short with music")
    sys.path.insert(0, str(BASE))
    import shorts_sound
    tracks = [p for p in shorts_sound.MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")]
    print(f"   {len(tracks)} music tracks in {shorts_sound.MUSIC_DIR}")
    if not tracks:
        print("   No tracks found, so Shorts will go out without music. Tell Claude and it'll sort out the tracks.")
        return
    shorts = sorted((BASE / "shorts").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    shorts = [p for p in shorts if "with music" not in p.name and "music-tmp" not in p.name]
    if not shorts:
        print("   No Shorts on the PC yet to make a sample from (that's fine).")
        return
    out = shorts_sound.add_music(shorts[-1], shorts[-1].with_name(shorts[-1].stem + " with music.mp4"))
    if "with music" in out.name:
        print(f"   opening {out.name}")
        try:
            os.startfile(str(out))
        except Exception:
            print(f"   open it yourself: {out}")


def restart_uploader():
    step("Restarting the Shorts uploader")
    startup = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup"
    bats = [p for p in (BASE / "start-uploader.bat", startup / "start-uploader.bat") if p.exists()]
    if not bats:
        print("   Couldn't find start-uploader.bat. Restart the computer and the uploader picks up the change.")
        return
    input("   Close the uploader's black window first (the one that says 'uploader started').\n"
          "   Then press Enter here to start it again... ")
    subprocess.Popen(["cmd", "/c", "start", "", str(bats[0])], cwd=str(BASE))
    print("   started. New Shorts from now on get music.")


if __name__ == "__main__":
    fetch_sound_module()
    patched = patch_uploader()
    sample()
    if patched:
        restart_uploader()
    input("\nAll done. Press Enter to close.")
