---
name: opportunity-engine
description: Weekly search opportunities per site — find searches each site is already shown for in Google, ship the quick title fixes, publish new or deeper pages straight away for Trade Admin, Community Help Co, DiscountMate and IMN, and draft them for Simon to approve on Vic Tours and MyPayCalc. Run by the Tuesday 07:47 Melbourne scheduled task, or when Simon says "run the opportunity engine".
---

# Opportunity engine

Turn Search Console data into the pages that win clicks. Google already shows our sites for real searches; most rank on
pages 5–9. This worker picks the best few each week, fixes what's quick, and drafts the rest for Simon.
Follow `CLAUDE.md` (hard rules, commits, DataForSEO cap). The quality bar is the house rule: no mass thin AI content.
Everything published is built on real data in this repo or checked official sources (plus Simon's own words where he gives them).

Sites: `vic`, `paycalc`, `trade-admin`, `community-help-co`, `discountmate` and `imn` (added 12 Dec 2026: Simon moved IMN to organic
inbound, and each of these now has 50+ Search Console impressions a week). Add others to the run line below when they pass that mark.
Max 3 picks per site still applies, so a run is at most 18 picks; if usage is tight, do the sites with the most impressions first.

## 1. Find
`python3 scripts/hq/opportunities.py vic paycalc trade-admin community-help-co discountmate imn` → `hq/opportunities.json` and `hq/reports/opportunities.md`.
Vic volumes come from `data/vic/towns.json`. For the top 10 per site with no volume, you may look them up once:
`scripts/claude/volumes.sh "a|b|…" 2036` (AU, ~US$0.09), saved to `hq/opportunity-volumes.json` as
`{"volumes": {"<search lower-case>": <monthly>}, "checkedAt": "<date>"}`. Don't re-check a search within 90 days. Rerun the script.

Read `hq/reports/opportunity-log.md` first and skip anything done or drafted in the last 4 weeks.

## 2. Pick (max 3 per site)
Best score first, but use judgement: a search we can genuinely answer better than page 1 beats a big head term
(e.g. "pay calculator", "melbourne accommodation") we can't. Kinds:
- **fix-snippet** (page 1–2, no clicks) and **template patterns** (the same intent across many pages, like "<town> restaurants"
  landing on every eat page): rewrite titles/descriptions in code or data. Free and reversible, so **just do it** (standing permission),
  build-check it and log it.
- **strengthen** (right page, ranks page 3+): draft what the page is missing for that search — the direct answer up top, a short FAQ
  from the variants people actually typed, better internal links. Facts only from repo data (places, counts, rates, distances).
- **new-page** (no page answers it, e.g. "tax brackets 2021"): draft the page from real sources (ATO, Parks Victoria, the repo).
- **answer** (the search is a full question, e.g. DiscountMate's "which online retailers offer the best coupons for fashion…?"):
  these come from AI search and Google's AI answers. Put a one or two sentence direct answer at the top of the page that best fits,
  built from repo data, plus the question word for word as an FAQ. Where data can answer it automatically (like DiscountMate's
  category pages), prefer a data-built page over hand-written copy.

## 3. Draft for Simon (strengthen / new-page) — `vic` and `paycalc` only
For `trade-admin`, `community-help-co`, `discountmate` and `imn`, skip this step and go to 3b.
Write each draft to `hq/ready/opportunities/<YYYY-MM-DD>-<site>-<slug>.md`:
- Target search, the variants, current page and position, monthly searches
- What the searcher wants (one line)
- Proposed title (≤60 chars, search words first) and description (≤155 chars)
- The draft copy, short and specific, with every fact traceable to a repo file or a named official source
- `SIMON'S LINE:` an empty slot plus one question that prompts it (e.g. "Where do you actually eat in Sorrento, and why?").
  His first-hand line is what makes the page original; never write it for him.

Then add one `todo` item per draft to `hq/portfolio.json`: `mins` 3, `why` (the search and its monthly volume), `ready` =
{what: "Draft ready: add your line and reply 'publish <slug>'", link: GitHub link to the draft, at}. Keep the list under ~10 open.

## 3b. Publish straight away — `trade-admin`, `community-help-co`, `discountmate`, `imn`
Simon, 28 Dec 2026: "go live, and then if there's any issues, I can revisit it later and tell you to take it down if needed."
So for these four sites, strengthen / new-page / answer picks go live this run with no draft and no review. The bar goes up, not down:
- Every fact comes from repo data or an official source page read this run, with its date. If a fact can't be checked, leave it out.
- Never write in Simon's voice: no first-person lines, quotes, stories or opinions as him. The page stands on checked facts alone.
  If a page only works with his first-hand line, draft it as in step 3 instead.
- Each page answers its search directly in the first two sentences, and is useful on its own (not a reworded copy of another page).
- No employer or sister brands named, no outreach, no prices or offers that aren't in repo data. DiscountMate: offers only via
  `stores.json` / `sales.json`, never hand-written.
- Put the copy into the site's data (paths in step 4), run that brand's build and `scripts/quality.py`. Any hard fail, thin-page or
  near-duplicate warning on the new page: don't publish it, draft it as in step 3 instead.
- Commit to `main`, wait for "Check build" to pass and deploy, probe the live URL, ping IndexNow.
- Add a done `todo` item per page to `hq/portfolio.json` with the live link and "reply 'take down <slug>' to remove it".

**Take down** (when Simon says "take down <slug>" or that a page has an issue): revert that page's commit or remove its data entry,
build-check, push, confirm the live URL is gone or back to the old version, and note it in the log.

## 4. Publish (when Simon replies "publish <slug>" with his line)
"publish <slug> with A" (or B / C) = use that suggested line from the draft's "Suggested lines" block as SIMON'S LINE, word for word unless he edits it.
Put the copy into the site's data (Vic: `data/vic/content.json` town `intro`/`tips`, or the page's data file; MyPayCalc:
`data/paycalc/pages.json`; Trade Admin: `data/trade-admin/pages.json`; Community Help Co: `data/community-help-co/pages.json`
(new guides also go in the guides list in `brands/community-help-co/site.ts`); IMN: `data/imn/guides.json`; DiscountMate: store facts in
`data/discountmate/stores.json` only, never hand-written offers), Simon's line in his voice where it fits best, then wait for "Check build" to pass, run
`scripts/claude/probe.sh` on the live URL and ping IndexNow (`indexnow` workflow). Tick the todo.

## 5. Log and report
Append a dated section to `hq/reports/opportunity-log.md`: what was fixed (and on how many pages), what was drafted, what was published.
Each fix or publish gets a re-check line for 4 weeks later; next run, compare position and clicks for those searches and note the result,
so the engine learns which kinds of change move rankings.
`python3 scripts/hq/log_run.py opportunity-engine ok "<summary>"`, commit `HQ: opportunity-engine run [skip ci]` (code changes in a
separate commit without `[skip ci]`), push.

Final message, one phone screen: fixes shipped (pages affected), pages published live (each live URL, and that he can say 'take down <slug>'), drafts waiting (with the question for each), last month's
re-checks (moved up / no change), DataForSEO cost.
