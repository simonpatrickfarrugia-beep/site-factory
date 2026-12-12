"""
Backyard Wild - background music for Shorts
===========================================
Runs on the ThinkStation, next to upload_clips.py in C:\\BackyardWild.

Lays one of Backyard Wild's own ambient tracks (made by make_music.py, in
C:\\BackyardWild\\music) quietly under a Short:
  - picks a track at random and starts at a random point in it, so Shorts don't all sound the same
  - fades the music in over 0.6 s and out over the last 1.5 s
  - if the clip has its own sound (camera mic), the birds stay on top and the music sits about 12 dB under them
  - if the clip is silent, the music plays alone at a calm level
  - evens out the loudness to -16 LUFS, the usual level for phone video

The tracks are original and owned by Backyard Wild, so there are no licences, no costs
and no Content ID claims on YouTube, TikTok or Instagram.

Switched off until MUSIC_ON is True (see "Switching it on" in README.md).

Try it on one Short without uploading anything:
    py -3.12 shorts_sound.py "C:\\BackyardWild\\shorts\\some clip short.mp4"
It writes "... with music.mp4" next to the original so you can listen first.
"""

import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

# ----------------------------------------------------------------------------
# Settings - safe to change
# ----------------------------------------------------------------------------
MUSIC_ON = False                                  # True = upload_clips.py adds music to every new Short
MUSIC_DIR = Path(r"C:\BackyardWild\music")
MUSIC_VOLUME_ALONE = 0.55                         # silent clip: music level before loudness evening
MUSIC_UNDER_BIRDS_DB = -12                        # clip with camera sound: music this far under it
TARGET_LUFS = -16
FADE_IN = 0.6
FADE_OUT = 1.5
# ----------------------------------------------------------------------------


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        found = shutil.which("ffmpeg")
        if not found:
            sys.exit("ffmpeg not found. Run:  py -3.12 -m pip install imageio-ffmpeg")
        return found


def probe(path):
    """(seconds, has_audio) read from ffmpeg's own report, so ffprobe isn't needed."""
    res = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)],
                         capture_output=True, text=True, errors="replace")
    info = res.stderr
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", info)
    seconds = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    return seconds, bool(re.search(r"Stream #\S+.*: Audio:", info))


def pick_track(rng=random):
    tracks = sorted(p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a"))
    return rng.choice(tracks) if tracks else None


def add_music(short_path, out_path=None, rng=random):
    """Mix a track under short_path. Returns the path written, or short_path unchanged
    if there is no music or anything fails (a Short is never lost over music)."""
    short_path = Path(short_path)
    track = pick_track(rng)
    if track is None:
        print(f"(no tracks in {MUSIC_DIR}, Short left as it is)")
        return short_path
    clip_secs, has_audio = probe(short_path)
    track_secs, _ = probe(track)
    if clip_secs <= 0:
        return short_path
    start = rng.uniform(0, max(0.0, track_secs - clip_secs - 2)) if track_secs > clip_secs + 2 else 0.0
    fade_out_at = max(0.0, clip_secs - FADE_OUT)

    music = (f"[1:a]atrim=start={start:.2f}:duration={clip_secs:.2f},asetpts=PTS-STARTPTS,"
             f"afade=t=in:d={FADE_IN},afade=t=out:st={fade_out_at:.2f}:d={FADE_OUT}")
    if has_audio:
        graph = (f"{music},volume={MUSIC_UNDER_BIRDS_DB}dB[m];"
                 f"[0:a]aresample=48000[c];[c][m]amix=inputs=2:duration=first:normalize=0,"
                 f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11[a]")
    else:
        graph = f"{music},volume={MUSIC_VOLUME_ALONE},loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11[a]"

    final = Path(out_path) if out_path else short_path
    tmp = final.with_name(final.stem + ".music-tmp.mp4")
    cmd = [ffmpeg_exe(), "-y", "-v", "error", "-i", str(short_path), "-i", str(track),
           "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
           "-shortest", "-movflags", "+faststart", str(tmp)]
    try:
        subprocess.run(cmd, check=True)
        tmp.replace(final)
    except Exception as e:
        tmp.unlink(missing_ok=True)
        print(f"(music not added: {e})")
        return short_path
    print(f"music: {track.name} from {start:.0f}s {'under camera sound' if has_audio else '(clip was silent)'}")
    return final


def maybe_add_music(short_path):
    """What upload_clips.py calls. Does nothing until MUSIC_ON is True."""
    return add_music(short_path) if MUSIC_ON else Path(short_path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    out = add_music(src, src.with_name(src.stem + " with music.mp4"))
    print(f"wrote {out}")
