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

## 2026-12-15 (scheduled run)

Data: Search Console 14 Nov–11 Dec 2026 (both sites), compared with 11 Oct–7 Nov (the 12 Nov baseline). No DataForSEO spend.

**Re-checks (12 Nov title fixes, Sorrento): down.** On both sites, Google now shows the inner pages far less and the hub/home far more.
- Vic page impressions, 28 days: eat pages 402 → 25, stay 358 → 28, things-to-do 303 → 3, town hubs 769 → 1,896 (avg position 62.7 → 78.9).
  Searches like "<town> restaurants", "<town> accommodation", "things to do in <town>" have mostly left the top 100; bare town names ("kyneton", "lakes entrance") took their place, all on hubs at 75–100.
- Every 12 Nov search is gone from the data except "things to do in queenscliff" (61.1 → 78.8, hub). /sorrento/eat 72 impressions → 0 after the 16 Nov strengthen.
- MyPayCalc: salary pages 91 → 1 impression, /tax-brackets 198 → 0, /hecs-help-repayments 40 → 1, home 134 → 371. "tax on 300k" (9.4) and "tax on 25000" (10.5) no longer appear.
- Not a site fault: live pages checked today (probe) return 200, self-canonical, no noindex, Googlebot allowed. Stay pages and /tax-brackets were never retitled
  and fell just as hard, so the title changes are not the likely cause. The Search Console page method changed 15 Nov (page-only rows), but the query rows, which didn't change, show the same shift.
- Lesson so far: title tweaks did not move these pages; Google's view of the inner template pages did. Next useful fact is whether they are still indexed:
  the index check job only inspects the trailer site since 24 Nov (reports/vic/index-status.md is from 11 Nov).

**Fixed:** nothing. The held hub-title change ("<Town>, Victoria: …") stays held: the hub title already changed on 18 Nov (autopilot, "Things to Do in <Town>")
and hubs are the one page type that gained, so another template change now would blur what moved them.

**Drafted:** nothing. Simon's list has 12 open items, 6 of them opportunity drafts not yet published. Same bottleneck as 8 Dec.

**Skipped on judgement:** "australian pay calculator" (301,000/mo head term), "gross pay estimator 2019" and "pay calculator 2024" (1 impression each),
"daylesford" (drafted 24 Nov), "dockside mildura" (one venue, no data in the repo). Day trips hub and Phillip Island stay first in line.

**Re-checks next:** 22 Dec: Daylesford junk filter, plus the 18 Nov hub title (hub impressions and position vs 769 / 62.7 on the 11 Oct–7 Nov baseline).

**Index check, 15 Dec (new jobs `indexcheck-vic` / `indexcheck-paycalc`, 34 pages each):** the pages that lost impressions are all still
indexed, self-canonical. So it's ranking, not de-indexing. Vic 26/34 indexed (4 discovered-not-indexed, 4 unknown: small-town inner pages);
MyPayCalc 25/34 (9 unknown: newer mortgage pages, a few salary pages). Key detail: Google last crawled /sorrento/eat on 22 Oct,
/daylesford/eat and /ballarat/do on 21 Oct, /salary/25000-after-tax on 29 Oct, so it hasn't seen the 12 Nov titles or the 16 Nov Sorrento rewrite yet.
Re-check results for those pages are not a verdict on the changes. Reports: reports/vic/index-status.md, reports/paycalc/index-status.md.

## 2026-12-22 (scheduled run)

Data: Search Console 21 Nov–18 Dec 2026 (both sites). No DataForSEO spend (top searches already have volumes).

**Re-checks:**
- 18 Nov hub title ("Things to Do in <Town>: …"): hub impressions 769 → 1,757 (+128%), avg position 62.7 → 78.8, still 0 clicks.
  Google recrawled the hubs 4–11 Dec, so it has seen that title. More searches now reach the hubs, but lower down: mostly bare town names.
- Daylesford junk filter (24 Nov): /daylesford/do has 0 impressions; "things to do in daylesford" no longer appears. No read (Google last crawled it 22 Oct).
  "daylesford" itself lands on the hub at 106.6.
- MyPayCalc: all 227 impressions are on the home page (position 51.7); every inner page is at 0. Same shift as 15 Dec.

**Fixed (live after "Check build"):** Vic town hub titles now name the state: "Things to Do in Bright, Victoria: Stay & Eat | Vic Tours"
(", Melbourne" for suburbs, e.g. Williamstown; names that already say Melbourne unchanged). 86 of 87 hubs (Melbourne CBD unchanged).
Why: the held 8 Dec pattern. Hub searches are "<town> victoria/vic" ("bright victoria" 2,900/mo, "lorne victoria", "lorne vic", "belgrave vic",
"hotham victoria", "kyneton australia") or bare names shared with places overseas ("torquay", "williamstown", "rye"). Lead words from 18 Nov kept.

**Drafted:** nothing. Simon's list has 11 open items, 6 of them opportunity drafts not yet published. Same bottleneck as 8 and 15 Dec.

**Skipped on judgement:** "salary calculator australia" (301,000/mo head term), "gross pay estimator 2019" / "pay calculator 2024" (1 impression each),
"dockside mildura" and the address searches ("1004 mornington-flinders road red hill", "486 omeo valley road omeo", position 3 on /omeo/stay):
single venues with no data in the repo. "daylesford" (drafted 24 Nov). Day trips hub and Phillip Island stay first in line once drafts clear.

**Re-check on 2027-01-19:** hub impressions, position and clicks vs 1,757 / 78.8 / 0, and "bright victoria" (73.8), "lorne victoria" (91.3), "torquay" (90.0), "williamstown" (93.4).

## 2026-12-29 (scheduled run, first with all six sites)

Data: Search Console 28 Nov–25 Dec 2026 (IMN 27 Nov–24 Dec). No DataForSEO spend. Web pages could not be opened this run
(page-read approval timed out), so everything published uses repo data only: `data/trade-admin/apps.json` (prices checked 25 Oct 2026),
`data/imn/guides.json` (sources checked 17 Nov 2026), `data/discountmate/stores.json` (checked 28 Dec 2026).

**Published live (3b), commit 7a28577, "Check build" passed, probed live, IndexNow pinged:**
- Trade Admin /tradify-vs-servicem8: 4 FAQs (who's cheaper, per-user vs per-job, GST, free plan), FAQPage schema. For "servicem8 vs tradify" +5 variants, 291 impr, pos 67.3.
- Trade Admin /servicem8-pricing: 4 FAQs (cost a month, per user, free plan, SMS). For "servicem8 pricing" +2, 78 impr, pos 76.3.
- IMN /websites-for-tradies: 2 FAQs up top ("How much does a website for a tradie cost?", "Do tradies need a website?"). For "websites for tradies" +5, 1,086 impr, pos 93.4.
- DiscountMate home: "Quick answers" block + FAQPage schema, built from the category-page data (fashion: the AI question word for word; beauty; sportswear when 3+ stores are live).
  For "which online retailers offer the best available coupons for fashion purchases in australia?", 250 impr on /, pos 7.6, 0 clicks.

**Fixed:** nothing on titles.

**Drafted:** nothing for Vic / MyPayCalc. Simon's list still has the 6 Nov opportunity drafts waiting (tax brackets, HECS, Mornington Main Street,
Warrnambool stay, Daylesford, Lorne). Same bottleneck as 8, 15 and 22 Dec.

**Skipped on judgement:**
- CHC "community services placement" (home at 7.4, 117 impr): /community-services-placement exists since 22 Nov and is linked from the home page and nav,
  but has 0 impressions in 28 days. Not a copy problem; likely not indexed yet. Worth an index check / Request indexing, not another page.
- CHC "gratitude journal pdf": strengthened 28 Dec (Simon's line, FAQ, PDF title). "resume help com": head-term style mix, page already the builder.
- Trade Admin "tradify vs fergus" (83 impr on /which-job-app): /tradify-vs-fergus already exists; Google just shows the quiz. "fieldhive vs servicem8": no Fieldhive data.
- DiscountMate Myer / Cotton On (396 / 194 impr, pos ~63): store pages are data-built; offers only from stores.json, no hand-written copy. Boxing Day 2025/2022 years: past events.
- IMN "how much does a website cost australia" (522 impr, pos 91.5): page is already a sourced guide; the hosting-cost variant needs a source read this run.
  "mypaycalc" on /our-sites (8.6): brand search, MyPayCalc itself should win it. "i4tradies": another business's name.
- MyPayCalc "pay calculator australia 2026–27" (301,000/mo head term), Vic "daylesford" (drafted 24 Nov), "dockside mildura" (one venue, no data).

**Re-check on 2027-01-26:** "servicem8 vs tradify" (67.3), "servicem8 pricing" (76.3), "websites for tradies" (93.4), DiscountMate home question (7.6, 0 clicks): position, clicks.
Still due 2027-01-19: Vic hub titles (1,757 impr / 78.8 / 0 clicks).
