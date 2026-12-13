
## 2026-11-01 · Weekly autopilot
- Sprint "First $1" passed its 31 Oct deadline with A$0 revenue. Did not move the sprint (level not reached); added a "decide" todo for Simon to set a new deadline.
- Vic: 12 towns probed; 0 published (all under ~25 places). Hold notes added (incl. Falls Creek, Mallacoota, Hepburn Springs per VIC-TOURS.md). Olinda, San Remo, Creswick left without a note so next week's run retries them. Mount Buller needs a centre fix in osm_probe.py (matched ~14 km south of the village).
- Thin pages: wrote Eat guide paragraphs for Marysville and Anglesea from the listed places (no invented facts).
- Trailers: Halloween collection featured → false (season over). Removed "Vinegar Syndrome" (label promo) and "The Sacred & The Cursed: The Joko Anwar Collection" (box set) from the queue. 13 well-known films sit in review with "no OMDb match": looks like a lookup bug, not ambiguity; added to Claude's actions.
- Affiliates: no new approvals/earnings in Gmail (24 Oct–1 Nov). Discover Cars status corrected to approved (welcome email 24 Oct; link already live).
- Logged here rather than DECISIONS.md: the project doc is too large to rewrite safely from an automated run.

## 2026-11-08 · Weekly autopilot
- Health #6 (competition job "late"): not a failure. Weekly niche jobs skip a week when their slot lands on the 1st–4th (monthly jobs take the slot), so health.json now allows 15 days for discover/niches/competition. Issue closes itself on the next clean check.
- Mount Buller: added `centreOverride` support to osm_probe.py and set the village centre; re-probe found 67 places.
- Vic: probed 10 (the last un-noted towns). Published Olinda (61), Mount Buller (67), San Remo (34) and added a Dandenong Ranges region hub (Belgrave + Olinda; 4,120 searches/mo). Held: Sassafras (1.3 km from Olinda, same places), Arthurs Seat (1.7 km from Dromana), Clunes 23, Creswick 18, Mount Macedon 13, Wye River 9, Jindivick 3. The towns list is now exhausted: next growth needs new towns added and volume-checked.
- Quality: both brands clean. Simon Says Travel /contact (51 words, a form page) set to noindex rather than padded.
- Trailers: the two non-films removed on 1 Nov were re-added by intake from the label feed on 2 Nov. Added a `rejected` queue status (kept in the queue so intake skips them) and set both to rejected. Ambiguous for Simon: "Soul Patrol" and "The Second Act" (several films share each title). No seasonal collection change (Christmas from late November).
- Affiliates: no new approvals or earnings in Gmail (31 Oct–8 Nov). Commission Factory asked for a media kit on 6 Nov after Simon's re-application: status → applying, todo added. Fergus/Tradify welcomes already recorded.
- Todo: merged the duplicate Trade Admin mail-hub items. Sprint "First $1" left as is (level not reached; Simon's decide item still open).
- Niches job: nothing waiting (scored 0); calibration 4.1% click rate. Priority report refreshed.

## 2026-11-16 · Weekly autopilot
- Health: no open `health` or `review` issues; all checks passing. (Open #5 is a Community Help Co enquiry from 2 Nov: Simon's to reply and close.)
- Affiliates: Commission Factory declined again on 12 Nov after the media kit ("established inbound traffic and decent engagement" needed). Status → declined; re-apply once traffic grows. HQ now lists declined programmes last. No approvals or earnings otherwise (Viator mails were promos).
- Vic: towns list still exhausted (64 published; the rest are regions, held or duplicates). Added a "decide" item proposing 27 new towns to volume-check (~US$0.05). Nothing probed or published this week.
- Quality: all brands clean in the latest Check build (0 thin, 0 near-dup, 0 hard fails).
- Trailers: 16 classics (Casablanca, Se7en, Mary Poppins…) were still in review after the 11 Nov OMDb fix. Likely cause: an item started with too few calls left, so omdbFind skipped its search fallback and the film landed in review as "no match". Enrich now starts an item only with 6+ calls left; the 16 are back to `new`. Atonement: trailer names Kenneth Branagh, Boyd Holbrook and Hiam Abbass, so set to 2026 (the age cutoff will skip it). Still ambiguous for Simon: "Soul Patrol", "The Second Act"; "A Fox Under a Pink Moon" needs genres by hand. No Christmas collection yet: due from late November (next run).
- Money model: niches scored 0 (nothing waiting); calibration 4.1% click rate, 4.9% conversion. Priority report refreshed.
- Todo: Agoda and resume-sharing items prepped (answers link, ready-to-paste message). Cover letter builder is live, so it came off Claude's list. Sprint "First $1" unchanged (deadline 30 Nov, not reached).
- Public repo hygiene: reworded a done item that named Simon's employer.

## 2026-11-16 · Follow-up with Simon (chat)
- "Yes towns": added 27 towns to data/vic/towns.json; towns job checked 30 places (27 new + 3 stale). Top: Traralgon 9,380, Frankston 9,300, Warragul 5,080, Emerald 4,800, Yarrawonga 4,700. Sale, Hamilton, Portland, Emerald and Maryborough share names with places outside Victoria, so their numbers are likely inflated. Probed the top 12 (vic-probe).
- Sorrento eat page: Simon delegated the picks. Wrote three factual paragraphs (no first-person claims): The Baths by the pier (seafood, bay views; weekendnotes.com review), the 1875 limestone Continental Hotel, now the InterContinental Sorrento (Heritage Victoria; bosshunting.com.au 2022), Stringers Cafe ~350 m from the pier, All Smiles at the ocean beach. OSM still calls it "The Continental Hotel".
- Christmas: new featured collection /discover/christmas-movies with 10 catalogue films + 15 queued (Elf, Polar Express, Nightmare Before Christmas, Grinch…). All 15 published after three enrich runs.
- OMDb root cause: the budget-guard fix didn't help; title lookup and search both miss many classics (Casablanca, Kung Fu Hustle, A Clockwork Orange). Added optional `imdbId` on queue items (looked up first with `i=`; a wrong id fails the mismatch check). Ids set for 37 films; 27 published so far. Note: OMDb's Year follows US release for some (Gone with the Wind → 1940, Mary Poppins → 1965).

## 2026-11-23 · Weekly autopilot
- Health: no open `health` or `review` issues; all checks passing. One Check build failed on 22 Nov (IMN HQ texts) and was fixed by the next push.
- Affiliates: no approvals or earnings in Gmail (15–23 Nov); one Fergus Black Friday promo only.
- Vic: published 9 of the 12 towns probed 16 Nov: Traralgon (133 places), Sale (68), Warragul (70), Frankston (61), Hamilton (55), Yarrawonga (44), Portland (37), Benalla (29), Maryborough (26). 73 towns live. Intros are short and factual; vic-photos run. Held: Emerald (24 places, none to stay, next to Belgrave/Olinda). Nagambie (probe failed) and Ararat (5 places, odd) re-probed with 12 new towns: Gisborne, Colac, Heathcote, Wonthaggi, Paynesville, Stawell, Mount Beauty, Mount Martha, Venus Bay, Blairgowrie, Yackandandah, Dinner Plain. Publish next Monday.
- Quality: every brand clean in the latest Check build (0 thin, 0 near-dup, 0 hard fails).
- Trailers: rejected 9 items in review: 7 "Severin Black Friday 2026" sale promos, JodoFest at The Astor (event promo), The Inugami Legacy (box set). Enrich now keeps the queue item's year when a hand-set imdbId and the title both match (OMDb's Year follows re-releases: Ip Man and Hard Boiled show 2025). Ip Man, Hard Boiled, Picnic at Hanging Rock, Drunken Master II and Se7en (renamed "Seven", OMDb's title) back to `new`. Still for Simon: Soul Patrol, The Second Act, Sunflower (several films each), High Life (imdbId points at another film), A Fox Under a Pink Moon (no genres). Christmas collection stays featured.
- Money model: niches scored 0 (nothing waiting); calibration 4.0% click rate, 5.0% conversion. Priority report refreshed.
- Todo: Amazon AU application now has paste-ready answers; actor-pages decision has a recommendation (not yet). Sprint "First $1" unchanged (deadline 30 Nov, not reached).

## 2026-11-30 · Weekly autopilot
- Health: no open `health` or `review` issues; latest Check builds all green.
- Affiliates: no approvals or earnings in Gmail (22–30 Nov); one Viator feature promo only.
- Vic: published 4 towns from the 22 Nov probe: Wonthaggi (53 places), Mount Martha (43), Ararat (40), Stawell (36). 77 towns live; local build 0 thin, 0 near-dup; vic-photos run. Stawell's Eat list is short (4) but above the ≤3 hold line used for Point Lonsdale and Maldon. Mount Martha is 6 km from Mornington, a separate village (not a duplicate). Held with notes: Paynesville 23, Blairgowrie 23 (1 to eat), Mount Beauty 21, Gisborne 17, Dinner Plain 14, Venus Bay 13. Overpass was down for Colac, Heathcote, Yackandandah and Nagambie (second miss), so re-probing them with Timboon, Kinglake and Skenes Creek. After that the towns list is used up.
- Quality: Vic build checked locally after publishing (352 indexable pages, 0 thin, 0 hard fails); other brands clean in the latest Check build.
- Trailers: rejected 3 more "Severin Black Friday 2026" sale promos. Pinned imdbIds for From Russia with Love (tt0057076), Hoosiers (tt0091217), Sunset Blvd. (tt0043014) and The Philadelphia Story (tt0032904), back to `new` (a wrong id fails the mismatch check). Still for Simon: Soul Patrol, The Second Act, Sunflower, Filipiñana (several films each), High Life (wrong imdbId), Gwendoline and Roadgames (no OMDb match). Paddington 2 and A Fox Under a Pink Moon need genres and enrich has no genre override yet. Christmas collection stays featured.
- Money model: niches scored 0 (nothing waiting); calibration 3.9% click rate, 5.0% conversion. Priority report refreshed.
- Todo: merged the two Search Console indexing items into one with paste-ready URLs over 2 days (Christmas first). Cloudflare disconnect steps marked ready. The "First $1" sprint ends today at A$0: added a decide item recommending a 6-week extension to 11 Jan 2027 rather than changing the goal myself.

## 2026-12-07 · Weekly autopilot
- Health #16: the `ratings` job (Too many subrequests) was fixed on 6 Dec; re-ran it and it passed. It then saved data from two wrong OMDb matches: a podcast episode's text as The Evil Dead's plot and another film's 6.5 as Hero (2002)'s score. Both undone, and the job now saves nothing when OMDb's director differs from ours. `opportunity-engine` missed 1 Dec (usage limit on the scheduled task); next run is Tue 8 Dec.
- Affiliates: no approvals or earnings in Gmail (29 Nov–7 Dec); one Viator tips email only.
- Vic: published Colac (38 places) and Heathcote (30); 79 towns live, Vic build 359 pages, 0 thin. vic-photos run. Held: Nagambie 18, Timboon 11, Kinglake 8, Skenes Creek 9 (1 to eat). Yackandandah's probe failed a third time (Overpass). The towns list is used up: added a decide item proposing 25 new towns to volume-check (~US$0.05).
- Quality: every brand clean in the latest Check build (0 thin, 0 near-dup, 0 hard fails).
- Trailers: rejected 3 non-films (Severin Black Friday promo, the "Morbid Pleasures" compendium box set, "The Haunted Season Episode 3"). Pinned imdbIds for The African Queen (tt0043265), Old Yeller (tt0050798) and Freaky Friday 1976 (tt0074559); Sunset Blvd. renamed Sunset Boulevard (OMDb's title); all back to `new`. Still for Simon: Soul Patrol, The Second Act, Sunflower, Filipiñana (several films each), Gwendoline and Roadgames (no OMDb match), "War Cry of the Zulu: The Making of Zulu Dawn" (making-of documentary: keep or reject?). Rabbit-Proof Fence and Goldfinger: no trailer found. Christmas collection stays featured.
- Money model: niches scored 0 (nothing waiting); calibration 4.1% click rate, 5.0% conversion. Priority report refreshed.
- Todo: DiscountMate affiliate item moved to Claude's actions (it waits on 15+ stores or 100 visits: 13 stores, 19 visits now). Sprint "First $1" unchanged: still A$0, a week past its deadline; Simon's extend decision is open.

## 2026-12-07 · Follow-up with Simon (chat)
- "Extend sprint": First $1 sprint deadline moved to 11 Jan 2027, same 3 steps. Search Console and Amazon AU wait until he's at the computer.
- "Yes towns": added 25 towns to data/vic/towns.json; towns job run, then the top 12 probed.
- "Scrap those movies": rejected Soul Patrol, The Second Act, Sunflower, Filipiñana, Gwendoline, Roadgames and War Cry of the Zulu (making-of).

## 2026-12-14 · Weekly autopilot
- Health #22: `enrich` failed once on 11 Dec (GitHub HTTP 520, transient; later runs passed). The open problem is `discountmate-worker`: its 11 and 14 Dec scheduled runs couldn't read store pages (page-fetch approval needed, nobody there), so 0 stores were re-checked. Only Simon can switch that on: added a 1-minute todo. Site check issues #18–#21 (dead outside links) are left to the auto-fixer.
- Affiliates: no approvals or earnings in Gmail (6–14 Dec). One Booking.com/CJ "welcome" newsletter (7 Dec): Booking.com was already approved and live on Vic Stay buttons, so nothing to change.
- Vic: of the 12 towns probed 7 Dec, published Rosebud (78 places after neighbours keep their nearer ones), Prahran (143), Albert Park (133), Seymour (37) and Bacchus Marsh (41). 84 towns live; Vic build 373 indexable pages, 0 thin, 0 near-dup. Intros checked against Wikipedia, Mornington Peninsula Shire, Moorabool Shire and the Victorian Heritage Database. /seymour/eat was 1 word under the thin line, so it got two factual paragraphs from its OpenStreetMap list. Held: Elwood (1.7 km from St Kilda; 0 places to stay once St Kilda keeps its own) and Avoca (11 places). Overpass failed on 5 towns 7 Dec: re-probing Werribee, Horsham, Northcote, Hastings and Euroa with Kilmore, Camperdown, Orbost, Leongatha, Dimboola, Corryong and Lancefield. vic-photos run.
- Quality: every brand clean in the latest Check builds (0 thin, 0 near-dup, 0 hard fails).
- Trailers: no non-films in review. The 7 Dec imdbId for Freaky Friday (tt0074559) was Futureworld, so corrected to tt0076054; pinned The Love Bug (tt0064603) and Strictly Ballroom (tt0105488). Enrich now accepts hand-set `genres` on a queue item when OMDb has none: Paddington 2 (Adventure, Comedy, Family) and A Fox Under a Pink Moon (Documentary). All five back to `new`. Still for Simon: High Life (imdbId points at The Sense of an Ending), Rabbit-Proof Fence and Goldfinger (no official trailer found). Christmas collection stays featured until 6 Jan.
- Money model: niches scored 0 (nothing waiting); calibration 4.0% click rate, 5.0% conversion. Priority report refreshed.
- Todo: Trade Admin mail hub moved to `parked` (its purpose was outreach, which Simon switched off 12 Dec); sprint steps are now Amazon AU and Search Console. Actor-pages decision moved to Claude's actions: pages stay noindex (the 23 Nov recommendation) and I'll ask again at 65+ indexed trailer pages. Added the DiscountMate worker approval item. Sprint "First $1" unchanged: A$0, deadline 11 Jan.
