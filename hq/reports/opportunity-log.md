# Opportunity engine log

Weekly record of what the opportunity engine fixed, drafted and published, and how rankings moved 4 weeks later.

## 2026-11-12 (first run, from chat)

Data: Search Console 12 Oct–8 Nov 2026. No DataForSEO spend (Vic volumes from data/vic/towns.json).

**Fixed (template-wide, live after "Check build"):**
- Vic Tours eat pages: title now leads with "<Town> Restaurants & Cafes: Where to Eat" (was "Where to eat in <Town>: N places…").
  Searches: "sorrento restaurants", "mornington peninsula restaurants", "coffee daylesford" (eat pages: 14,800/mo on the Peninsula alone).
- Vic Tours things-to-do pages: "Things to Do in <Town>: Attractions & Activities". Searches: "things to do in ballarat", "phillip island things to do".
- Vic Tours town hubs: "<Town>: Things to Do, Where to Stay & Eat". Searches landing on hubs: "things to do in queenscliff", "activities lorne", "bright things to do".
- MyPayCalc salary pages (42): title adds the tax figure ("$300,000 After Tax Australia 2026–27: $X Take-Home, $Y Tax") and the
  description leads with "Tax on $X". Searches: "tax on 300k" (position 9.4, 0 clicks), "tax on 25000" (10.5, 0 clicks).

**Drafted for Simon:** Sorrento restaurants (strengthen), Australian tax brackets by year (new page).

**Re-check on 2026-12-10:** positions and clicks for the searches above vs this baseline.

## 2026-11-16 (scheduled run)

Data: Search Console 17 Oct–13 Nov 2026. DataForSEO: one AU volume lookup, 10 searches (~US$0.09), saved to `hq/opportunity-volumes.json`.

**Fixed:** nothing new. The only fix-snippet candidates ("tax on 300k", "tax on 25000") and the eat/do/hub title templates were
shipped on 12 Nov; too soon to touch again. Sorrento and tax-brackets-by-year skipped (drafted 12 Nov).

**Drafted for Simon:**
- MyPayCalc HECS repayment (strengthen /hecs-help-repayments, position 70.5): "hecs repayment" 3,600/mo, "hecs repayment threshold" 3,600/mo.
  Fortnightly table, 2025–26 threshold, 2026 indexation 2.8% (Study Assist, 7 May 2026).
- Vic Mornington Main Street restaurants (strengthen /mornington/eat, position 57.9): 390/mo; 28 Main Street places from OSM data.
- Vic Warrnambool accommodation near the centre (strengthen /warrnambool/stay, position 56.5): 6,600/mo for Warrnambool stays.

**Skipped on judgement:** "pay calculator" (301,000/mo head term), "australian tax brackets" (74,000/mo; same page as the 12 Nov draft),
"all you can eat mornington" (no data to answer it).

**Re-checks:** 12 Nov changes due 2026-12-10 (only 4 days live, no read yet). Each draft above gets a re-check 4 weeks after it's published.

## 2026-11-24 (scheduled run)

Data: Search Console 24 Oct–20 Nov 2026. DataForSEO: one AU volume lookup, 10 searches (~US$0.09), saved to `hq/opportunity-volumes.json`.

**Fixed (live after "Check build"):**
- Vic Tours, all towns: mapping notes and unvisitable places no longer show as things to do. `scripts/vic/build_data.py` now drops
  names like "Potential planting site", "Resident tree planting", "Unnamed … Private Nature Reserve", "Proposed …" and "… Car Park".
  6 entries removed across 5 towns (Daylesford 2, Apollo Bay, Phillip Island, Swan Hill, Traralgon). Found while drafting Daylesford.

**Drafted for Simon:**
- Vic things to do in Daylesford (strengthen /daylesford/do, position 50.2): "things to do in daylesford" 4,400/mo. 14 places from OSM data.
- Vic things to do in Lorne (strengthen /lorne hub, position 73.0): "things to do lorne" 1,600/mo + "lorne attractions" 1,600/mo;
  36 impressions, the most of any Vic town search. 20 places from OSM data, Live Wire Park for "group activities".

**Skipped:** Phillip Island things to do (1,300/mo) and Melbourne day trips (2,400/mo, a generated hub needing a code change): held back
because Simon's list already has 12+ open items and 4 opportunity drafts unpublished. First in line next week.
MyPayCalc: nothing new. Every candidate is a head term ("pay calculator") or on a page drafted in the last 4 weeks (tax brackets, HECS;
the HECS draft already covers this week's new variants: "when do you start paying hecs", "hecs interest rate 2026", thresholds).
No new fix-snippets: "tax on 300k" (9.4) and "tax on 25000" (10.5) were fixed 12 Nov.

**Re-checks:** none due yet. 12 Nov title fixes due 2026-12-10; Sorrento restaurants (published 16 Nov) due 2026-12-14.
Junk-place filter: re-check /daylesford/do position for "things to do in daylesford" on 2026-12-22.

## 2026-12-08 (scheduled run)

Data: Search Console 6 Nov–3 Dec 2026 (Vic), 7 Nov–4 Dec 2026 (MyPayCalc). No DataForSEO spend (top searches already have volumes).
No run on 1 Dec (missed schedule).

**Fixed:** nothing. New template pattern found but held (see below). No page 1–2 searches without clicks on either site.

**Drafted:** nothing. Simon's list has 14 open items, 6 of them opportunity drafts not yet published (tax brackets, HECS,
Mornington Main Street, Warrnambool stay, Daylesford, Lorne). Publishing those is the bottleneck, not finding more.

**Held, first in line for 15 Dec (after the 10 Dec re-check):**
- Vic town hubs, template: 11 of the top 20 Vic searches are the bare town or "<town> victoria/vic" landing on the hub
  ("mornington victoria" 3,600/mo, "bright victoria" 2,900, "lake entrance vic" 2,900, "beechworth" 1,900, "torquay" 1,900,
  "lorne victoria" 1,600, "apollo bay" 1,600, "mansfield vic", "kyneton", "rye"), all at position 72–102. Proposed hub title:
  "<Town>, Victoria: Things to Do, Stay & Eat" (keeps the 12 Nov words, adds the state). Not shipped now because the hub
  template changed 12 Nov and its 4-week re-check is due 10 Dec.
- Vic day trips hub ("day tours victoria", "melbourne day trips" 2,400/mo, position 79) and Phillip Island things to do (1,300/mo).

**Skipped on judgement:** "pay calculator australia" (301,000/mo head term), "australian tax brackets" and all HECS variants
(pages drafted 12 and 16 Nov, drafts still waiting), "daylesford" (drafted 24 Nov), "mildura tours" (no tour data in the repo).

**Re-checks:** none due today. 12 Nov title fixes due 2026-12-10; Sorrento restaurants due 2026-12-14; Daylesford junk filter 2026-12-22.
