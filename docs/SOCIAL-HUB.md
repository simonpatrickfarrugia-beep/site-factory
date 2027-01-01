# Social hub

One posting machine for every brand. Code: `scripts/social/hub.py`. Workflow: `.github/workflows/social-hub.yml`, daily 23:17 UTC.

- **A brand plugs in** with one file, `scripts/social/brands/<slug>.py`: `NAME`, `UTC_OFFSET_HOURS`, `pick()`, `captions()`, `card()`.
  plus its secret lines in the workflow's `env` (one block per brand). Each brand reads only its own keys.
- **Accounts connect** with repo secrets named `<BRAND>_<KEY>` (below). Simon makes each account and adds the secrets himself
  at https://github.com/simonpatrickfarrugia-beep/site-factory/settings/secrets/actions/new. No passwords: app passwords or tokens only.
- **Posting is OFF per brand** until Simon says yes: repo variable `SOCIAL_POSTING_<BRAND>` = `on`
  (https://github.com/simonpatrickfarrugia-beep/site-factory/settings/variables/actions/new). Optional `SOCIAL_PLATFORMS_<BRAND>`, e.g. `bluesky,pinterest`.
- **Numbers and learning**: each day, before posting, `hub.py stats` pulls views, clicks, saves/reposts, likes and comments for the
  last 90 days of posts into `reports/social/<brand>/stats.json`, then scores them (clicks ×5, saves ×2, likes, comments, views ÷100)
  by theme and platform into `learned.json`. Once a theme has 4+ posts and scores under half the average, its weekday goes to the
  best theme. Site visits: GA4, source `bluesky` / `pinterest` / `facebook`, medium `social`.
- Post log: `reports/social/<brand>/log.json`. None of this rebuilds a site (`scripts/social/` and `reports/` are build-free in `ci-plan.mjs`).

## Secrets (one set per brand; prefix = brand slug in capitals, e.g. TRAILERS_)
| Platform | Secrets |
|---|---|
| Bluesky | `<BRAND>_BSKY_HANDLE`, `<BRAND>_BSKY_APP_PASSWORD` (Settings → Privacy and security → App passwords) |
| Pinterest | `<BRAND>_PINTEREST_TOKEN` (or `_APP_ID`, `_APP_SECRET`, `_REFRESH_TOKEN`); optional `_BOARD_ID`, else the account's first board |
| Facebook Page | `<BRAND>_FB_PAGE_ID`, `<BRAND>_FB_PAGE_TOKEN` (long-lived Page token with pages_manage_posts, pages_read_engagement) |

Catches (checked 31 Dec 2026):
- Pinterest: a new developer app starts on Trial access, where its pins are visible only to the account owner. Public pins need
  Standard access: My apps → Upgrade, with a short screen video of the app's sign-in and the privacy policy link.
  https://developers.pinterest.com/docs/key-concepts/access-tiers/
- Facebook: needs a Meta developer app. Not yet confirmed whether posts from an app still in Development mode show publicly:
  check the first post while logged out.
- Bluesky: no review; posts are public at once.

## MovieTrailer.Channel (`trailers`)
One film a day, linked to `/movies/<slug>?utm_source=<platform>&utm_medium=social&utm_campaign=daily-film`; the page sells
(Rent on Prime Video, DVD/Blu-ray, Amazon tag `movietrailerc-20`). Themes: Mon new, Tue 80s, Wed director, Thu 90s,
Fri Friday night pick, Sat family, Sun classic. Skips films with incomplete or wrong page data. A film repeats at most every 180 days.
Card: 1000x1500, a frame from the trailer, title, year, runtime, genres, tagline, "Watch the trailer + where to rent it".

## Preview
Actions → social-hub → Run workflow → mode `preview`. Artifact `social-hub` has `preview.md` and cards; tick `to_branch` to
also push small copies to the branch `social-preview` (chat sessions can't download artifacts). Nothing is posted.
