---
name: discountmate-worker
description: DiscountMate daily store worker — re-check every store's own offer pages (new offers in, ended ones to history) and add the next 5 stores from data/discountmate/queue.json (highest searches first). Run by the Mon/Wed/Fri 05:37 Melbourne scheduled task, or when Simon says "run the DiscountMate worker".
---

# DiscountMate worker

DiscountMate (brand `discountmate`, project doc DISCOUNT-CODES.md) lists Australian discount codes, vouchers and deals, each one
dated and sourced from the **store's own website**. This worker keeps that data fresh and grows the store list. Follow `CLAUDE.md`.
Data: `data/discountmate/stores.json` (live stores), `data/discountmate/sales.json` (sale-event pages), `data/discountmate/queue.json` (stores to add, in order). Model: `brands/discountmate/model.ts`.

## Hard rules (on top of CLAUDE.md)
- **Only the store's own pages** (its domain or its own help/support subdomain): home page banners, offers/deals/vouchers pages,
  new-customer or sign-up pages, delivery/shipping and returns pages, student-discount pages. Never copy from coupon sites, news-site
  coupon sections, cashback sites, forums or social posts, even if they list a code. Search results may point you to a store page;
  you must then open that store page yourself (WebFetch) and only use what it says.
- **Never invent** a code, amount, minimum spend, end date or term. If the page doesn't say it, leave it null / say "the store doesn't list them".
- **Never publish** staff codes, single-use or personal codes, codes in a referral link, or anything behind a login.
- App-only deals (common for fast food): list them as `kind: "sale"` or `"signup"` with the terms "In the <store> app", sourced from
  the store's own page that describes them. If the deal itself is only visible inside the app, skip it.
- A store whose site blocks automated reading (empty page, bot check, error): don't work around it (no other tools, mirrors or caches).
  Mark it skipped with the reason.
- Never add a store that belongs to Simon's employer's group or its sister brands (CLAUDE.md: never named on any IMN site).
  Travel agencies and travel booking brands: skip unless Simon has added them to the queue himself.
- Don't touch `code_reports` or `subscribers` in D1. Don't send email. In `code_inbox` you may only SELECT and set `used_at`.

## Steps
Unattended runs: before fetching, find each store page with WebSearch (`allowed_domains` = the store's domain) and fetch the exact links it returns.
Links taken only from the data files can stop on an approval prompt nobody is there to answer. If a page is still refused, leave it and log it.

1. Clone the repo, `git pull`. Today's date = Melbourne date (YYYY-MM-DD).
2. **Re-check existing stores** (`stores.json`), oldest `lastSeen` first, at most 10 stores a run:
   - Fetch each live offer's `source` page (plus the store home page if the offer came from it).
   - Offer still shown → set `lastSeen` to today. Store now states an end date → set `ends`.
   - Offer no longer shown, or the store says it ended → `status: "ended"` (keep it: it becomes history). Never delete offers.
   - New offer on the store's own page → add it (`firstSeen` = `lastSeen` = today, `status: "live"`, `source` = that page,
     `id` = short lowercase slug, unique within the store).
   - If the code is the same but the amount/terms changed, end the old offer and add a new one, so history shows the change.
   - Add a `history` line only for something a shopper would care about (a code coming back, a sale starting or ending, a bigger
     discount than before), in one plain sentence with the date.
   - Facts (free shipping minimum, returns window, student discount, loyalty): update `v` and `source` if the store's page changed.
   - **Savings Stack** (facts with a `way`): every store should list each way to pay less that the store itself publishes.
     Look for (on the store's own pages only): price match/beat (`price-match`), loyalty program (`loyalty`), birthday reward
     (`birthday`), student/healthcare/seniors discount (`student`), app-only deals (`app`), subscribe & save / auto delivery
     (`subscribe`), refer a friend (`refer`), sale or outlet section (`sale`), trade-in (`trade-in`), discounted gift cards (`gift-card`).
     Shape: `{ "k": "Price Beat Promise", "v": "<one or two plain sentences with the real numbers and the main catch>", "source": "<store page>", "way": "price-match", "checked": "<today>" }`.
     Facts without `way` are "good to know" (shipping, returns, fees). Never use cashback, coupon or student-discount platform sites as
     the source; if only they mention it, skip it. Work through stores with the fewest ways first (max 4 stores a run).
3. **Codes inbox** (codes@discountmate.com.au, store newsletters saved by the imn-mail Worker): via the Cloudflare D1 query tool,
   `SELECT id, mail_from, subject, body, at FROM code_inbox WHERE brand = ? AND used_at IS NULL ORDER BY at LIMIT 30` (params `["discountmate"]`).
   - Keep only codes sent to **every** subscriber (a code in the subject or body that isn't personalised). Skip anything with the
     subscriber's name, "your unique code", "just for you", one-time/single-use wording, or a code that looks random and long.
   - Match the sender to a store in `stores.json` (or the queue). Before publishing, confirm the code or the offer on the store's own
     site (banner, offers or sign-up page). If the store's site doesn't show it, add it as `kind: "code"` only when the email states the
     terms clearly, with `source` = the store's home page, and `terms` starting "From <store>'s newsletter on <date>: ...". Never link
     or quote the email itself.
   - Then mark every row you read as used: `UPDATE code_inbox SET used_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id IN (...)`
     (ids through `params`). Count "N newsletter codes" in the log line.
4. **Sale pages** (`data/discountmate/sales.json`, pages `/sales/<slug>`), while an event's `date` is in the future or less than
   14 days past: re-check every `waiting` store's own site (sale page, banner, FAQ) for that event's dates. When the store's own page
   gives a date, set `status: "announced"`, `starts`, `ends` (or null), a one-or-two-sentence `detail` in plain words and `source`.
   Update `checked` on every row you look at and the event's `checked`. Add new rows for stores from `stores.json` or the top of the
   queue that aren't listed yet (`status: "waiting"`). Never take dates from news, deal or coupon sites; the page says every line is
   from the store's own site. Max 8 stores a run.
5. **Add up to 5 new stores** from `queue.json`, top to bottom, skipping entries with `status: "added"` and entries `skipped` less than
   7 days ago:
   - Confirm the store's real Australian site (the queue URL is a starting point). Use the queue's `name`, `slug`, `category`, `path`.
     Set `term` to match the path: `-vouchers` → "vouchers", `-deals` → "deals", `-promo-code` → "promo codes", else leave it out.
   - Collect at least ONE live offer or TWO facts from the store's own pages, and fill its Savings Stack (step 2). Otherwise mark the queue entry
     `status: "skipped", skippedAt: <today>, why: "<short reason>"` and move to the next entry (still max 3 added).
   - Append the store to `stores.json` (same shape as the others; `history: []`), set the queue entry `status: "added", addedAt`.
6. Set `stores.json` `checked` to today. Keep JSON formatting (indent 2, as now: flat objects such as facts and history on one line, offers spread out).
7. **Build check:** `npm install --no-audit --no-fund` (if needed), `BRAND=discountmate npm run build`,
   `BRAND=discountmate node scripts/verify-build.mjs`. Fix data mistakes until both pass.
8. Commit `DiscountMate: +N stores, X new offers, Y ended` (NOT `[skip ci]`: the site must rebuild) with the session's attribution
   lines, push (on rejection: fetch, rebase, push). Wait for "Check build" and confirm the `Deployed (discountmate)` annotation.
9. **Log the run (always, even if something failed):**
   `python3 scripts/hq/log_run.py discountmate-worker ok "+N stores (names) · X new offers · Y ended · Z skipped"`
   (`fail` and why if a step failed), commit `HQ: discountmate-worker run [skip ci]`, push.
   The morning report reads this line; don't send Simon a separate message.

## Finish
One short final message (same text as the log line). No separate notification.
