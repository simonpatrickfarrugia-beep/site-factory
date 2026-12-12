"""
Backyard Wild - stop good clips being retired after a week (one-time fix)
========================================================================
Run on the ThinkStation:
    cd C:\\BackyardWild
    curl -o fix_queue.py https://raw.githubusercontent.com/simonpatrickfarrugia-beep/site-factory/main/scripts/backyard-wild/fix_queue.py
    py -3.12 fix_queue.py

upload_clips.py moves any unpicked clip older than 7 days to "Compilation only". This keeps the best
two weeks of clips (28 at 2 Shorts a day) in "Need to upload" whatever their age, so clips aren't
retired just because the PC was off. A copy of the old file is kept as upload_clips.before-queue-fix.py.
"""

import re
import sys
from pathlib import Path

BASE = Path(r"C:\BackyardWild")
UPLOADER = BASE / "upload_clips.py"
BACKUP = BASE / "upload_clips.before-queue-fix.py"
OLD = re.compile(r"^([ \t]*)for _, clip, _, age_days in waiting:[ \t]*$", re.M)
NEW = r"\1for _, clip, _, age_days in waiting[2 * len(PUBLISH_TIMES) * 7:]:   # keep the best two weeks"


def patch(path=UPLOADER, backup=BACKUP):
    src = path.read_text(encoding="utf-8")
    if "keep the best two weeks" in src:
        print("Already fixed.")
        return True
    if len(OLD.findall(src)) != 1 or "PUBLISH_TIMES" not in src:
        print("Couldn't find the line to change, so upload_clips.py was left as it is.")
        print("Send Claude a screenshot of the end of upload_clips.py (the part about 'compilation pile').")
        return False
    if not backup.exists():
        backup.write_text(src, encoding="utf-8")
    path.write_text(OLD.sub(NEW, src), encoding="utf-8")
    print(f"Fixed. Old version kept as {backup.name}.")
    return True


if __name__ == "__main__":
    ok = patch()
    if ok and "--no-restart" not in sys.argv:
        sys.path.insert(0, str(BASE))
        try:
            import setup_music
            setup_music.restart_uploader()
        except ImportError:
            print("Now close the uploader window and restart the computer, or double-click start-uploader.bat.")
    input("\nPress Enter to close.")
