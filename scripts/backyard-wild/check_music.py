"""
Backyard Wild - why don't the Shorts have music? (check, then fix)
=================================================================
Run on the ThinkStation:
    cd C:\\BackyardWild
    curl -o check_music.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/backyard-wild/music-check/scripts/backyard-wild/check_music.py
    py -3.12 check_music.py

It looks, in plain words, at:
  1. whether shorts_sound.py is there and switched on, and how many music tracks there are
  2. whether upload_clips.py actually calls the music step
  3. whether the uploader that's running now was started after that change
  4. how the newest Shorts on the PC sound (silent, camera sound only, or evened out with music)
Then, if it finds something it can fix, it asks before fixing it:
  - adds the music step to upload_clips.py in a way that doesn't depend on how make_short ends
    (old copy kept as upload_clips.before-music-fix.py)
  - switches shorts_sound.py on
  - restarts the uploader
Nothing is uploaded and no Short already on YouTube is changed.
"""

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(os.environ.get("BW_BASE", r"C:\BackyardWild"))
UPLOADER = BASE / "upload_clips.py"
SOUND = BASE / "shorts_sound.py"
BACKUP = BASE / "upload_clips.before-music-fix.py"
DONE_LIST = "music_done.txt"
MARK = "# --- Backyard Wild music step (check_music.py) ---"

WRAPPER = f'''
{MARK}
def _bw_with_music(make):
    from pathlib import Path as _P
    def wrapped(*args, **kwargs):
        out = make(*args, **kwargs)
        try:
            p = _P(out)
            if p.suffix.lower() != ".mp4" or not p.exists():
                return out
            done = _P(__file__).with_name("{DONE_LIST}")
            seen = set(done.read_text(encoding="utf-8").splitlines()) if done.exists() else set()
            if str(p) in seen:
                return out
            import shorts_sound
            before = p.stat().st_mtime_ns
            res = shorts_sound.maybe_add_music(p)
            if p.exists() and p.stat().st_mtime_ns != before:
                with open(done, "a", encoding="utf-8") as f:
                    f.write(str(p) + "\\n")
            return type(out)(res) if isinstance(out, str) else res
        except Exception as e:
            print(f"(music step skipped: {{e}})")
            return out
    return wrapped

make_short = _bw_with_music(make_short)
# --- end of music step ---
'''


def say(msg=""):
    print(msg, flush=True)


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return shutil.which("ffmpeg")


def loudness(path):
    """(has_audio, integrated LUFS or None)"""
    exe = ffmpeg()
    if not exe:
        return None, None
    info = subprocess.run([exe, "-hide_banner", "-i", str(path)], capture_output=True,
                          text=True, errors="replace").stderr
    if not re.search(r"Stream #\S+.*: Audio:", info):
        return False, None
    res = subprocess.run([exe, "-hide_banner", "-nostats", "-i", str(path), "-map", "0:a:0",
                          "-af", "ebur128", "-f", "null", "-"], capture_output=True,
                         text=True, errors="replace").stderr
    m = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", res)
    if not m or m[-1] == "-inf":
        return True, None
    return True, float(m[-1])


def hook_state(src):
    if MARK in src:
        return "wrapper"
    if "shorts_sound" in src:
        return "hook"
    return "missing"


def add_wrapper(path=UPLOADER, backup=BACKUP):
    """Puts the music step right after make_short is defined is not enough, because the
    main loop may start at the bottom of the file; so it goes just before the
    if __name__ == '__main__' block, or at the end if there is none."""
    src = path.read_text(encoding="utf-8")
    if hook_state(src) != "missing":
        return False
    if not re.search(r"^def make_short\(", src, flags=re.M):
        say("   Couldn't find make_short in upload_clips.py, so it was left as it is.")
        return False
    m = re.search(r"^if __name__ == [\"']__main__[\"']\s*:", src, flags=re.M)
    new = src[:m.start()] + WRAPPER.lstrip("\n") + "\n\n" + src[m.start():] if m else src.rstrip("\n") + "\n\n" + WRAPPER
    new = new.replace("small side garden. No added music.",
                      "small side garden. Music: original, made for Backyard Wild.")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new, encoding="utf-8")
    return True


def uploader_processes():
    """[(started, command line)] for running upload_clips.py, Windows only."""
    if os.name != "nt":
        return None
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*upload_clips*' } | "
          "ForEach-Object { $_.CreationDate.ToString('s') + '|' + $_.CommandLine }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                             text=True, timeout=60, errors="replace").stdout
    except Exception:
        return None
    rows = []
    for line in out.splitlines():
        if "|" in line and "Get-CimInstance" not in line:
            when, cmd = line.split("|", 1)
            try:
                rows.append((datetime.fromisoformat(when.strip()), cmd.strip()))
            except ValueError:
                pass
    return rows


def main():
    problems, fixes = [], []
    say("Backyard Wild music check\n")

    # 1. shorts_sound.py and the tracks
    music_on = False
    if not SOUND.exists():
        say("1. shorts_sound.py: MISSING from C:\\BackyardWild")
        problems.append("shorts_sound.py isn't there")
    else:
        music_on = bool(re.search(r"^MUSIC_ON = True", SOUND.read_text(encoding="utf-8"), flags=re.M))
        say(f"1. shorts_sound.py: there, music switched {'ON' if music_on else 'OFF'}")
        if not music_on:
            problems.append("the music step is switched off")
            fixes.append("switch")
    tracks = [p for p in (BASE / "music").glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")]
    say(f"   music tracks: {len(tracks)}")
    if not tracks:
        problems.append("there are no music tracks in C:\\BackyardWild\\music")

    # 2. upload_clips.py
    src = UPLOADER.read_text(encoding="utf-8") if UPLOADER.exists() else ""
    state = hook_state(src) if src else "no file"
    changed_at = datetime.fromtimestamp(UPLOADER.stat().st_mtime) if src else None
    say(f"2. upload_clips.py music step: {'YES' if state in ('hook', 'wrapper') else 'NO'}"
        + (f" (file last changed {changed_at:%a %d %b %H:%M})" if changed_at else ""))
    if state == "missing":
        problems.append("upload_clips.py never calls the music step")
        fixes.append("wrapper")

    # 3. running uploader
    procs = uploader_processes()
    if procs is None:
        say("3. running uploader: couldn't check")
    elif not procs:
        say("3. running uploader: NOT RUNNING")
        problems.append("the uploader isn't running")
        fixes.append("restart")
    else:
        started = min(p[0] for p in procs)
        say(f"3. running uploader: started {started:%a %d %b %H:%M}"
            + (f" ({len(procs)} copies running)" if len(procs) > 1 else ""))
        if len(procs) > 1:
            problems.append(f"{len(procs)} copies of the uploader are running, so an old one may be making Shorts")
            fixes.append("restart")
        if changed_at and started < changed_at:
            problems.append("the uploader was started before upload_clips.py was changed")
            fixes.append("restart")

    # 4. newest Shorts
    shorts = sorted((p for p in (BASE / "shorts").glob("*.mp4")
                     if "with music" not in p.name and "music-tmp" not in p.name),
                    key=lambda p: p.stat().st_mtime)[-6:]
    say("4. newest Shorts on this PC:")
    if not shorts:
        say("   none found in C:\\BackyardWild\\shorts")
    no_music_after_change = 0
    for p in reversed(shorts):
        has, lufs = loudness(p)
        if has is None:
            verdict = "couldn't check (no ffmpeg)"
        elif not has:
            verdict = "SILENT (no sound at all)"
        elif lufs is None:
            verdict = "SILENT (sound track is empty)"
        elif abs(lufs - (-16)) <= 1.5:
            verdict = f"music step ran ({lufs:.0f} LUFS)"
        else:
            verdict = f"camera sound only, no music step ({lufs:.0f} LUFS)"
        made = datetime.fromtimestamp(p.stat().st_mtime)
        say(f"   {made:%a %d %b %H:%M}  {verdict}  {p.name[:40]}")
        if state in ("hook", "wrapper") and changed_at and made > changed_at and "music step ran" not in verdict \
                and has is not None:
            no_music_after_change += 1

    if no_music_after_change and music_on and tracks and state in ("hook", "wrapper") and "restart" not in fixes:
        problems.append(f"{no_music_after_change} Short(s) made since the change have no music")
        say("5. trying the music step by hand on the newest Short (writes a test copy, then deletes it):")
        sys.path.insert(0, str(BASE))
        try:
            import shorts_sound
            test = shorts[-1].with_name(shorts[-1].stem + " music-test.mp4")
            out = shorts_sound.add_music(shorts[-1], test)
            say("   it WORKS by hand, so the uploader isn't reaching the music step"
                if Path(out) == test else "   it did NOT work (see the message just above)")
            test.unlink(missing_ok=True)
        except BaseException as e:
            say(f"   it failed: {e}")

    say()
    if not problems:
        say("Everything looks right. If the newest Shorts say 'music step ran' but you still")
        say("can't hear it, the music is too quiet under the camera sound. Tell Claude.")
        return
    say("Found: " + "; ".join(problems) + ".")
    fixes = list(dict.fromkeys(fixes))
    if not fixes:
        say("Tell Claude what this says (a photo of this window is perfect).")
        return
    if "wrapper" in fixes or "switch" in fixes:
        fixes.append("restart")
    try:
        input("\nPress Enter to fix it now, or close this window to leave everything as it is... ")
    except EOFError:
        return
    if "switch" in fixes:
        text = SOUND.read_text(encoding="utf-8")
        SOUND.write_text(re.sub(r"^MUSIC_ON = False", "MUSIC_ON = True ", text, count=1, flags=re.M),
                         encoding="utf-8")
        say(">> music switched on")
    if "wrapper" in fixes:
        say(">> music step added to upload_clips.py" if add_wrapper()
            else ">> couldn't add the music step; send Claude a photo of this window")
    if "restart" in fixes:
        sys.path.insert(0, str(BASE))
        if procs and len(procs) > 1:
            say(f">> There are {len(procs)} uploader windows open. Close ALL of them in the next step.")
        try:
            import setup_music
            setup_music.restart_uploader()
        except ImportError:
            say(">> Now restart the computer so the uploader starts with the change.")
    say("\nDone. The next Short it makes will have music.")


if __name__ == "__main__":
    try:
        main()
    finally:
        try:
            input("\nPress Enter to close.")
        except EOFError:
            pass
