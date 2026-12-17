#!/usr/bin/env python3
"""Where the clicks are: per site, per button, per page (28 days + all time). Writes hq/reports/clicks.md"""
import json,datetime
MONEY={'trailers':{'prime','disc'},'vic':{'book_stay','book_tour','book_car'},'trade-admin':{'tradify_offer_sent','partner_fergus','quiz_trial_fergus'}}
SITES=['trailers','vic','community-help-co','trade-admin','paycalc','discountmate']
out=[f"# Where the clicks are\n\n_Updated {datetime.datetime.now(datetime.UTC):%a %d %b %Y %H:%M} UTC from GA4 stats. 💰 = money click; others are engagement._\n"]
for s in SITES:
    try: d=json.load(open(f'data/{s}/stats.json'))
    except Exception: continue
    m=MONEY.get(s,set()); t=d['totals']['cta']; a=d.get('allTime',{}).get('cta',{})
    out.append(f"## {s}\n")
    keys=sorted(set(t)|set(a),key=lambda k:(k not in m,-a.get(k,0)))
    if not keys: out.append("No button clicks recorded yet.\n"); continue
    out.append("| Button | 28 days | All time | Pages (28 days) |\n|---|---|---|---|")
    for k in keys:
        pg=", ".join(f"{p['path']} ({p['cta'][k]})" for p in d['pages'] if p.get('cta',{}).get(k)) or "-"
        out.append(f"| {'💰 ' if k in m else ''}{k} | {t.get(k,0)} | {a.get(k,0)} | {pg} |")
    mt=sum(v for k,v in t.items() if k in m); ma=sum(v for k,v in a.items() if k in m)
    out.append(f"\nMoney clicks: **{mt}** in 28 days, **{ma}** all time.\n" if m else "\nNo money buttons defined for this site.\n")
open('hq/reports/clicks.md','w').write("\n".join(out))
