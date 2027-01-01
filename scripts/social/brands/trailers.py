"""MovieTrailer.Channel in the social hub (scripts/social/hub.py): one film a day from the site.

Every post links to the film's page (https://www.movietrailer.channel/movies/<slug>) with UTM tags, so GA4 shows which
platform sent the visit. The page does the selling: Rent on Prime Video, then DVD/Blu-ray (Amazon tag movietrailerc-20),
then JustWatch. Posts never link to Amazon directly. A film is posted at most once every REPOST_DAYS.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NAME = 'MovieTrailer.Channel'
UTC_OFFSET_HOURS = -5  # the site serves US viewers: its day is a US Eastern day
MOVIES = ROOT / 'data/trailers/movies.json'
COLLECTIONS = ROOT / 'data/trailers/collections.json'
SITE = 'https://www.movietrailer.channel'
REPOST_DAYS = 180
FONTS = Path(os.environ.get('TRAILER_SOCIAL_FONTS', ROOT / '.cache/fonts'))
INDIGO, AMBER, CREAM, MUTED = (18, 22, 43), (242, 181, 58), (246, 241, 230), (178, 184, 209)

# One theme per weekday (Mon=0). Each theme ranks the films it likes; the best not posted recently wins.
THEMES = [
    ('new', 'New on MovieTrailer.Channel'),
    ('decade80', '80s night'),
    ('director', 'Director spotlight'),
    ('decade90', '90s throwback'),
    ('friday', 'Friday night pick'),
    ('family', 'Family movie night'),
    ('classic', 'Sunday classic'),
]


def load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


def year(m) -> int:
    try:
        return int(str(m.get('year') or '0')[:4])
    except ValueError:
        return 0


def theme_score(theme: str, m, newest: list[str]) -> float | None:
    """Higher is better; None means the film doesn't fit the theme."""
    y, r = year(m), float(m.get('imdbRating') or 0)
    g = set(m.get('genres') or [])
    if theme == 'new':
        return (len(newest) - newest.index(m['slug'])) if m['slug'] in newest else None
    if theme == 'decade80':
        return r if 1980 <= y <= 1989 else None
    if theme == 'decade90':
        return r if 1990 <= y <= 1999 else None
    if theme == 'director':
        return r if m.get('director') and m['director'] != 'N/A' and r >= 7 else None
    if theme == 'friday':
        return r if g & {'Action', 'Thriller', 'Horror', 'Comedy', 'Crime', 'Sci-Fi'} and y >= 1980 else None
    if theme == 'family':
        return r if g & {'Animation', 'Family'} else None
    if theme == 'classic':
        return r if 0 < y < 1980 else None
    return None


NOT_FILMS = {'Talk-Show', 'Reality-TV', 'News', 'Game-Show', 'Short'}


def looks_right(m) -> bool:
    """Only films whose page data looks complete and matched: a wrong OMDb match (a talk show under a film's
    name) or a page with no synopsis is never put in front of new visitors."""
    return bool(m.get('youtubeId') and m.get('synopsis') and m.get('tagline') and m.get('director') and m['director'] != 'N/A'
                and m.get('genres') and not set(m['genres']) & NOT_FILMS and (m.get('runtimeMinutes') or 0) >= 60)


def pick(log, day: dt.date, taken=frozenset(), learned=None, swap_theme=None):
    movies = load(MOVIES, [])
    theme, label = THEMES[day.weekday()]
    better = swap_theme(theme, learned or {}) if swap_theme else None
    if better and better in dict(THEMES):
        theme, label = better, dict(THEMES)[better]
    recent = {e.get('key') or e.get('slug') for e in log if dt.date.fromisoformat(e['date']) > day - dt.timedelta(days=REPOST_DAYS)} | set(taken)
    ok = [m for m in movies if looks_right(m) and m['slug'] not in recent]
    newest = [m['slug'] for m in sorted(movies, key=lambda m: m.get('created', ''), reverse=True)[:30]]
    scored = [(s, m) for m in ok if (s := theme_score(theme, m, newest)) is not None]
    if not scored:  # theme exhausted: any good film
        theme, label = 'any', 'Tonight\'s pick'
        scored = [(float(m.get('imdbRating') or 0), m) for m in ok]
    if not scored:
        return None
    # Best score wins; ties are broken by a hash of the date so the pick is stable for the day but varies day to day.
    tie = lambda m: hashlib.sha1(f'{day}{m["slug"]}'.encode()).hexdigest()
    top = max(s for s, _ in scored)
    pool = sorted([m for s, m in scored if s >= top - (1 if theme != 'new' else 0)], key=tie)
    m = pool[0]
    if theme == 'director':
        label = f"Director spotlight: {m['director'].split(',')[0].strip()}"
    return {'theme': theme, 'label': label, 'movie': m, 'key': m['slug'], 'title': f"{m['name']} ({m.get('year')})"}


def film_url(slug: str, platform: str) -> str:
    q = urllib.parse.urlencode({'utm_source': platform, 'utm_medium': 'social', 'utm_campaign': 'daily-film'})
    return f'{SITE}/movies/{slug}?{q}'


def hashtags(m) -> list[str]:
    tags = ['#movies', '#movietrailer', '#whattowatch']
    y = year(m)
    if y:
        tags.append(f'#{str(y)[2]}0smovies' if 1960 <= y < 2000 else f'#{y // 10 * 10}smovies' if y >= 2000 else '#classicfilm')
    for g in (m.get('genres') or [])[:2]:
        tags.append('#' + g.lower().replace('-', '').replace(' ', '') + 'movies')
    return tags


def clip(s: str, n: int) -> str:
    s = ' '.join((s or '').split())
    return s if len(s) <= n else s[: n - 1].rsplit(' ', 1)[0].rstrip(',.;:') + '…'


def captions(p) -> dict:
    m = p['movie']
    ny = f"{m['name']} ({m['year']})" if m.get('year') else m['name']
    hook = m.get('tagline') or clip(m.get('synopsis') or '', 120)
    about = clip(m.get('synopsis') or m.get('summary') or '', 220)
    by = f" Directed by {m['director']}." if m.get('director') and m['director'] != 'N/A' else ''
    tags = ' '.join(hashtags(m))
    return {
        'pinterest': {
            'title': clip(f'Where to watch {ny} + trailer', 100),
            'description': clip(f'{hook} {about}{by} Watch the official trailer, then rent, buy or stream it tonight. {tags}', 500),
            'alt_text': clip(f'{ny}: {hook}', 500),
            'link': film_url(m['slug'], 'pinterest'),
        },
        'facebook': {
            'message': f"{p['label']}: {ny}\n\n{hook}\n\n{about}{by}\n\nWatch the trailer and see where to rent, buy or stream it tonight 👇\n\n{tags}",
            'link': film_url(m['slug'], 'facebook'),
        },
        'bluesky': {
            'text': clip(f"{p['label']}: {ny}. {hook}", 230) + '\nTrailer + where to watch it tonight 👇',
            'title': f'Where to watch {ny} + trailer',
            'description': clip(about, 280),
            'link': film_url(m['slug'], 'bluesky'),
        },
    }


# ---------- image card (1000x1500, Pinterest's 2:3) ----------

def font(name: str, size: int, weight: str):
    from PIL import ImageFont
    f = FONTS / name
    if f.exists():
        ft = ImageFont.truetype(str(f), size)
        try:
            ft.set_variation_by_name(weight)
        except Exception:
            pass
        return ft
    fallback = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if weight in ('Bold', 'ExtraBold', 'Black') else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    return ImageFont.truetype(fallback, int(size * 0.8)) if Path(fallback).exists() else ImageFont.load_default()


def still(youtube_id: str):
    """A frame from the trailer itself. YouTube keeps three frames (at about 25, 50 and 75% of the video): the one with
    the most detail wins, so a black frame or title card loses. Fallback: the uploader's thumbnail (what the film page
    shows), which sometimes carries the channel's own badge."""
    from PIL import Image, ImageStat

    def get(name):
        try:
            raw = urllib.request.urlopen(f'https://i.ytimg.com/vi/{youtube_id}/{name}.jpg', timeout=20).read()
            img = Image.open(io.BytesIO(raw)).convert('RGB')
            return img if img.width >= 480 else None
        except Exception:
            return None

    frames = [f for f in (get(n) for n in ('maxres2', 'maxres1', 'maxres3')) if f]
    if frames:
        def detail(img):
            st = ImageStat.Stat(img.convert('L').resize((160, 90)))
            return st.stddev[0] if 30 < st.mean[0] < 225 else 0
        best = max(frames, key=detail)
        if detail(best) > 25:
            return best
    return get('maxresdefault') or get('hqdefault')


def wrap(draw, text: str, ft, width: int, max_lines: int) -> list[str]:
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = f'{cur} {w}'.strip()
        if draw.textlength(t, font=ft) <= width:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while draw.textlength(lines[-1] + '…', font=ft) > width and ' ' in lines[-1]:
            lines[-1] = lines[-1].rsplit(' ', 1)[0]
        lines[-1] += '…'
    return lines


def trim_bars(img):
    """Cut black letterbox or pillarbox bars off a video frame."""
    box = img.convert('L').point(lambda v: 255 if v > 22 else 0).getbbox()
    if box and (box[2] - box[0]) * (box[3] - box[1]) > 0.4 * img.width * img.height:
        return img.crop(box)
    return img


def cover(img, w: int, h: int):
    """Scale to fill w x h, then crop the middle (a little above centre, where faces usually are)."""
    k = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * k), round(img.height * k)))
    left, top = (img.width - w) // 2, int((img.height - h) * 0.4)
    return img.crop((left, top, left + w, top + h))


def card(p) -> bytes:
    from PIL import Image, ImageDraw, ImageFilter
    m = p['movie']
    W, H = 1000, 1500
    img = Image.new('RGB', (W, H), INDIGO)
    s = still(m['youtubeId'])
    if s:
        # Top: the still, 16:9 across the full width. Behind the text: the same still, blurred and darkened.
        bg = s.resize((int(s.width * H / s.height), H)).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(28))
        img = Image.blend(img, bg, 0.28)
        top = cover(trim_bars(s), W, 563)
        mask = Image.new('L', top.size, 255)
        md = ImageDraw.Draw(mask)
        for yy in range(220):
            md.line([(0, 563 - 220 + yy), (W, 563 - 220 + yy)], fill=int(255 * (1 - yy / 219)))
        img.paste(top, (0, 0), mask)
    d = ImageDraw.Draw(img)
    x, y, tw = 70, (600 if s else 300), W - 140
    if not s:  # no still: a marquee strip of amber dots instead
        for i in range(0, W, 40):
            d.ellipse((i + 12, 160, i + 28, 176), fill=AMBER)
    d.text((x, y), p['label'], font=font('display.ttf', 44, 'Bold'), fill=AMBER)
    y += 66
    tf = font('display.ttf', 112, 'ExtraBold')
    title, sub = m['name'].upper(), ''
    if len(wrap(d, title, tf, tw, 9)) > 2 and ':' in title:
        title, sub = [t.strip() for t in title.split(':', 1)]
    for line in wrap(d, title, tf, tw, 3):
        d.text((x, y), line, font=tf, fill=CREAM)
        y += 112
    if sub:
        sf2 = font('display.ttf', 56, 'Bold')
        for line in wrap(d, sub, sf2, tw, 2):
            d.text((x, y + 4), line, font=sf2, fill=CREAM)
            y += 62
    y += 22
    meta = ' · '.join(v for v in [str(m.get('year') or ''), f"{m['runtimeMinutes']} min" if m.get('runtimeMinutes') else '', ', '.join((m.get('genres') or [])[:2])] if v)
    d.text((x, y + 6), meta, font=font('body.ttf', 34, 'Medium'), fill=MUTED)
    y += 76
    bf = font('body.ttf', 42, 'Regular')
    room = max(0, min(3, (H - 250 - 24 - y) // 56))  # never run into the button
    for line in (wrap(d, m.get('tagline') or clip(m.get('synopsis') or '', 140), bf, tw, room) if room else []):
        d.text((x, y), line, font=bf, fill=CREAM)
        y += 56
    # Call to action, pinned near the bottom.
    by = H - 250
    d.rounded_rectangle((x, by, W - x, by + 112), radius=22, fill=AMBER)
    cf = font('body.ttf', 44, 'Bold')
    cta = 'Watch the trailer + where to rent it'
    d.text(((W - d.textlength(cta, font=cf)) / 2, by + 30), cta, font=cf, fill=INDIGO)
    sf = font('display.ttf', 44, 'Bold')
    d.text(((W - d.textlength('MOVIETRAILER.CHANNEL', font=sf)) / 2, H - 105), 'MOVIETRAILER.CHANNEL', font=sf, fill=AMBER)
    out = io.BytesIO()
    img.save(out, 'PNG', optimize=True)
    return out.getvalue()


