#!/usr/bin/env python3
"""Daily social post for MovieTrailer.Channel: one film from the site, linked to its page (trailer + rent/buy links).

Posting is OFF unless the repo variable TRAILER_SOCIAL_POSTING is "on" (Simon's yes) AND a platform's secrets are set.
With posting off it only previews: it writes the post text and the image card, and posts nothing.

  python3 scripts/trailers/social_posts.py preview --days 7 --out social-preview   # next 7 days of posts, cards + preview.md
  python3 scripts/trailers/social_posts.py run --out social-today                  # today's post; publishes only when switched on

Platforms (TRAILER_SOCIAL_PLATFORMS, comma separated, default "pinterest,facebook,bluesky"; each needs its own secrets):
  pinterest  PINTEREST_TOKEN (or PINTEREST_APP_ID + PINTEREST_APP_SECRET + PINTEREST_REFRESH_TOKEN), PINTEREST_BOARD_ID
  facebook   FB_PAGE_ID, FB_PAGE_TOKEN (a Page token with pages_manage_posts)
  bluesky    BSKY_HANDLE, BSKY_APP_PASSWORD (an app password, never the account password)

Every post links to https://www.movietrailer.channel/movies/<slug> with UTM tags, so GA4 shows which platform sent the
visit and the page's Rent on Prime Video / DVD buttons (Amazon tag movietrailerc-20) do the selling. Posts never link to
Amazon directly. Each film is posted at most once every REPOST_DAYS. Posted films are logged in reports/trailer-social/log.json.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import sys
import textwrap
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOVIES = ROOT / 'data/trailers/movies.json'
COLLECTIONS = ROOT / 'data/trailers/collections.json'
LOG = ROOT / 'reports/trailer-social/log.json'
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


def pick(movies, log, day: dt.date, taken: set[str] = frozenset()):
    theme, label = THEMES[day.weekday()]
    recent = {e['slug'] for e in log if dt.date.fromisoformat(e['date']) > day - dt.timedelta(days=REPOST_DAYS)} | set(taken)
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
    return {'theme': theme, 'label': label, 'movie': m}


def film_url(slug: str, platform: str) -> str:
    q = urllib.parse.urlencode({'utm_source': platform, 'utm_medium': 'social', 'utm_campaign': 'daily-film'})
    return f'{SITE}/movies/{slug}?{q}'


def hashtags(m) -> list[str]:
    tags = ['#movies', '#movietrailer', '#whattowatch']
    y = year(m)
    if y:
        tags.append(f'#{str(y)[2]}0smovies' if y >= 1960 else '#classicfilm')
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


# ---------- publishers ----------

def http(url: str, data=None, headers=None, method=None):
    body = data if isinstance(data, (bytes, type(None))) else json.dumps(data).encode()
    h = {'content-type': 'application/json', 'user-agent': 'MovieTrailerChannel-Social/1.0', **(headers or {})}
    req = urllib.request.Request(url, data=body, headers=h, method=method or ('POST' if body is not None else 'GET'))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'{url.split("?")[0]} HTTP {e.code}: {e.read()[:300].decode(errors="replace")}') from None


def pinterest_token(env) -> str:
    if env.get('PINTEREST_REFRESH_TOKEN') and env.get('PINTEREST_APP_ID') and env.get('PINTEREST_APP_SECRET'):
        basic = base64.b64encode(f"{env['PINTEREST_APP_ID']}:{env['PINTEREST_APP_SECRET']}".encode()).decode()
        form = urllib.parse.urlencode({'grant_type': 'refresh_token', 'refresh_token': env['PINTEREST_REFRESH_TOKEN']}).encode()
        r = http('https://api.pinterest.com/v5/oauth/token', form, {'authorization': f'Basic {basic}', 'content-type': 'application/x-www-form-urlencoded'})
        return r['access_token']
    return env['PINTEREST_TOKEN']


def post_pinterest(c, png: bytes, env) -> dict:
    body = {**c, 'board_id': env['PINTEREST_BOARD_ID'],
            'media_source': {'source_type': 'image_base64', 'content_type': 'image/png', 'data': base64.b64encode(png).decode()}}
    r = http('https://api.pinterest.com/v5/pins', body, {'authorization': f'Bearer {pinterest_token(env)}'})
    return {'id': r.get('id'), 'url': f"https://www.pinterest.com/pin/{r.get('id')}/"}


def post_facebook(c, png: bytes, env) -> dict:
    # A link post: Facebook draws the film page's own preview (trailer still, title) and the whole card clicks through.
    form = urllib.parse.urlencode({'message': c['message'], 'link': c['link'], 'access_token': env['FB_PAGE_TOKEN']}).encode()
    r = http(f"https://graph.facebook.com/v21.0/{env['FB_PAGE_ID']}/feed", form, {'content-type': 'application/x-www-form-urlencoded'})
    return {'id': r.get('id'), 'url': f"https://www.facebook.com/{r.get('id')}"}


def post_bluesky(c, png: bytes, env) -> dict:
    pds = 'https://bsky.social/xrpc'
    s = http(f'{pds}/com.atproto.server.createSession', {'identifier': env['BSKY_HANDLE'], 'password': env['BSKY_APP_PASSWORD']})
    auth = {'authorization': f"Bearer {s['accessJwt']}"}
    thumb = png
    try:  # link-card thumbnails must be under ~1 MB: send a JPEG copy
        from PIL import Image
        im = Image.open(io.BytesIO(png)).convert('RGB')
        im.thumbnail((800, 1200))
        b = io.BytesIO()
        im.save(b, 'JPEG', quality=82)
        thumb = b.getvalue()
    except Exception:
        pass
    blob = http(f'{pds}/com.atproto.repo.uploadBlob', thumb, {**auth, 'content-type': 'image/jpeg'})['blob']
    tags = [t for t in c['text'].split() if t.startswith('#')]
    record = {
        '$type': 'app.bsky.feed.post', 'text': c['text'], 'createdAt': dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z'),
        'langs': ['en'],
        'embed': {'$type': 'app.bsky.embed.external', 'external': {'uri': c['link'], 'title': c['title'], 'description': c['description'], 'thumb': blob}},
    }
    r = http(f'{pds}/com.atproto.repo.createRecord', {'repo': s['did'], 'collection': 'app.bsky.feed.post', 'record': record}, auth)
    rkey = r['uri'].rsplit('/', 1)[-1]
    return {'id': r['uri'], 'url': f"https://bsky.app/profile/{env['BSKY_HANDLE']}/post/{rkey}"}


PUBLISHERS = {
    'pinterest': (post_pinterest, ('PINTEREST_BOARD_ID',), ('PINTEREST_TOKEN', 'PINTEREST_REFRESH_TOKEN')),
    'facebook': (post_facebook, ('FB_PAGE_ID', 'FB_PAGE_TOKEN'), ()),
    'bluesky': (post_bluesky, ('BSKY_HANDLE', 'BSKY_APP_PASSWORD'), ()),
}


def ready(platform: str, env) -> bool:
    _, need, one_of = PUBLISHERS[platform]
    return all(env.get(k) for k in need) and (not one_of or any(env.get(k) for k in one_of))


# ---------- commands ----------

def note(title: str, msg: str):
    print(f'::notice title={title}::{msg}' if os.environ.get('GITHUB_ACTIONS') else f'[{title}] {msg}')


def write_preview(posts, out: Path):
    lines = ['# MovieTrailer.Channel social posts (preview, nothing posted)', '']
    for day, p in posts:
        m, c = p['movie'], captions(p)
        name = f"{day}-{m['slug']}.png"
        (out / name).write_bytes(card(p))
        lines += [f"## {day:%a %d %b}: {m['name']} ({m.get('year')}), theme: {p['label']}", '', f'Card: `{name}`', '',
                  '**Pinterest**', f"- Title: {c['pinterest']['title']}", f"- Description: {c['pinterest']['description']}", f"- Link: {c['pinterest']['link']}", '',
                  '**Facebook Page**', '```', c['facebook']['message'], c['facebook']['link'], '```', '',
                  '**Bluesky**', '```', c['bluesky']['text'], f"[link card] {c['bluesky']['title']} → {c['bluesky']['link']}", '```', '']
    (out / 'preview.md').write_text('\n'.join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['preview', 'run'])
    ap.add_argument('--days', type=int, default=7)
    ap.add_argument('--date', help='YYYY-MM-DD (default: today, US Eastern, since the site serves US viewers)')
    ap.add_argument('--out', default='social-out')
    a = ap.parse_args(argv)
    env = os.environ
    movies, log = load(MOVIES, []), load(LOG, [])
    today = dt.date.fromisoformat(a.date) if a.date else (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)).date()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    if a.mode == 'preview':
        posts, taken = [], set()
        for i in range(a.days):
            day = today + dt.timedelta(days=i)
            p = pick(movies, log, day, taken)
            if p:
                taken.add(p['movie']['slug'])
                posts.append((day, p))
        write_preview(posts, out)
        note('trailer-social', f'Preview of {len(posts)} posts written to {out}/preview.md. Nothing posted.')
        return 0

    if any(e['date'] == str(today) for e in log):
        note('trailer-social', f'Already posted for {today}.')
        return 0
    p = pick(movies, log, today)
    if not p:
        note('trailer-social', 'No film left to post.')
        return 0
    write_preview([(today, p)], out)
    on = env.get('TRAILER_SOCIAL_POSTING', '').strip().lower() == 'on'
    wanted = [x.strip() for x in env.get('TRAILER_SOCIAL_PLATFORMS', 'pinterest,facebook,bluesky').split(',') if x.strip() in PUBLISHERS]
    live = [x for x in wanted if ready(x, env)]
    m = p['movie']
    if not on:
        note('trailer-social', f"Posting is OFF. Today's pick: {m['name']} ({m.get('year')}), {p['label']}. Ready platforms: {', '.join(live) or 'none'}.")
        return 0
    if not live:
        note('trailer-social', 'Posting is on, but no platform has its secrets set. Nothing posted.')
        return 0
    png, c, done, failed = card(p), captions(p), [], []
    for platform in live:
        try:
            r = PUBLISHERS[platform][0](c[platform], png, env)
            done.append({'date': str(today), 'slug': m['slug'], 'platform': platform, **r})
            note('trailer-social', f"{platform}: posted {m['name']} → {r.get('url')}")
        except Exception as e:  # one platform failing never stops the others
            failed.append(platform)
            print(f'::warning title=trailer-social {platform}::{e}')
    if done:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(json.dumps(log + done, indent=1) + '\n')
    return 1 if failed and not done else 0


if __name__ == '__main__':
    sys.exit(main())
