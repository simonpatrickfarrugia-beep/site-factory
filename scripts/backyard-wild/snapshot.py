"""Backyard Wild line for the morning report.

Reads hq/backyard-wild.json (pushed from the ThinkStation every ~2 h by bw_status.py), keeps one snapshot per
Melbourne day in hq/backyard-wild-history.json (so we can show day-on-day and 28-day changes), and prints:
  line 1: the report line
  line 2: an alert, or nothing
Usage: python3 scripts/backyard-wild/snapshot.py [--dry]   (--dry prints without writing history)
Targets live on the backyard-wild node in hq/portfolio.json (`youtube90`)."""
import json, sys
from datetime import datetime, timedelta, timezone

MEL = timezone(timedelta(hours=11))  # AEDT; close enough for a daily key year-round
STALE_HOURS = 2.5  # the PC pushes every ~2 h

def rd(p, d):
    try:
        return json.load(open(p))
    except Exception:
        return d

now = datetime.now(timezone.utc)
s = rd('hq/backyard-wild.json', {})
hist_p = 'hq/backyard-wild-history.json'
hist = rd(hist_p, {'_note': 'One snapshot per Melbourne day, written by scripts/backyard-wild/snapshot.py (morning report).', 'days': []})
node = next((n for n in rd('hq/portfolio.json', {}).get('nodes', []) if n.get('id') == 'backyard-wild'), {})
tgt = node.get('youtube90') or {}

if not s:
    print('🐦 Backyard Wild: no status from the PC yet')
    sys.exit(0)

today = now.astimezone(MEL).date().isoformat()
snap = {k: s.get(k) for k in ('subs', 'views', 'birds7', 'shortsPublished', 'shortsScheduled', 'live')}
snap['date'] = today
days = [d for d in hist.get('days', []) if d.get('date') != today]
prev = days[-1] if days else None
days.append(snap)
hist['days'] = days[-400:]

def ago(n):
    """Snapshot from n days ago (or the oldest one we have, if newer)."""
    cut = (now.astimezone(MEL).date() - timedelta(days=n)).isoformat()
    older = [d for d in days if d['date'] <= cut]
    return older[-1] if older else (days[0] if days else None)

def delta(k, base):
    if not base or base.get(k) is None or s.get(k) is None:
        return ''
    d = s[k] - base[k]
    return f' ({"+" if d >= 0 else ""}{d:,})'

subs, views = s.get('subs') or 0, s.get('views') or 0
base28 = ago(28)
views28 = views - (base28.get('views') or 0) if base28 and base28 is not snap else None

parts = [f"🐦 Backyard Wild: cam {'🟢 live' if s.get('live') else '🔴 OFF'}",
         f"{subs:,} subs{delta('subs', prev)}",
         f"{views:,} views{delta('views', prev)}",
         f"birds 7 days {s.get('birds7') or 0}",
         f"Shorts {s.get('shortsPublished') or 0} out, {s.get('shortsScheduled') or 0} queued"]
launched = node.get('launched')
if launched and tgt:
    day = (now.astimezone(MEL).date() - datetime.fromisoformat(launched).date()).days
    bits = [f"day {day} of 90"]
    if tgt.get('subs'):
        bits.append(f"{round(100 * subs / tgt['subs'])}% of {tgt['subs']} subs")
    if tgt.get('views28') and views28 is not None:
        span = (now.astimezone(MEL).date() - datetime.fromisoformat(base28['date']).date()).days
        label = '28 days' if span >= 28 else f'{span} days so far'
        bits.append(f"{views28:,} views in {label} ({round(100 * views28 / tgt['views28'])}% of {tgt['views28']:,})")
    parts.append(', '.join(bits))
print(' · '.join(parts))

alerts = []
age_h = (now - datetime.fromisoformat(s['asOf'].replace('Z', '+00:00'))).total_seconds() / 3600 if s.get('asOf') else 99
if age_h > STALE_HOURS:
    alerts.append(f"⚠️ The ThinkStation hasn't reported for {age_h:.0f} h: it may be off, asleep or offline. Check the PC and the stream.")
elif not s.get('live'):
    alerts.append('⚠️ Live cam is OFF: restart the stream in OBS on the ThinkStation.')
if (s.get('shortsScheduled') or 0) == 0 and (s.get('waiting') or 0) > 0:
    alerts.append('⚠️ No Shorts queued: check the uploader on the ThinkStation.')
print(' '.join(alerts))

if '--dry' not in sys.argv:
    json.dump(hist, open(hist_p, 'w'), indent=1, ensure_ascii=False)
    open(hist_p, 'a').write('\n')
