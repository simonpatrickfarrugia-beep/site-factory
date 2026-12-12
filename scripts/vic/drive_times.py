"""
Vic Tours drive times: real road distance and driving time from Melbourne's CBD to every published town,
and between each town and its nearest neighbours, from OpenStreetMap routing (OSRM). Saves data/vic/drive.json.

Why: town pages only said "about 77 km from Melbourne in a straight line", and people search "melbourne to
castlemaine", "daylesford to kyneton", "how far from melbourne to phillip island" (Search Console, Dec 2026).
Times are the router's estimate with no traffic; the site says so.

Usage: python3 scripts/vic/drive_times.py   (run by .github/workflows/vic-drive.yml; the sandbox can't reach the router)
Data © OpenStreetMap contributors (ODbL). Router: FOSSGIS routing.openstreetmap.de (car profile), two table requests.
"""
import json, math, sys, time, urllib.request
from datetime import datetime, timezone

SERVERS = ['https://routing.openstreetmap.de/routed-car', 'https://router.project-osrm.org']
UA = 'SiteFactory-VicTours-drive/1.0 (contact: owner of victours.com.au)'
TOWNS = 'data/vic/towns.json'
OUT = 'data/vic/drive.json'
NEAREST = 6  # neighbours kept per town (the page shows 3)
CHUNK = 20   # sources per table request, so each request stays small


def straight_km(a, b):
    R = math.pi / 180
    x = (b[1] - a[1]) * R * math.cos((a[0] + b[0]) / 2 * R)
    y = (b[0] - a[0]) * R
    return math.sqrt(x * x + y * y) * 6371


def table(coords, sources, destinations):
    """OSRM table: coords are [lat, lon]; returns (durations s, distances m) as [source][destination]."""
    path = ';'.join(f'{lon:.6f},{lat:.6f}' for lat, lon in coords)
    q = f'?sources={";".join(map(str, sources))}&destinations={";".join(map(str, destinations))}&annotations=duration,distance'
    for attempt in range(6):
        base = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(f'{base}/table/v1/driving/{path}{q}', headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.load(r)
            if d.get('code') != 'Ok':
                raise RuntimeError(d.get('code'))
            return d['durations'], d['distances']
        except Exception as e:
            print(f'  table retry {attempt + 1} ({base}): {e}')
            time.sleep(5 * (attempt + 1))
    raise RuntimeError('Router unavailable')


def main():
    towns = [t for t in json.load(open(TOWNS)) if t.get('published') and t.get('centre')]
    cbd = next(t for t in json.load(open(TOWNS)) if t['slug'] == 'melbourne-cbd')
    places = [cbd] + [t for t in towns if t['slug'] != 'melbourne-cbd']
    coords = [p['centre'] for p in places]
    n = len(places)
    out = {
        '_source': 'OpenStreetMap routing (OSRM car profile, routing.openstreetmap.de). Estimates with no traffic. Data © OpenStreetMap contributors (ODbL).',
        'fetchedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'from': {'name': 'Melbourne CBD', 'centre': cbd['centre']},
        'towns': {},
    }
    # 1) Melbourne CBD -> every town
    dur, dist = table(coords, [0], list(range(1, n)))
    for j, p in enumerate(places[1:]):
        s, m = dur[0][j], dist[0][j]
        if s is None or m is None:
            continue
        out['towns'][p['slug']] = {'mins': round(s / 60), 'km': round(m / 1000), 'near': {}}
    # 2) each town -> its nearest neighbours by straight line (the page's "Nearby" list)
    others = list(range(1, n))
    near_idx = {i: sorted((j for j in others if j != i), key=lambda j: straight_km(coords[i], coords[j]))[:NEAREST] for i in others}
    for k in range(0, len(others), CHUNK):
        srcs = others[k:k + CHUNK]
        dests = sorted({j for i in srcs for j in near_idx[i]})
        dur, dist = table(coords, srcs, dests)
        for a, i in enumerate(srcs):
            rec = out['towns'].get(places[i]['slug'])
            if rec is None:
                continue
            for j in near_idx[i]:
                b = dests.index(j)
                s, m = dur[a][b], dist[a][b]
                if s is not None and m is not None:
                    rec['near'][places[j]['slug']] = {'mins': round(s / 60), 'km': round(m / 1000)}
        time.sleep(2)
    # Sanity: a road can't be shorter than the straight line; drop anything that looks wrong rather than publish it.
    for p in places[1:]:
        rec = out['towns'].get(p['slug'])
        if rec and rec['km'] < straight_km(cbd['centre'], p['centre']) * 0.95:
            print(f'  dropped {p["slug"]}: road {rec["km"]} km < straight line')
            del out['towns'][p['slug']]
    json.dump(out, open(OUT, 'w'), indent=1, ensure_ascii=False)
    open(OUT, 'a').write('\n')
    print(f'drive times: {len(out["towns"])} of {n - 1} towns')
    for s in ['kyneton', 'castlemaine', 'lakes-entrance', 'lorne', 'red-hill']:
        if s in out['towns']:
            print(' ', s, out['towns'][s]['mins'], 'min', out['towns'][s]['km'], 'km')
    if len(out['towns']) < (n - 1) * 0.8:
        sys.exit('too few towns routed')


if __name__ == '__main__':
    main()
