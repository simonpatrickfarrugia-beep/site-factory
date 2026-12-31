# MovieTrailer.Channel social posts

One film a day from the site, posted to the platforms that are set up, each post linking to the film's page
(`/movies/<slug>?utm_source=<platform>&utm_medium=social&utm_campaign=daily-film`). The page does the selling:
Rent on Prime Video, then DVD/Blu-ray (Amazon tag `movietrailerc-20`), then JustWatch. Posts never link to Amazon directly.

- Script: `scripts/trailers/social_posts.py` (no Claude usage, no paid tools)
- Workflow: `.github/workflows/trailer-social.yml`, daily 23:17 UTC (6:17pm US Eastern, 10:17am Melbourne)
- Log of posted films: `reports/trailer-social/log.json` (no site rebuild). A film is posted at most once every 180 days.
- GA4: filter sessions by source `pinterest`, `facebook` or `bluesky` and medium `social`.

## What gets posted
Weekday themes: Mon new on the site, Tue 80s night, Wed director spotlight, Thu 90s throwback, Fri Friday night pick,
Sat family movie night, Sun classic. Only films whose page data looks right (synopsis, tagline, director, 60+ minutes,
not a talk show or other wrong match). Each post has a 1000x1500 card: the trailer's own YouTube still, title, year,
runtime, genres, tagline and "Watch the trailer + where to rent it".

## Switches (all OFF until Simon says yes)
| Setting (GitHub → Settings → Secrets and variables → Actions) | Kind | Value |
|---|---|---|
| `TRAILER_SOCIAL_POSTING` | variable | `on` to post; anything else previews only |
| `TRAILER_SOCIAL_PLATFORMS` | variable | e.g. `pinterest,facebook` (default: all three) |
| `PINTEREST_BOARD_ID` + `PINTEREST_TOKEN` (or `PINTEREST_APP_ID`, `PINTEREST_APP_SECRET`, `PINTEREST_REFRESH_TOKEN`) | secrets | Pinterest business account, developer app with `pins:write` and `boards:read` |
| `FB_PAGE_ID` + `FB_PAGE_TOKEN` | secrets | Facebook Page + long-lived Page token with `pages_manage_posts` |
| `BSKY_HANDLE` + `BSKY_APP_PASSWORD` | secrets | Bluesky handle + an app password (Settings → Privacy and security → App passwords) |

A platform without its secrets is skipped. One platform failing doesn't stop the others.

Catches (checked 31 Dec 2026):
- Pinterest: a new developer app starts on Trial access, where pins it creates are visible only to the account owner.
  Public pins need Standard access: My apps → Upgrade, with a short screen video of the OAuth sign-in and a privacy policy link
  (https://www.movietrailer.channel/privacy-policy). Source: https://developers.pinterest.com/docs/key-concepts/access-tiers/
- Facebook: needs a Meta developer app and a Page token with pages_manage_posts (plus pages_show_list, pages_read_engagement).
  Not yet confirmed whether posts from an app still in Development mode show publicly: check the first post logged out.
- Bluesky: no review; posts are public at once.

## Preview
Actions → trailer-social → Run workflow → mode `preview`, days `7`. The artifact `trailer-social` holds `preview.md`
and the cards. Nothing is posted. Tick `to_branch` to also push small JPEG copies to the branch `trailer-social-preview`
(for chat sessions, which can't download artifacts).
