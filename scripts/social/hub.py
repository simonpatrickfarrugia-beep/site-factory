#!/usr/bin/env python3
"""Social hub: one posting machine for every IMN brand. How-to and Simon's setup steps: docs/SOCIAL-HUB.md.

A brand plugs in with one file, scripts/social/brands/<slug>.py, that says what to post (pick, captions, card).
The hub does the rest for every brand the same way: publishing, the post log, pulling each post's numbers back, and
learning which kinds of post work (reports/social/<slug>/).

  python3 scripts/social/hub.py preview --brand trailers --days 7 --out social-out   # posts nothing
  python3 scripts/social/hub.py run --brand all --out social-out                     # posts only where switched on
  python3 scripts/social/hub.py stats --brand all                                    # numbers for posts + what's learned
  python3 scripts/social/hub.py check --brand trailers                               # are accounts connected? posts nothing
  python3 scripts/social/hub.py test --brand trailers --platform bluesky             # ONE real post, only on Simon's yes

POSTING IS OFF for a brand unless the repo variable SOCIAL_POSTING_<BRAND> is "on" (Simon's yes, brand by brand).
Accounts are connected with repo secrets named <BRAND>_<KEY>, e.g. TRAILERS_BSKY_HANDLE (see PLATFORMS below).
Simon makes the accounts and adds the secrets himself; the hub never sees or stores a password.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import importlib
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRANDS_DIR = Path(__file__).resolve().parent / 'brands'
sys.path.insert(0, str(BRANDS_DIR.parent))


# ---------- settings (repo variables as JSON, secrets as env, from the workflow) ----------

def settings() -> dict:
    env = dict(os.environ)
    for blob in ('VARS_JSON', 'SECRETS_JSON'):
        try:
            env.update({k: v for k, v in json.loads(os.environ.get(blob) or '{}').items() if isinstance(v, str)})
        except json.JSONDecodeError:
            pass
    return env


def brand_key(env: dict, slug: str, key: str) -> str:
    return (env.get(f'{slug.upper().replace("-", "_")}_{key}') or '').strip()


def brand_modules(which: str):
    slugs = sorted(p.stem for p in BRANDS_DIR.glob('*.py') if not p.stem.startswith('_')) if which == 'all' else [which]
    return [(s, importlib.import_module(f'brands.{s}')) for s in slugs]


def paths(slug: str) -> dict:
    d = ROOT / 'reports/social' / slug
    return {'dir': d, 'log': d / 'log.json', 'stats': d / 'stats.json', 'learned': d / 'learned.json'}


def load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')


def note(title: str, msg: str):
    print(f'::notice title={title}::{msg}' if os.environ.get('GITHUB_ACTIONS') else f'[{title}] {msg}')


def http(url: str, data=None, headers=None, method=None):
    body = data if isinstance(data, (bytes, type(None))) else json.dumps(data).encode()
    h = {'content-type': 'application/json', 'user-agent': 'IMN-SocialHub/1.0', **(headers or {})}
    req = urllib.request.Request(url, data=body, headers=h, method=method or ('POST' if body is not None else 'GET'))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'{url.split("?")[0]} HTTP {e.code}: {e.read()[:300].decode(errors="replace")}') from None


# ---------- platforms: publish + numbers ----------
# Each platform: keys it needs (as <BRAND>_<KEY> secrets), how to post, how to read a post's numbers back.

def pinterest_token(k) -> str:
    if k('PINTEREST_REFRESH_TOKEN') and k('PINTEREST_APP_ID') and k('PINTEREST_APP_SECRET'):
        basic = base64.b64encode(f"{k('PINTEREST_APP_ID')}:{k('PINTEREST_APP_SECRET')}".encode()).decode()
        form = urllib.parse.urlencode({'grant_type': 'refresh_token', 'refresh_token': k('PINTEREST_REFRESH_TOKEN')}).encode()
        return http('https://api.pinterest.com/v5/oauth/token', form, {'authorization': f'Basic {basic}', 'content-type': 'application/x-www-form-urlencoded'})['access_token']
    return k('PINTEREST_TOKEN')


def pinterest_board(k, token) -> str:
    """The board to pin to: PINTEREST_BOARD_ID if set, else the account's first board."""
    if k('PINTEREST_BOARD_ID'):
        return k('PINTEREST_BOARD_ID')
    boards = http('https://api.pinterest.com/v5/boards?page_size=1', headers={'authorization': f'Bearer {token}'}).get('items') or []
    if not boards:
        raise RuntimeError('the Pinterest account has no board yet')
    return boards[0]['id']


def post_pinterest(c, png, k) -> dict:
    token = pinterest_token(k)
    body = {**c, 'board_id': pinterest_board(k, token),
            'media_source': {'source_type': 'image_base64', 'content_type': 'image/png', 'data': base64.b64encode(png).decode()}}
    r = http('https://api.pinterest.com/v5/pins', body, {'authorization': f'Bearer {token}'})
    return {'id': r.get('id'), 'url': f"https://www.pinterest.com/pin/{r.get('id')}/"}


def stats_pinterest(entry, k) -> dict:
    end = dt.date.today()
    q = urllib.parse.urlencode({'start_date': str(end - dt.timedelta(days=89)), 'end_date': str(end),
                                'metric_types': 'IMPRESSION,OUTBOUND_CLICK,SAVE,PIN_CLICK'})
    r = http(f"https://api.pinterest.com/v5/pins/{entry['id']}/analytics?{q}", headers={'authorization': f'Bearer {pinterest_token(k)}'})
    lt = (r.get('all') or {}).get('lifetime_metrics') or (r.get('all') or {}).get('summary_metrics') or {}
    return {'views': lt.get('IMPRESSION', 0), 'clicks': lt.get('OUTBOUND_CLICK', 0), 'saves': lt.get('SAVE', 0)}


def post_facebook(c, png, k) -> dict:
    # A link post: Facebook draws the page's own preview and the whole card clicks through to the site.
    form = urllib.parse.urlencode({'message': c['message'], 'link': c['link'], 'access_token': k('FB_PAGE_TOKEN')}).encode()
    r = http(f"https://graph.facebook.com/v21.0/{k('FB_PAGE_ID')}/feed", form, {'content-type': 'application/x-www-form-urlencoded'})
    return {'id': r.get('id'), 'url': f"https://www.facebook.com/{r.get('id')}"}


def stats_facebook(entry, k) -> dict:
    tok = urllib.parse.quote(k('FB_PAGE_TOKEN'))
    r = http(f"https://graph.facebook.com/v21.0/{entry['id']}?fields=reactions.summary(true),comments.summary(true),shares&access_token={tok}")
    out = {'likes': ((r.get('reactions') or {}).get('summary') or {}).get('total_count', 0),
           'comments': ((r.get('comments') or {}).get('summary') or {}).get('total_count', 0),
           'saves': (r.get('shares') or {}).get('count', 0)}
    try:  # page insights need pages_read_engagement; without it we still have reactions
        ins = http(f"https://graph.facebook.com/v21.0/{entry['id']}/insights?metric=post_impressions_unique,post_clicks&access_token={tok}")
        vals = {d['name']: (d.get('values') or [{}])[0].get('value', 0) for d in ins.get('data', [])}
        out.update({'views': vals.get('post_impressions_unique', 0), 'clicks': vals.get('post_clicks', 0)})
    except Exception:
        pass
    return out


BSKY = 'https://bsky.social/xrpc'


def post_bluesky(c, png, k) -> dict:
    s = http(f'{BSKY}/com.atproto.server.createSession', {'identifier': k('BSKY_HANDLE'), 'password': k('BSKY_APP_PASSWORD')})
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
    blob = http(f'{BSKY}/com.atproto.repo.uploadBlob', thumb, {**auth, 'content-type': 'image/jpeg'})['blob']
    record = {'$type': 'app.bsky.feed.post', 'text': c['text'], 'langs': ['en'],
              'createdAt': dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z'),
              'embed': {'$type': 'app.bsky.embed.external',
                        'external': {'uri': c['link'], 'title': c['title'], 'description': c['description'], 'thumb': blob}}}
    r = http(f'{BSKY}/com.atproto.repo.createRecord', {'repo': s['did'], 'collection': 'app.bsky.feed.post', 'record': record}, auth)
    return {'id': r['uri'], 'url': f"https://bsky.app/profile/{k('BSKY_HANDLE')}/post/{r['uri'].rsplit('/', 1)[-1]}"}


def stats_bluesky(entry, k) -> dict:
    r = http('https://public.api.bsky.app/xrpc/app.bsky.feed.getPosts?' + urllib.parse.urlencode({'uris': entry['id']}))
    p = (r.get('posts') or [{}])[0]
    return {'likes': p.get('likeCount', 0), 'saves': p.get('repostCount', 0) + p.get('quoteCount', 0), 'comments': p.get('replyCount', 0)}


def check_bluesky(k) -> str:
    s = http(f'{BSKY}/com.atproto.server.createSession', {'identifier': k('BSKY_HANDLE'), 'password': k('BSKY_APP_PASSWORD')})
    prof = http('https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?' + urllib.parse.urlencode({'actor': s['did']}))
    return f"signed in; profile has {prof.get('postsCount', 0)} posts and {prof.get('followersCount', 0)} followers"


def check_pinterest(k) -> str:
    token = pinterest_token(k)
    acct = http('https://api.pinterest.com/v5/user_account', headers={'authorization': f'Bearer {token}'})
    return f"signed in ({acct.get('account_type', 'account')}); posts go to board {'set by ID' if k('PINTEREST_BOARD_ID') else 'first on the account'}"


def check_facebook(k) -> str:
    r = http(f"https://graph.facebook.com/v21.0/{k('FB_PAGE_ID')}?fields=name&access_token={urllib.parse.quote(k('FB_PAGE_TOKEN'))}")
    return f"Page token works (Page: {r.get('name', '?')})"


CHECKS = {'bluesky': check_bluesky, 'pinterest': check_pinterest, 'facebook': check_facebook}

PLATFORMS = {
    # name: (post, stats, keys that must all be set, keys of which one must be set)
    'pinterest': (post_pinterest, stats_pinterest, (), ('PINTEREST_TOKEN', 'PINTEREST_REFRESH_TOKEN')),
    'facebook': (post_facebook, stats_facebook, ('FB_PAGE_ID', 'FB_PAGE_TOKEN'), ()),
    'bluesky': (post_bluesky, stats_bluesky, ('BSKY_HANDLE', 'BSKY_APP_PASSWORD'), ()),
}


def connected(platform: str, k) -> bool:
    _, _, need, one_of = PLATFORMS[platform]
    return all(k(x) for x in need) and (not one_of or any(k(x) for x in one_of))


# ---------- learning: which kinds of post work ----------

def score(n: dict) -> float:
    """Clicks to the site matter most, then saves/reposts, then likes and comments, then views."""
    return 5 * n.get('clicks', 0) + 2 * n.get('saves', 0) + n.get('likes', 0) + n.get('comments', 0) + n.get('views', 0) / 100


def learn(log: list, stats: dict) -> dict:
    by_theme: dict[str, list[float]] = {}
    by_platform: dict[str, list[float]] = {}
    for e in log:
        n = stats.get(f"{e['platform']}:{e['id']}")
        if not n:
            continue
        by_theme.setdefault(e.get('theme', 'any'), []).append(score(n))
        by_platform.setdefault(e['platform'], []).append(score(n))
    avg = lambda xs: round(sum(xs) / len(xs), 2) if xs else 0
    return {'updated': str(dt.date.today()),
            'themes': {t: {'posts': len(v), 'avg_score': avg(v)} for t, v in sorted(by_theme.items())},
            'platforms': {p: {'posts': len(v), 'avg_score': avg(v)} for p, v in sorted(by_platform.items())},
            'overall_avg': avg([x for v in by_theme.values() for x in v])}


def swap_theme(theme: str, learned: dict, min_posts: int = 4) -> str | None:
    """Once there's enough evidence, a theme scoring under half the average gives its day to the best theme."""
    th = learned.get('themes', {})
    t, overall = th.get(theme), learned.get('overall_avg', 0)
    if not t or t['posts'] < min_posts or not overall or t['avg_score'] >= overall / 2:
        return None
    strong = [(v['avg_score'], k) for k, v in th.items() if v['posts'] >= min_posts and k != theme]
    return max(strong)[1] if strong else None


# ---------- commands ----------

def today_for(mod) -> dt.date:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=getattr(mod, 'UTC_OFFSET_HOURS', 0))).date()


def write_preview(mod, posts, out: Path):
    lines = [f'# {mod.NAME} social posts (preview, nothing posted)', '']
    for day, p in posts:
        name = f"{day}-{p['key']}.png"
        (out / name).write_bytes(mod.card(p))
        c = mod.captions(p)
        lines += [f"## {day:%a %d %b}: {p['title']} ({p['label']})", '', f'Card: `{name}`', '']
        for platform, cap in c.items():
            lines += [f'**{platform}**', '```', *[f'{k}: {v}' for k, v in cap.items()], '```', '']
    (out / 'preview.md').write_text('\n'.join(lines))


def cmd_preview(slug, mod, args, env):
    P = paths(slug)
    log, learned = load(P['log'], []), load(P['learned'], {})
    start = dt.date.fromisoformat(args.date) if args.date else today_for(mod)
    out = Path(args.out) / slug
    out.mkdir(parents=True, exist_ok=True)
    posts, taken = [], set()
    for i in range(args.days):
        day = start + dt.timedelta(days=i)
        p = mod.pick(log, day, taken, learned, swap_theme)
        if p:
            taken.add(p['key'])
            posts.append((day, p))
    write_preview(mod, posts, out)
    note(f'social {slug}', f'Preview of {len(posts)} posts in {out}/preview.md. Nothing posted.')


def cmd_run(slug, mod, args, env):
    P = paths(slug)
    k = lambda key: brand_key(env, slug, key)
    log, learned = load(P['log'], []), load(P['learned'], {})
    day = dt.date.fromisoformat(args.date) if args.date else today_for(mod)
    if any(e['date'] == str(day) for e in log):
        return note(f'social {slug}', f'Already posted for {day}.')
    p = mod.pick(log, day, set(), learned, swap_theme)
    if not p:
        return note(f'social {slug}', 'Nothing left to post.')
    out = Path(args.out) / slug
    out.mkdir(parents=True, exist_ok=True)
    write_preview(mod, [(day, p)], out)
    wanted = [x.strip() for x in (k('PLATFORMS') or env.get(f'SOCIAL_PLATFORMS_{slug.upper()}') or ','.join(PLATFORMS)).split(',') if x.strip() in PLATFORMS]
    live = [x for x in wanted if connected(x, k)]
    if (env.get(f'SOCIAL_POSTING_{slug.upper().replace("-", "_")}') or '').strip().lower() != 'on':
        return note(f'social {slug}', f"Posting is OFF. Today's pick: {p['title']} ({p['label']}). Connected: {', '.join(live) or 'none'}.")
    if not live:
        return note(f'social {slug}', 'Posting is on, but no account is connected yet. Nothing posted.')
    png, caps, done = mod.card(p), mod.captions(p), []
    for platform in live:
        try:  # one platform failing never stops the others
            r = PLATFORMS[platform][0](caps[platform], png, k)
            done.append({'date': str(day), 'key': p['key'], 'theme': p['theme'], 'platform': platform, **r})
            note(f'social {slug}', f"{platform}: posted {p['title']} → {r.get('url')}")
        except Exception as e:
            print(f'::warning title=social {slug} {platform}::{e}')
    if done:
        save(P['log'], log + done)


def cmd_check(slug, mod, args, env):
    """Read-only: is each account connected, and does its sign-in work? Posts nothing, never prints a key."""
    k = lambda key: brand_key(env, slug, key)
    on = (env.get(f'SOCIAL_POSTING_{slug.upper().replace("-", "_")}') or '').strip().lower() == 'on'
    for platform, (_, _, need, one_of) in PLATFORMS.items():
        keys = list(need) + list(one_of)
        have = [x for x in keys if k(x)]
        if not connected(platform, k):
            note(f'social {slug} {platform}', f"not connected (keys found: {len(have)} of {len(need) + (1 if one_of else 0)} needed)")
            continue
        try:
            note(f'social {slug} {platform}', 'connected: ' + CHECKS[platform](k))
        except Exception as e:
            note(f'social {slug} {platform}', f'keys found but sign-in failed: {str(e)[:160]}')
    note(f'social {slug}', f"posting is {'ON' if on else 'OFF'}")


def cmd_test(slug, mod, args, env):
    """One real post of today's pick to one platform (--platform), on Simon's yes, whatever SOCIAL_POSTING_<BRAND> says."""
    P = paths(slug)
    k = lambda key: brand_key(env, slug, key)
    if args.platform not in PLATFORMS or not connected(args.platform, k):
        return note(f'social {slug}', f'{args.platform} is not connected. Nothing posted.')
    log, learned = load(P['log'], []), load(P['learned'], {})
    day = dt.date.fromisoformat(args.date) if args.date else today_for(mod)
    if args.date and day > today_for(mod):
        return note(f'social {slug}', 'A test post can only be for today or a missed day. Nothing posted.')
    p = mod.pick(log, day, set(), learned, swap_theme)
    out = Path(args.out) / slug
    out.mkdir(parents=True, exist_ok=True)
    write_preview(mod, [(day, p)], out)
    r = PLATFORMS[args.platform][0](mod.captions(p)[args.platform], mod.card(p), k)
    save(P['log'], log + [{'date': str(day), 'key': p['key'], 'theme': p['theme'], 'platform': args.platform, 'test': True, **r}])
    note(f'social {slug}', f"test post on {args.platform}: {p['title']} → {r.get('url')}")


def cmd_stats(slug, mod, args, env):
    P = paths(slug)
    k = lambda key: brand_key(env, slug, key)
    log, stats = load(P['log'], []), load(P['stats'], {})
    if not log:
        return note(f'social {slug}', 'No posts yet, so no numbers to pull.')
    cutoff = dt.date.today() - dt.timedelta(days=90)  # posts stop changing much after ~3 months
    for e in log:
        if dt.date.fromisoformat(e['date']) < cutoff or not connected(e['platform'], k) and e['platform'] != 'bluesky':
            continue
        try:
            stats[f"{e['platform']}:{e['id']}"] = {**PLATFORMS[e['platform']][1](e, k), 'checked': str(dt.date.today())}
        except Exception as ex:
            print(f"::warning title=social {slug} stats {e['platform']}::{ex}")
    save(P['stats'], stats)
    learned = learn(log, stats)
    save(P['learned'], learned)
    note(f'social {slug}', f"Numbers for {len(stats)} posts. Best theme so far: "
         f"{max(learned['themes'].items(), key=lambda t: t[1]['avg_score'])[0] if learned['themes'] else 'not enough yet'}.")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['preview', 'run', 'stats', 'check', 'test'])
    ap.add_argument('--platform', default='bluesky', help='test: which platform gets the one post')
    ap.add_argument('--brand', default='all')
    ap.add_argument('--days', type=int, default=7)
    ap.add_argument('--date', help='YYYY-MM-DD, default today in the brand\'s audience time zone')
    ap.add_argument('--out', default='social-out')
    a = ap.parse_args(argv)
    env = settings()
    for slug, mod in brand_modules(a.brand):
        {'preview': cmd_preview, 'run': cmd_run, 'stats': cmd_stats, 'check': cmd_check, 'test': cmd_test}[a.mode](slug, mod, a, env)
    return 0


if __name__ == '__main__':
    sys.exit(main())
